"""국토부 아파트 전월세 실거래 수집 및 전세가율·갭 분석 모듈 (B-1 / 12-3-A).

API: RTMSDataSvcAptRent (공공데이터포털 '국토교통부_아파트 전월세 실거래가 자료')
- 같은 MOLIT_API_KEY로 활용신청 추가 시 즉시 동작.
- 전세 데이터가 없으면 추정하지 않고 None을 반환한다.
"""
from __future__ import annotations

import asyncio
import math
import os
from collections import defaultdict
from datetime import date, timedelta
from statistics import median
from typing import Iterable

import httpx
import xmltodict
from sqlalchemy.orm import Session

from models import Complex, Rent
from services.molit import (
    DEFAULT_MAX_PAGES,
    NUM_OF_ROWS,
    PAGE_DELAY_SEC,
    find_or_create_unit_type,
    relabel_unit_types,
)

RENT_API_URL = "http://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent"


async def fetch_rent_raw(
    dong_code: str,
    yyyymm: str,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> tuple[list[dict], dict]:
    """국토부 아파트 전월세 실거래 API 호출(totalCount 기반 자동 페이지네이션)."""
    api_key = os.getenv("MOLIT_API_KEY", "")
    lawd_cd = dong_code[:5]
    max_pages = max(1, int(max_pages or DEFAULT_MAX_PAGES))

    all_items: list[dict] = []
    debug: dict = {
        "http_status": None,
        "lawd_cd": lawd_cd,
        "yyyymm": yyyymm,
        "result_code": "",
        "result_msg": "",
        "total_count": 0,
        "pages": 0,
        "items_count": 0,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        page_no = 1
        total_pages = 1
        while page_no <= total_pages:
            params = {
                "serviceKey": api_key,
                "LAWD_CD": lawd_cd,
                "DEAL_YMD": yyyymm,
                "numOfRows": NUM_OF_ROWS,
                "pageNo": page_no,
            }
            resp = await client.get(RENT_API_URL, params=params)
            debug["http_status"] = resp.status_code
            resp.raise_for_status()

            parsed = xmltodict.parse(resp.text)
            response_root = parsed.get("response", {})
            header = response_root.get("header", {})
            body = response_root.get("body", {}) or {}

            result_code = header.get("resultCode", "")
            result_msg = header.get("resultMsg", "")
            try:
                total_count = int(str(body.get("totalCount", "0")).strip() or "0")
            except (ValueError, TypeError):
                total_count = 0

            debug["result_code"] = result_code
            debug["result_msg"] = result_msg
            debug["total_count"] = total_count

            if result_code and not result_code.lstrip("0") == "":
                raise ValueError(f"전월세 API 오류 [{result_code}]: {result_msg}")

            items = body.get("items") or {}
            raw = items.get("item", [])
            if isinstance(raw, dict):
                raw = [raw]
            elif raw is None:
                raw = []

            all_items.extend(raw)
            debug["pages"] = page_no

            if page_no == 1 and total_count > NUM_OF_ROWS:
                total_pages = min(max_pages, math.ceil(total_count / NUM_OF_ROWS))

            if len(raw) < NUM_OF_ROWS:
                break

            page_no += 1
            if page_no <= total_pages:
                await asyncio.sleep(PAGE_DELAY_SEC)

    debug["items_count"] = len(all_items)
    return all_items, debug


def _parse_rent_item(item: dict, fallback_dong_code: str) -> dict:
    """영문(신규) / 한글(구형) 전월세 API 응답 파싱."""
    if "aptNm" in item:
        sgg = (item.get("sggCd") or "").strip()
        umd = (item.get("umdCd") or "").strip()
        actual_code = (sgg + umd) if (len(sgg) == 5 and len(umd) == 5) else fallback_dong_code
        return {
            "apt_name": (item.get("aptNm") or "").strip(),
            "deposit_raw": (item.get("deposit") or "0").replace(",", "").strip(),
            "monthly_raw": (item.get("monthlyRent") or "0").replace(",", "").strip(),
            "area_raw": (item.get("excluUseAr") or "0").replace(",", "").strip(),
            "year": (item.get("dealYear") or "").strip(),
            "month": (item.get("dealMonth") or "").strip().zfill(2),
            "day": (item.get("dealDay") or "").strip().zfill(2),
            "floor_raw": item.get("floor"),
            "build_year_raw": item.get("buildYear"),
            "contract_type": (item.get("contractType") or "").strip() or None,
            "dong_code": actual_code,
        }
    return {
        "apt_name": (item.get("아파트") or "").strip(),
        "deposit_raw": (item.get("보증금액") or "0").replace(",", "").strip(),
        "monthly_raw": (item.get("월세금액") or "0").replace(",", "").strip(),
        "area_raw": (item.get("전용면적") or "0").replace(",", "").strip(),
        "year": (item.get("년") or "").strip(),
        "month": (item.get("월") or "").strip().zfill(2),
        "day": (item.get("일") or "").strip().zfill(2),
        "floor_raw": item.get("층"),
        "build_year_raw": item.get("건축년도"),
        "contract_type": (item.get("계약구분") or "").strip() or None,
        "dong_code": fallback_dong_code,
    }


def save_rents(db: Session, dong_code: str, raw_items: list[dict]) -> int:
    saved = 0
    complexes_touched: set[int] = set()
    for item in raw_items:
        f = _parse_rent_item(item, dong_code)
        if not f["apt_name"]:
            continue

        actual_code = f["dong_code"]
        complex_obj = (
            db.query(Complex)
            .filter(Complex.name == f["apt_name"], Complex.dong_code == actual_code)
            .first()
        )
        if not complex_obj:
            # 법정동 코드가 다른 동일 구 내 단지명 매칭 폴백
            complex_obj = (
                db.query(Complex)
                .filter(Complex.name == f["apt_name"], Complex.dong_code.like(actual_code[:5] + "%"))
                .first()
            )
        if not complex_obj:
            try:
                build_year = int(f["build_year_raw"]) if f["build_year_raw"] else None
            except (ValueError, TypeError):
                build_year = None
            complex_obj = Complex(
                name=f["apt_name"],
                dong_code=actual_code,
                build_year=build_year,
            )
            db.add(complex_obj)
            db.flush()

        try:
            area = float(f["area_raw"])
        except ValueError:
            area = 0.0
        unit_type = find_or_create_unit_type(db, complex_obj.id, area)
        complexes_touched.add(complex_obj.id)

        try:
            deposit = int(f["deposit_raw"])
        except ValueError:
            deposit = 0
        try:
            monthly_rent = int(f["monthly_raw"])
        except ValueError:
            monthly_rent = 0
        try:
            floor = int(f["floor_raw"]) if f["floor_raw"] else None
        except (ValueError, TypeError):
            floor = None

        deal_date = f"{f['year']}-{f['month']}-{f['day']}" if f["year"] else None
        if deposit <= 0 and monthly_rent <= 0:
            continue

        exists = (
            db.query(Rent)
            .filter(
                Rent.complex_id == complex_obj.id,
                Rent.deal_date == deal_date,
                Rent.deposit == deposit,
                Rent.monthly_rent == monthly_rent,
                Rent.floor == floor,
                Rent.area == area,
            )
            .first()
        )
        if exists:
            continue

        db.add(Rent(
            complex_id=complex_obj.id,
            unit_type_id=unit_type.id,
            deposit=deposit,
            monthly_rent=monthly_rent,
            deal_date=deal_date,
            floor=floor,
            area=area,
            contract_type=f["contract_type"],
            is_canceled=0,
        ))
        saved += 1

    for cid in complexes_touched:
        relabel_unit_types(db, cid)
    db.commit()
    return saved


def estimate_acquisition_and_brokerage(sale_price_manwon: int) -> int:
    """1주택(무주택 취득) 기준 취득세(지방교육세 포함) + 중개보수 추정 (만원)."""
    if not sale_price_manwon or sale_price_manwon <= 0:
        return 0
    if sale_price_manwon <= 60000:
        tax_rate = 0.011
    elif sale_price_manwon <= 90000:
        # 6억~9억 구간 선형 구간 (1%~3%) + 지방교육세 10%
        base_pct = (sale_price_manwon / 10000.0) * (2.0 / 3.0) - 3.0
        tax_rate = (base_pct / 100.0) * 1.1
    else:
        tax_rate = 0.033

    # 중개보수 상한요율 근사 (9억 미만 0.4%, 9~12억 0.5%, 12~15억 0.6%, 15억+ 0.7%)
    if sale_price_manwon < 90000:
        broker_rate = 0.004
    elif sale_price_manwon < 120000:
        broker_rate = 0.005
    elif sale_price_manwon < 150000:
        broker_rate = 0.006
    else:
        broker_rate = 0.007

    return int(round(sale_price_manwon * (tax_rate + broker_rate)))


def compute_rent_metrics(
    sale_price: int | None,
    rent_rows: Iterable[dict],
    *,
    ref_date: str | None = None,
    window_days: int = 180,
) -> dict:
    """최근 6개월 중위가 기반 전세가율·갭·갭매수 필요현금·월세 환산보증금·전세 추이 산출.

    전세 실거래가 없으면 추정하지 않고 None 반환.
    """
    valid = [r for r in rent_rows if not r.get("is_canceled") and r.get("deal_date")]
    if not valid:
        return {
            "jeonse_price": None,
            "jeonse_ratio": None,
            "gap": None,
            "gap_cash": None,
            "closing_cost": None,
            "monthly_convert": None,
            "jeonse_count": 0,
            "wolse_count": 0,
            "jeonse_trend": [],
            "recent_rents": [],
        }

    latest_str = ref_date or max(r["deal_date"] for r in valid)
    try:
        cut_str = (date.fromisoformat(latest_str[:10]) - timedelta(days=window_days)).isoformat()
    except ValueError:
        cut_str = ""

    scoped = [r for r in valid if (r.get("deal_date") or "") >= cut_str]
    jeonse_deposits = [int(r["deposit"]) for r in scoped if (r.get("monthly_rent") or 0) == 0 and (r.get("deposit") or 0) > 0]
    wolse_converts = [
        int(r["deposit"]) + int(r["monthly_rent"]) * 100
        for r in scoped
        if (r.get("monthly_rent") or 0) > 0
    ]

    jeonse_price = int(round(median(jeonse_deposits))) if jeonse_deposits else None
    monthly_convert = int(round(median(wolse_converts))) if wolse_converts else None

    jeonse_ratio = None
    gap = None
    gap_cash = None
    closing_cost = None
    if sale_price and sale_price > 0 and jeonse_price and jeonse_price > 0:
        jeonse_ratio = round(jeonse_price / sale_price * 100, 1)
        gap = int(sale_price - jeonse_price)
        closing_cost = estimate_acquisition_and_brokerage(sale_price)
        gap_cash = int(gap + closing_cost)

    # 월별 전세 중위가 추이
    monthly_j: dict[str, list[int]] = defaultdict(list)
    for r in valid:
        if (r.get("monthly_rent") or 0) == 0 and (r.get("deposit") or 0) > 0:
            monthly_j[r["deal_date"][:7]].append(int(r["deposit"]))
    jeonse_trend = [
        {"deal_date": f"{ym}-15", "jeonse_price": int(round(median(vals)))}
        for ym, vals in sorted(monthly_j.items())
    ]

    recent_rents = sorted(valid, key=lambda r: (r.get("deal_date") or "", r.get("id") or 0), reverse=True)[:15]
    return {
        "jeonse_price": jeonse_price,
        "jeonse_ratio": jeonse_ratio,
        "gap": gap,
        "gap_cash": gap_cash,
        "closing_cost": closing_cost,
        "monthly_convert": monthly_convert,
        "jeonse_count": len(jeonse_deposits),
        "wolse_count": len(wolse_converts),
        "jeonse_trend": jeonse_trend,
        "recent_rents": recent_rents,
    }
