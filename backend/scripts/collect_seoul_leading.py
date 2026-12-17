"""
서울 핵심 6개 구(강남·서초·송파·마포·용산·성동) 실거래 집계 → `seoul_leading.json`.

`market_pulse.py` 의 「서울 선행」 신호가 읽는 1순위 데이터다. 기흥구보다 서울 핵심지가
먼저 꺾이는 흐름(세제 매물·대출 규제)을 우리 앱의 데이터로 직접 확인하려는 것이 목적이다.

- 수집은 국토부 아파트매매 실거래 API(`MOLIT_API_KEY`)만 쓴다. 키가 없으면 아무것도 쓰지 않고
  `available: false` 를 돌려준다(로컬·CI 모두 파이프라인을 실패시키지 않는다).
- 단지·거래는 DB에 넣지 않는다. 이 파일은 **구 단위 집계만** 담는다(스냅샷 크기·기존 기능 영향 없음).
- 신고 기한(계약 후 30일) 때문에 최근 구간은 잠정치다. 그래서 `window` 날짜를 파일에 남긴다.

실행 예:
    python backend/scripts/collect_seoul_leading.py
    python backend/scripts/collect_seoul_leading.py --months 6 --max-pages 2 --out frontend/public/data
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median

BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from services.district_stats import PYEONG
from services.market_pulse import SEOUL_CORE_DISTRICTS
from services.molit import _parse_item, fetch_raw

KST = timezone(timedelta(hours=9))
WINDOW_DAYS = 90
CALL_DELAY_SEC = 0.45


def gen_months(today: date, n: int) -> list[str]:
    """오늘 기준 과거 n개월 YYYYMM(최신 → 오래된 순)."""
    out: list[str] = []
    y, m = today.year, today.month
    for _ in range(n):
        out.append(f"{y}{str(m).zfill(2)}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return out


def _row_date(f: dict) -> str | None:
    try:
        y = str(f.get("year") or "").strip()
        m = str(f.get("month") or "").strip().zfill(2)
        d = str(f.get("day") or "").strip().zfill(2)
        if len(y) == 4:
            return f"{y}-{m}-{d}"
    except Exception:  # noqa: BLE001
        return None
    return None


def _rows_from_items(items: list[dict], lawd_cd: str) -> list[tuple[str, float, float]]:
    """(deal_date, price_man, area) — 해제 신고·가격 0건은 버린다."""
    rows: list[tuple[str, float, float]] = []
    for item in items:
        f = _parse_item(item, lawd_cd + "00000")
        if not f.get("apt_name") or f.get("is_canceled"):
            continue
        try:
            price = float(str(f.get("price_raw") or "0").replace(",", ""))
            area = float(str(f.get("area_raw") or "0"))
        except (TypeError, ValueError):
            continue
        deal_date = _row_date(f)
        if price <= 0 or area <= 0 or not deal_date:
            continue
        rows.append((deal_date, price, area))
    return rows


def _pct(cur: float | None, prev: float | None) -> float | None:
    if cur is None or prev in (None, 0):
        return None
    return round((cur - prev) / prev * 100, 1)


def _median_pyeong(rows: list[tuple[str, float, float]]) -> float | None:
    vals = [p / (a / PYEONG) for _d, p, a in rows if a > 0]
    return round(median(vals), 0) if vals else None


def summarize_district(name: str, code: str, rows: list[tuple[str, float, float]], ref: date) -> dict:
    d90 = (ref - timedelta(days=WINDOW_DAYS - 1)).isoformat()
    d180 = (ref - timedelta(days=WINDOW_DAYS * 2 - 1)).isoformat()
    d_prev_end = (ref - timedelta(days=WINDOW_DAYS)).isoformat()
    today_str = ref.isoformat()

    cur = [r for r in rows if d90 <= r[0] <= today_str]
    prev = [r for r in rows if d180 <= r[0] <= d_prev_end]
    ppp_cur = _median_pyeong(cur)
    ppp_prev = _median_pyeong(prev)
    med_cur = round(median([p for _d, p, _a in cur]), 0) if cur else None
    return {
        "code": code,
        "name": name,
        "deal_count_3m": len(cur),
        "deal_count_prev_3m": len(prev),
        "volume_change_pct": _pct(len(cur), len(prev)),
        "price_per_pyeong_3m": ppp_cur,
        "price_per_pyeong_prev": ppp_prev,
        "price_change_3m_pct": _pct(ppp_cur, ppp_prev),
        "median_price_3m": med_cur,
    }


async def collect_seoul_leading(
    out_dir: Path,
    months: int = 6,
    max_pages: int = 2,
    today: date | None = None,
    write: bool = True,
) -> dict:
    api_key = (os.getenv("MOLIT_API_KEY") or "").strip()
    ref = today or datetime.now(KST).date()
    if not api_key:
        print("[SeoulLeading] MOLIT_API_KEY 미설정 — 서울 선행지표 수집을 건너뜁니다(뉴스 대체 신호 사용).")
        return {"available": False, "reason": "MOLIT_API_KEY 없음"}

    months_list = gen_months(ref, months)
    districts: list[dict] = []
    failures: list[str] = []

    for code, name in SEOUL_CORE_DISTRICTS.items():
        rows: list[tuple[str, float, float]] = []
        district_failed = False
        for ym in months_list:
            try:
                items, debug = await fetch_raw(code + "00000", ym, max_pages=max_pages)
                rows.extend(_rows_from_items(items, code))
            except Exception as e:  # noqa: BLE001 — 한 달 실패해도 나머지로 집계
                district_failed = True
                failures.append(f"{name} {ym}: {str(e)[:80]}")
                print(f"  [SeoulLeading] {name} {ym} ❌ {str(e)[:80]}")
            await asyncio.sleep(CALL_DELAY_SEC)
        summary = summarize_district(name, code, rows, ref)
        summary["rows_collected"] = len(rows)
        summary["partial"] = district_failed
        districts.append(summary)
        print(
            f"[SeoulLeading] {name} — 3개월 {summary['deal_count_3m']}건"
            f" ({summary['volume_change_pct']}) · 평당 {summary['price_per_pyeong_3m']}"
            f" ({summary['price_change_3m_pct']})"
        )

    collected = [d for d in districts if d["rows_collected"] > 0]
    if not collected:
        print("[SeoulLeading] 서울 실거래를 한 건도 받지 못했습니다 — 파일을 쓰지 않습니다.")
        return {"available": False, "reason": "수집 0건", "failures": failures[:5]}

    total_cur = sum(d["deal_count_3m"] for d in districts)
    total_prev = sum(d["deal_count_prev_3m"] for d in districts)
    data = {
        "schema": 1,
        "available": True,
        "generated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "as_of": ref.isoformat(),
        "source": "molit",
        "months": months_list,
        "window": {
            "current": [(ref - timedelta(days=WINDOW_DAYS - 1)).isoformat(), ref.isoformat()],
            "previous": [
                (ref - timedelta(days=WINDOW_DAYS * 2 - 1)).isoformat(),
                (ref - timedelta(days=WINDOW_DAYS)).isoformat(),
            ],
        },
        "districts": districts,
        "totals": {
            "deal_count_3m": total_cur,
            "deal_count_prev_3m": total_prev,
            "volume_change_pct": _pct(total_cur, total_prev),
        },
        "failures": failures[:5],
    }

    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "seoul_leading.json"
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"[SeoulLeading] 완료 → {path} (6개 구 3개월 {total_cur:,}건)")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="서울 핵심 6개 구 실거래 집계 → seoul_leading.json")
    parser.add_argument(
        "--out",
        type=Path,
        default=BACKEND_DIR.parent / "frontend" / "public" / "data",
        help="출력 디렉터리(기본 frontend/public/data)",
    )
    parser.add_argument("--months", type=int, default=6, help="최근 몇 개월을 조회할지(기본 6)")
    parser.add_argument("--max-pages", type=int, default=2, help="월별 최대 페이지 수(기본 2 = 최대 2,000건)")
    args = parser.parse_args()
    asyncio.run(collect_seoul_leading(args.out, months=args.months, max_pages=args.max_pages))


if __name__ == "__main__":
    main()
