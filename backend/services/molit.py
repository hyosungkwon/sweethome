import asyncio
import math
import os
from datetime import date, timedelta

import httpx
import xmltodict
from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import Complex, Transaction, UnitType, CollectLog, Region

API_URL = "http://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
NUM_OF_ROWS = 1000
DEFAULT_MAX_PAGES = 10
PAGE_DELAY_SEC = 0.15


async def fetch_raw(
    dong_code: str,
    yyyymm: str,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> tuple[list[dict], dict]:
    """국토부 아파트매매 실거래가 API 호출(totalCount 기반 자동 페이지네이션).

    numOfRows=1000 상한 초과 시 pageNo=2..min(max_pages, ceil(totalCount/1000))까지
    순차 요청 후 병합 반환한다.
    """
    api_key = os.getenv("MOLIT_API_KEY", "")
    lawd_cd = dong_code[:5]
    max_pages = max(1, int(max_pages or DEFAULT_MAX_PAGES))

    all_items: list[dict] = []
    debug: dict = {
        "http_status": None,
        "lawd_cd": lawd_cd,
        "yyyymm": yyyymm,
        "url": "",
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
            resp = await client.get(API_URL, params=params)
            debug["http_status"] = resp.status_code
            if page_no == 1:
                debug["url"] = str(resp.url)
            resp.raise_for_status()

            parsed = xmltodict.parse(resp.text)
            response_root = parsed.get("response", {})
            header = response_root.get("header", {})
            body = response_root.get("body", {}) or {}

            result_code = header.get("resultCode", "")
            result_msg = header.get("resultMsg", "")
            total_count_raw = body.get("totalCount", "0")
            try:
                total_count = int(str(total_count_raw).strip() or "0")
            except (ValueError, TypeError):
                total_count = 0

            debug["result_code"] = result_code
            debug["result_msg"] = result_msg
            debug["total_count"] = total_count

            if result_code and not result_code.lstrip("0") == "":
                raise ValueError(f"API 오류 [{result_code}]: {result_msg}")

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


async def fetch_transactions(
    dong_code: str,
    yyyymm: str,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> list[dict]:
    items, debug = await fetch_raw(dong_code, yyyymm, max_pages=max_pages)
    print(
        f"[MOLIT] {debug['lawd_cd']} {debug['yyyymm']} → "
        f"HTTP {debug['http_status']} / code={debug['result_code']} / "
        f"total={debug['total_count']:,} / pages={debug['pages']} / merged={debug['items_count']:,}건"
    )
    return items


# ─── 면적 그룹핑 ──────────────────────────────────────────────────────────────

def _cluster_unit_types(unit_types: list[UnitType]) -> list[list[UnitType]]:
    """±3㎡ 이내를 같은 클러스터로 묶는다 (anchor 기준)."""
    sorted_uts = sorted(unit_types, key=lambda u: u.exclusive_area)
    clusters: list[list[UnitType]] = []
    for ut in sorted_uts:
        placed = False
        for cluster in clusters:
            if abs(ut.exclusive_area - cluster[0].exclusive_area) <= 3.0:
                cluster.append(ut)
                placed = True
                break
        if not placed:
            clusters.append([ut])
    return clusters


def relabel_unit_types(db: Session, complex_id: int) -> None:
    """단지 내 unit_types를 클러스터링 후 '59A', '84B' 형식으로 재레이블링."""
    unit_types = (
        db.query(UnitType)
        .filter(UnitType.complex_id == complex_id)
        .all()
    )
    if not unit_types:
        return

    clusters = _cluster_unit_types(unit_types)

    def base_num(cluster: list[UnitType]) -> int:
        areas = sorted(ut.exclusive_area for ut in cluster)
        return int(areas[len(areas) // 2])

    base_count: dict[int, int] = {}
    for cluster in clusters:
        b = base_num(cluster)
        base_count[b] = base_count.get(b, 0) + 1

    base_idx: dict[int, int] = {}
    for cluster in clusters:
        b = base_num(cluster)
        idx = base_idx.get(b, 0)
        label = f"{b}{chr(65 + idx)}" if base_count[b] > 1 else str(b)
        base_idx[b] = idx + 1
        for ut in cluster:
            ut.area_type = label


def find_or_create_unit_type(db: Session, complex_id: int, exclusive_area: float) -> UnitType:
    """기존 unit_type 중 ±3㎡ 이내가 있으면 반환, 없으면 생성 후 전체 재레이블."""
    existing = db.query(UnitType).filter(UnitType.complex_id == complex_id).all()
    for ut in existing:
        if abs(ut.exclusive_area - exclusive_area) <= 3.0:
            return ut

    ut = UnitType(
        complex_id=complex_id,
        exclusive_area=exclusive_area,
        area_type=str(int(exclusive_area)),
    )
    db.add(ut)
    db.flush()

    relabel_unit_types(db, complex_id)
    return ut


# ─── 저장 ────────────────────────────────────────────────────────────────────

def _normalize_deal_type(raw: str | None) -> str | None:
    s = (raw or "").strip()
    if not s:
        return None
    if "직거래" in s:
        return "직거래"
    if "중개" in s:
        return "중개거래"
    return s[:20]


def _parse_item(item: dict, fallback_dong_code: str) -> dict:
    """영문(신규) / 한글(구형) API 필드명 양쪽 지원 (해제·직거래·동·지번 포함)."""
    if "aptNm" in item:
        sgg = (item.get("sggCd") or "").strip()
        umd = (item.get("umdCd") or "").strip()
        actual_code = (sgg + umd) if (len(sgg) == 5 and len(umd) == 5) else fallback_dong_code
        cdeal_type = (item.get("cdealType") or "").strip().upper()
        cancel_day = (item.get("cdealDay") or "").strip() or None
        is_canceled = 1 if (cdeal_type == "O" or bool(cancel_day)) else 0
        return {
            "apt_name":       (item.get("aptNm") or "").strip(),
            "price_raw":      (item.get("dealAmount") or "0").replace(",", "").strip(),
            "area_raw":       (item.get("excluUseAr") or "0").replace(",", "").strip(),
            "year":           (item.get("dealYear") or "").strip(),
            "month":          (item.get("dealMonth") or "").strip().zfill(2),
            "day":            (item.get("dealDay") or "").strip().zfill(2),
            "floor_raw":      item.get("floor"),
            "build_year_raw": item.get("buildYear"),
            "address":        (item.get("roadNm") or "").strip(),
            "dong_code":      actual_code,
            "deal_type":      _normalize_deal_type(item.get("dealingGbn")),
            "is_canceled":    is_canceled,
            "cancel_day":     cancel_day,
            "apt_dong":       (item.get("aptDong") or "").strip() or None,
            "jibun":          (item.get("jibun") or "").strip() or None,
            "buyer_gbn":      (item.get("buyerGbn") or "").strip() or None,
        }
    cdeal_type = (item.get("해제여부") or "").strip().upper()
    cancel_day = (item.get("해제사유발생일") or "").strip() or None
    is_canceled = 1 if (cdeal_type == "O" or bool(cancel_day)) else 0
    return {
        "apt_name":       (item.get("아파트") or "").strip(),
        "price_raw":      (item.get("거래금액") or "0").replace(",", "").strip(),
        "area_raw":       (item.get("전용면적") or "0").replace(",", "").strip(),
        "year":           (item.get("년") or "").strip(),
        "month":          (item.get("월") or "").strip().zfill(2),
        "day":            (item.get("일") or "").strip().zfill(2),
        "floor_raw":      item.get("층"),
        "build_year_raw": item.get("건축년도"),
        "address":        (item.get("도로명") or "").strip(),
        "dong_code":      fallback_dong_code,
        "deal_type":      _normalize_deal_type(item.get("거래유형")),
        "is_canceled":    is_canceled,
        "cancel_day":     cancel_day,
        "apt_dong":       (item.get("동") or "").strip() or None,
        "jibun":          (item.get("지번") or "").strip() or None,
        "buyer_gbn":      (item.get("매수자") or "").strip() or None,
    }


# 전용면적 동일 거래 판정 허용 오차 — 소수 2자리(0.01㎡) 반올림 경계의 절반보다 조금 크게.
# 스냅샷은 면적을 소수 4자리로 내보내지만, 과거 스냅샷(2자리)을 복원한 DB와
# API 원값(4자리)을 비교해도 같은 거래로 판정되도록 넉넉히 잡는다(133.29 ≈ 133.295).
AREA_MATCH_TOLERANCE = 0.0055


def area_key(area) -> float | None:
    """중복 판정용 전용면적 키 — 소수 2자리 반올림.

    v1.13.0까지 스냅샷을 `round(area, 2)`로 내보냈으므로, 같은 함수로 키를 만들어야
    과거 행(133.29)과 API 원값(133.295)이 같은 키가 된다(1e-9 보정을 더하면 133.3으로
    갈라져 매 재수집마다 중복이 다시 쌓인다).
    """
    if area is None:
        return None
    try:
        return round(float(area), 2)
    except (TypeError, ValueError):
        return None


def _area_filter_conditions(base_q, exclusive_area: float | None):
    """면적이 같은(소수 2자리 기준) 행만 남기는 필터를 덧붙인다.

    기준값은 반올림한 키가 아니라 API 원값이다 — 반올림 키를 중심으로 창을 잡으면
    133.295(키 133.3)와 과거 행 133.29(키 133.29)가 0.005 차이로 갈라진다.
    """
    if exclusive_area is None:
        return base_q.filter(Transaction.area.is_(None))
    return base_q.filter(
        Transaction.area.isnot(None),
        Transaction.area >= exclusive_area - AREA_MATCH_TOLERANCE,
        Transaction.area <= exclusive_area + AREA_MATCH_TOLERANCE,
    )


def _tx_dedup_key(f: dict) -> tuple:
    try:
        price = int(f["price_raw"])
    except ValueError:
        price = 0
    try:
        area = float(f["area_raw"])
    except ValueError:
        area = 0.0
    try:
        floor = int(f["floor_raw"]) if f["floor_raw"] else None
    except (ValueError, TypeError):
        floor = None
    deal_date = f"{f['year']}-{f['month']}-{f['day']}" if f["year"] else None
    return (f["apt_name"], f["dong_code"], deal_date, price, floor, area_key(area))


def is_legacy_korean_response(raw_items: list[dict] | None) -> bool:
    """항목에 법정동코드가 없는 구형(한글 필드) 응답인지.

    영문 필드(신규) 응답에는 항목마다 시군구·법정동 코드(sggCd·umdCd)가 있어 구 단위 1회
    호출로도 동별 저장이 가능하다. 한글 필드(구형) 응답에는 없어서 호출한 동 코드로만
    저장할 수 있으므로, 이때는 동별 호출 경로를 유지한다.

    빈 응답(해당 월 거래 0건)은 형식을 판별할 수 없고 동별로 다시 불러도 결과가 같으므로
    구형으로 보지 않는다(빈 응답 때문에 수집 방식이 바뀌지 않게).
    """
    return bool(raw_items) and "aptNm" not in raw_items[0]


def save_transactions(
    db: Session,
    dong_code: str,
    raw_items: list[dict],
    counts_by_dong: dict[str, int] | None = None,
) -> int:
    """실거래 응답을 저장한다.

    `counts_by_dong` 을 주면 저장한 신규 건수를 **항목의 법정동코드별**로 채워 준다.
    구 단위 1회 응답(동 코드가 항목에 실린 응답)을 한 번에 저장하면서도 동별
    CollectLog 건수를 남길 수 있게 하려는 것이다.
    """
    saved = 0
    updated_meta = 0
    skipped_no_name = 0
    skipped_dup = 0
    canceled_seen = 0
    direct_seen = 0
    complexes_touched: set[int] = set()

    if raw_items:
        fmt = "영문" if "aptNm" in raw_items[0] else "한글"
        print(f"[SAVE] 수신 {len(raw_items)}건, dong_code={dong_code}, 필드형식={fmt}")

    # 사전 스캔: 같은 응답에 정상 신고와 해제 신고가 같은 키로 함께 오면 **해제를 우선**한다.
    # (국토부 API는 해제된 거래를 원 신고 행과 해제 행 두 줄로 내려주는 경우가 있어,
    #  정상 건을 그대로 저장하면 해제된 거래가 유효 거래로 살아나 통계를 오염시킨다.)
    parsed_items = [_parse_item(item, dong_code) for item in raw_items]
    canceled_keys = {
        _tx_dedup_key(f) for f in parsed_items
        if f["apt_name"] and f["is_canceled"] == 1
    }
    valid_keys = {
        _tx_dedup_key(f) for f in parsed_items
        if f["apt_name"] and f["is_canceled"] == 0
    } - canceled_keys

    for f in parsed_items:
        if not f["apt_name"]:
            skipped_no_name += 1
            continue

        if f["is_canceled"]:
            canceled_seen += 1
        if f["deal_type"] == "직거래":
            direct_seen += 1

        # 같은 응답에 해제 신고가 있는 거래의 정상 행은 저장하지 않는다(해제 우선).
        if not f["is_canceled"] and _tx_dedup_key(f) in canceled_keys:
            skipped_dup += 1
            continue

        actual_code = f["dong_code"]
        complex_obj = (
            db.query(Complex)
            .filter(Complex.name == f["apt_name"], Complex.dong_code == actual_code)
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
                address=f["address"],
                build_year=build_year,
            )
            db.add(complex_obj)
            db.flush()

        try:
            exclusive_area = float(f["area_raw"])
        except ValueError:
            exclusive_area = 0.0

        unit_type = find_or_create_unit_type(db, complex_obj.id, exclusive_area)
        complexes_touched.add(complex_obj.id)

        try:
            price = int(f["price_raw"])
        except ValueError:
            price = 0

        year, month, day = f["year"], f["month"], f["day"]
        deal_date = f"{year}-{month}-{day}" if year else None

        try:
            floor = int(f["floor_raw"]) if f["floor_raw"] else None
        except (ValueError, TypeError):
            floor = None

        is_canceled = f["is_canceled"]
        dedup_key = (f["apt_name"], actual_code, deal_date, price, floor, area_key(exclusive_area))

        # 면적은 소수 2자리 기준으로 비교한다. 스냅샷 복원값(과거 84.92)과
        # API 원값(84.9231)을 정확 일치로 비교하면 매 재수집마다 전 거래가 중복 INSERT된다(A-1).
        base_q = _area_filter_conditions(
            db.query(Transaction).filter(
                Transaction.complex_id == complex_obj.id,
                Transaction.deal_date == deal_date,
                Transaction.price == price,
                Transaction.floor == floor,
            ),
            exclusive_area,
        )

        if is_canceled == 1:
            existing_canceled = base_q.filter(Transaction.is_canceled == 1).first()
            if existing_canceled:
                changed = False
                if not existing_canceled.deal_type and f["deal_type"]:
                    existing_canceled.deal_type = f["deal_type"]
                    changed = True
                if not existing_canceled.cancel_day and f["cancel_day"]:
                    existing_canceled.cancel_day = f["cancel_day"]
                    changed = True
                if changed:
                    updated_meta += 1
                skipped_dup += 1
                continue

            # 동일 키에 정상 신고 건이 없고 기존 DB에 정상 건이 있었다면 해제 상태로 전환
            if dedup_key not in valid_keys:
                existing_valids = base_q.filter(
                    or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None))
                ).all()
                if existing_valids:
                    # 과거 중복 적재로 같은 거래가 여러 벌 남아 있어도 정상 행은 모두 해제 처리한다.
                    for existing_valid in existing_valids:
                        existing_valid.is_canceled = 1
                        existing_valid.cancel_day = f["cancel_day"] or existing_valid.cancel_day
                        if f["deal_type"]:
                            existing_valid.deal_type = f["deal_type"]
                        if f["apt_dong"]:
                            existing_valid.apt_dong = f["apt_dong"]
                        if f["jibun"]:
                            existing_valid.jibun = f["jibun"]
                        if f["buyer_gbn"]:
                            existing_valid.buyer_gbn = f["buyer_gbn"]
                    updated_meta += 1
                    skipped_dup += 1
                    continue
        else:
            existing_valid = base_q.filter(
                or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None))
            ).first()
            if existing_valid:
                changed = False
                if not existing_valid.deal_type and f["deal_type"]:
                    existing_valid.deal_type = f["deal_type"]
                    changed = True
                if existing_valid.is_canceled is None:
                    existing_valid.is_canceled = 0
                    changed = True
                if not existing_valid.apt_dong and f["apt_dong"]:
                    existing_valid.apt_dong = f["apt_dong"]
                    changed = True
                if not existing_valid.jibun and f["jibun"]:
                    existing_valid.jibun = f["jibun"]
                    changed = True
                if not existing_valid.buyer_gbn and f["buyer_gbn"]:
                    existing_valid.buyer_gbn = f["buyer_gbn"]
                    changed = True
                if changed:
                    updated_meta += 1
                skipped_dup += 1
                continue

        db.add(Transaction(
            complex_id=complex_obj.id,
            unit_type_id=unit_type.id,
            price=price,
            floor=floor,
            deal_date=deal_date,
            area=exclusive_area,
            deal_type=f["deal_type"],
            is_canceled=is_canceled,
            cancel_day=f["cancel_day"],
            apt_dong=f["apt_dong"],
            jibun=f["jibun"],
            buyer_gbn=f["buyer_gbn"],
        ))
        saved += 1
        if counts_by_dong is not None:
            counts_by_dong[actual_code] = counts_by_dong.get(actual_code, 0) + 1

    print(
        f"[SAVE] 완료 → 신규={saved}, 중복={skipped_dup}(메타보강={updated_meta}), "
        f"해제={canceled_seen}, 직거래={direct_seen}, 이름없음={skipped_no_name}"
    )

    for cid in complexes_touched:
        relabel_unit_types(db, cid)

    db.commit()
    return saved


async def collect_dong(db: Session, dong_code: str, months: int = 3) -> int:
    today = date.today()
    total = 0
    for i in range(months):
        month_offset = today.month - i
        year = today.year
        while month_offset <= 0:
            month_offset += 12
            year -= 1
        yyyymm = f"{year}{str(month_offset).zfill(2)}"
        raw = await fetch_transactions(dong_code, yyyymm)
        total += save_transactions(db, dong_code, raw)
    return total


# ─── 배치: 전체 동 자동 수집 (APScheduler 에서 호출) ─────────────────────────

def _group_regions_by_lawd(regions: list[Region]) -> dict[str, list[Region]]:
    """Region 목록을 시군구(lawd_cd) 단위로 묶는다 — 국토부 API 조회 단위와 같다."""
    groups: dict[str, list[Region]] = {}
    for region in regions:
        code = (region.dong_code or "").strip()
        if len(code) < 5:
            continue
        groups.setdefault(code[:5], []).append(region)
    return groups


async def collect_all_dongs() -> dict:
    """전체 동 실거래 자동 수집(APScheduler 매일 실행).

    국토부 아파트매매 실거래 API는 **시군구(LAWD_CD) 단위** 응답을 준다. 예전에는 동마다
    호출해 같은 응답을 동 수만큼(6개 구 86개 동 → 86회) 다시 받았다. 응답 항목에
    법정동코드(sggCd·umdCd)가 실려 있어 구 단위 1회 호출로 저장이 가능하므로,
    구 단위로 묶어 호출하고(6회) 동별 CollectLog 는 저장 결과를 동 코드로 나눠 남긴다.

    한글 필드(구형) 응답처럼 항목에 동 코드가 없는 경우에만 동별 호출로 되돌아간다.
    끝에 실제 호출 횟수를 담은 요약 dict 를 돌려준다(운영·테스트 확인용).
    """
    from database import SessionLocal
    from services.bjdong_codes import canonical_region_code

    db = SessionLocal()
    summary = {"regions": 0, "lawd_codes": 0, "lawd_calls": 0, "dong_calls": 0, "errors": 0}
    try:
        regions = db.query(Region).all()
        today = date.today()
        first_of_month = today.replace(day=1)
        last_month_last = first_of_month - timedelta(days=1)

        yyyymms = [
            f"{today.year}{str(today.month).zfill(2)}",
            f"{last_month_last.year}{str(last_month_last.month).zfill(2)}",
        ]

        groups = _group_regions_by_lawd(regions)
        summary["regions"] = sum(len(v) for v in groups.values())
        summary["lawd_codes"] = len(groups)
        expected = len(groups) * len(yyyymms)
        print(
            f"[Batch] 전체 수집 시작: {summary['regions']}개 동 · {len(groups)}개 구, "
            f"대상월={yyyymms}, 예상 호출≈{expected}회(구 단위)"
        )

        legacy_format = False  # 항목에 동 코드가 없는 구형 응답을 만나면 True
        for lawd_cd, dong_regions in sorted(groups.items()):
            per_dong: dict[str, int] = {}
            status = "ok"
            error_msg = None
            try:
                for yyyymm in yyyymms:
                    counts: dict[str, int] = {}
                    raw = [] if legacy_format else await fetch_transactions(lawd_cd, yyyymm)
                    if legacy_format:
                        # 구형(한글 필드) 응답: 항목에 동 코드가 없어 동별로 다시 조회한다.
                        for region in dong_regions:
                            dong_code = (region.dong_code or "").strip()
                            raw_dong = await fetch_transactions(dong_code, yyyymm)
                            save_transactions(db, dong_code, raw_dong, counts_by_dong=counts)
                            summary["dong_calls"] += 1
                    elif is_legacy_korean_response(raw):
                        legacy_format = True
                        for region in dong_regions:
                            dong_code = (region.dong_code or "").strip()
                            raw_dong = await fetch_transactions(dong_code, yyyymm)
                            save_transactions(db, dong_code, raw_dong, counts_by_dong=counts)
                            summary["dong_calls"] += 1
                    else:
                        # 구 응답 1회를 항목의 법정동코드별로 나눠 저장한다(빈 응답 포함).
                        save_transactions(db, lawd_cd, raw, counts_by_dong=counts)
                        summary["lawd_calls"] += 1
                    for code, cnt in counts.items():
                        # 리(里) 코드로 저장된 건은 소속 읍면 코드로 올려 동별 집계에 넣는다.
                        canonical = canonical_region_code(code) or code
                        per_dong[canonical] = per_dong.get(canonical, 0) + cnt
            except Exception as e:
                status = "error"
                error_msg = str(e)[:500]
                summary["errors"] += 1
                print(f"[Batch] {lawd_cd} 오류: {e}")

            # CollectLog 는 기존과 같이 동(법정동코드 10자리) 단위로 남긴다.
            for region in dong_regions:
                dong_code = (region.dong_code or "").strip()
                db.add(CollectLog(
                    dong_code=dong_code,
                    count=per_dong.get(dong_code, 0),
                    status=status,
                    error_msg=error_msg,
                    source="batch",
                ))
            db.commit()

        print(
            "[Batch] 전체 수집 완료 — "
            f"API 호출 {summary['lawd_calls']}회(구 단위) + {summary['dong_calls']}회(동 단위)"
        )
    finally:
        db.close()
    return summary
