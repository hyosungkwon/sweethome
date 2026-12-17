"""
서울 핵심 6개 구(강남·서초·송파·마포·용산·성동) 실거래 집계 → `seoul_leading.json`.

`market_pulse.py` 의 「서울 선행」 신호가 읽는 1순위 데이터다. 기흥구보다 서울 핵심지가
먼저 꺾이는 흐름(세제 매물·대출 규제)을 우리 앱의 데이터로 직접 확인하려는 것이 목적이다.

설계 원칙 (2026-12-17 실측 후 고침)
- **한 번에 2개 구만 갱신한다**(`--max-districts`, 기본 2). 6개 구 × 6개월을 한 번에 받으면
  국토부 API가 응답을 늦게 주며(30초 타임아웃) 07:00 스냅샷이 40분 넘게 걸렸다.
  오래된 구·없는 구를 골라 매일 2개씩 돌리면 3일 안에 6개 구가 모두 채워지고,
  이후에는 3일 주기로 각 구가 갱신된다.
- **부분 수집은 버린다**: 어느 구의 6개월 중 일부만 받았으면 그 구의 이번 수집은 반영하지 않고
  기존 값(있으면)을 유지한다. 최근/직전 3개월 중 한쪽이 비면 증감률이 -100%처럼 왜곡되기 때문이다.
- 수집은 국토부 아파트매매 실거래 API(`MOLIT_API_KEY`)만 쓴다. 키가 없으면 아무것도 쓰지 않는다.
- 단지·거래는 DB에 넣지 않는다. 이 파일은 **구 단위 집계만** 담는다.

실행 예:
    python backend/scripts/collect_seoul_leading.py                 # 오래된 2개 구만
    python backend/scripts/collect_seoul_leading.py --max-districts 6  # 6개 구 전부(수동)
    python backend/scripts/collect_seoul_leading.py --districts 11680,11440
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
DEFAULT_MAX_DISTRICTS = 2      # 하루에 갱신할 구 수(회전)
DEFAULT_MONTHS = 6             # 최근 6개월 조회 → 최근/직전 3개월 창 계산
CALL_TIMEOUT_SEC = 15.0        # 구·월 1회 호출 제한 시간
CALL_RETRIES = 2               # 타임아웃 시 재시도 횟수(총 시도 = retries)
ABORT_AFTER_FAILS = 2          # 한 구에서 연속 실패가 이만큼이면 그 구는 이번에 포기
CALL_DELAY_SEC = 0.3
MAX_AGE_DAYS = 10              # 이보다 오래된 파일은 market_pulse 가 뉴스 신호로 대체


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


# 가격 변화는 "같은 평형"끼리 비접해야 왜곡이 없다(전용 60~85㎡ = 국민·84㎡ 중심).
PRICE_BAND_M2 = (60.0, 85.0)
PRICE_BAND_MIN_SAMPLES = 20


def _median_pyeong_band(rows: list[tuple[str, float, float]]) -> float | None:
    lo, hi = PRICE_BAND_M2
    vals = [p / (a / PYEONG) for _d, p, a in rows if a > 0 and lo <= a <= hi]
    if len(vals) < PRICE_BAND_MIN_SAMPLES:
        return None
    return round(median(vals), 0)


def summarize_district(name: str, code: str, rows: list[tuple[str, float, float]], ref: date,
                       months_collected: int, months_expected: int) -> dict:
    d90 = (ref - timedelta(days=WINDOW_DAYS - 1)).isoformat()
    d180 = (ref - timedelta(days=WINDOW_DAYS * 2 - 1)).isoformat()
    d_prev_end = (ref - timedelta(days=WINDOW_DAYS)).isoformat()
    today_str = ref.isoformat()

    cur = [r for r in rows if d90 <= r[0] <= today_str]
    prev = [r for r in rows if d180 <= r[0] <= d_prev_end]
    # 같은 평형(60~85㎡) 표본이 충분하면 그것으로, 아니면 전체로 가격 변화를 본다.
    ppp_cur = _median_pyeong_band(cur)
    ppp_prev = _median_pyeong_band(prev)
    band = f"{PRICE_BAND_M2[0]:.0f}~{PRICE_BAND_M2[1]:.0f}㎡"
    if ppp_cur is None or ppp_prev is None:
        ppp_cur = _median_pyeong(cur)
        ppp_prev = _median_pyeong(prev)
        band = "전체 평형"
    med_cur = round(median([p for _d, p, _a in cur]), 0) if cur else None
    complete = months_collected >= months_expected and bool(cur) and bool(prev)
    return {
        "code": code,
        "name": name,
        "deal_count_3m": len(cur),
        "deal_count_prev_3m": len(prev),
        "volume_change_pct": _pct(len(cur), len(prev)),
        "price_per_pyeong_3m": ppp_cur,
        "price_per_pyeong_prev": ppp_prev,
        "price_band": band,
        "price_change_3m_pct": _pct(ppp_cur, ppp_prev),
        "median_price_3m": med_cur,
        "rows_collected": len(rows),
        "months_collected": months_collected,
        "complete": complete,
    }


def pick_districts(existing: dict | None, max_count: int, ref: date) -> list[str]:
    """갱신할 구를 고른다 — 없는 구가 먼저, 그 다음 오래된 구 순."""
    stored = {}
    if existing and isinstance(existing.get("districts"), list):
        for d in existing["districts"]:
            if d.get("code"):
                stored[d["code"]] = d

    def age(code: str) -> tuple[int, int]:
        d = stored.get(code)
        if not d or not d.get("rows_collected"):
            return (0, 0)  # 데이터 없음 → 최우선
        try:
            dt = date.fromisoformat(str(d.get("collected_at") or "")[:10])
            return (1, (ref - dt).days)
        except ValueError:
            return (0, 0)

    ranked = sorted(SEOUL_CORE_DISTRICTS, key=age)
    return ranked[:max(0, max_count)]


async def _fetch_month(code: str, ym: str, max_pages: int, timeout: float) -> list[dict]:
    last_err: Exception | None = None
    for attempt in range(max(1, CALL_RETRIES)):
        try:
            items, _debug = await asyncio.wait_for(
                fetch_raw(code + "00000", ym, max_pages=max_pages), timeout=timeout
            )
            return items
        except Exception as e:  # noqa: BLE001 — 타임아웃·API 오류 모두 재시도 대상
            last_err = e
            await asyncio.sleep(1.5 * (attempt + 1))
    raise last_err if last_err else RuntimeError("unknown fetch error")


async def _refresh_district(code: str, name: str, months_list: list[str], ref: date,
                            max_pages: int, timeout: float) -> dict | None:
    """한 구를 새로 집계한다. 한 달이라도 실패하면 None(부분 집계는 쓰지 않는다)."""
    rows: list[tuple[str, float, float]] = []
    months_ok = 0
    consecutive_fails = 0
    for ym in months_list:
        try:
            items = await _fetch_month(code, ym, max_pages, timeout)
            rows.extend(_rows_from_items(items, code))
            months_ok += 1
            consecutive_fails = 0
        except Exception as e:  # noqa: BLE001
            consecutive_fails += 1
            print(f"  [SeoulLeading] {name} {ym} ❌ {type(e).__name__} {str(e)[:60]}")
            if consecutive_fails >= ABORT_AFTER_FAILS:
                print(f"  [SeoulLeading] {name} — 연속 실패로 이번 수집 중단")
                return None
        await asyncio.sleep(CALL_DELAY_SEC)

    if months_ok < len(months_list):
        print(f"  [SeoulLeading] {name} — {months_ok}/{len(months_list)}개월만 수신해 이번 값은 버립니다")
        return None
    summary = summarize_district(name, code, rows, ref, months_ok, len(months_list))
    summary["collected_at"] = ref.isoformat()
    print(
        f"[SeoulLeading] {name} — 3개월 {summary['deal_count_3m']}건"
        f" ({summary['volume_change_pct']}) · 평당 {summary['price_per_pyeong_3m']}"
        f" ({summary['price_change_3m_pct']}) · 직전 {summary['deal_count_prev_3m']}건"
    )
    return summary


async def collect_seoul_leading(
    out_dir: Path,
    months: int = DEFAULT_MONTHS,
    max_pages: int = 2,
    max_districts: int = DEFAULT_MAX_DISTRICTS,
    only_districts: list[str] | None = None,
    today: date | None = None,
    timeout: float = CALL_TIMEOUT_SEC,
    write: bool = True,
) -> dict:
    api_key = (os.getenv("MOLIT_API_KEY") or "").strip()
    ref = today or datetime.now(KST).date()
    if not api_key:
        print("[SeoulLeading] MOLIT_API_KEY 미설정 — 서울 선행지표 수집을 건너뜁니다(뉴스 대체 신호 사용).")
        return {"available": False, "reason": "MOLIT_API_KEY 없음"}

    path = out_dir / "seoul_leading.json"
    existing = None
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            existing = None

    # 기존 값 보관 (구 코드 → 항목)
    merged: dict[str, dict] = {}
    if existing and isinstance(existing.get("districts"), list):
        for d in existing["districts"]:
            if d.get("code") and d.get("rows_collected"):
                merged[d["code"]] = d

    targets = [c for c in (only_districts or pick_districts(existing, max_districts, ref))
               if c in SEOUL_CORE_DISTRICTS]
    if not targets:
        print("[SeoulLeading] 갱신 대상 구가 없습니다.")
    months_list = gen_months(ref, months)
    print(f"[SeoulLeading] 대상 {[SEOUL_CORE_DISTRICTS[c] for c in targets]} · {months}개월 조회")

    results = await asyncio.gather(*[
        _refresh_district(code, SEOUL_CORE_DISTRICTS[code], months_list, ref, max_pages, timeout)
        for code in targets
    ])
    for code, summary in zip(targets, results):
        if summary:
            merged[code] = summary

    if not merged:
        print("[SeoulLeading] 서울 실거래를 한 구도 받지 못했습니다 — 기존 파일을 그대로 둡니다.")
        return existing or {"available": False, "reason": "수집 0건"}

    districts = [merged[code] for code in SEOUL_CORE_DISTRICTS if code in merged]
    counted = [d for d in districts if d.get("complete")]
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
        "districts_counted": len(counted),
        "districts_total": len(SEOUL_CORE_DISTRICTS),
        "totals": {
            "deal_count_3m": total_cur,
            "deal_count_prev_3m": total_prev,
            "volume_change_pct": _pct(total_cur, total_prev),
        },
    }

    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(
            f"[SeoulLeading] 완료 → {path} "
            f"({len(counted)}/{len(SEOUL_CORE_DISTRICTS)}개 구 반영 · 3개월 {total_cur:,}건)"
        )
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="서울 핵심 6개 구 실거래 집계 → seoul_leading.json")
    parser.add_argument(
        "--out",
        type=Path,
        default=BACKEND_DIR.parent / "frontend" / "public" / "data",
        help="출력 디렉터리(기본 frontend/public/data)",
    )
    parser.add_argument("--months", type=int, default=DEFAULT_MONTHS, help="최근 몇 개월을 조회할지(기본 6)")
    parser.add_argument("--max-pages", type=int, default=2, help="월별 최대 페이지 수(기본 2 = 최대 2,000건)")
    parser.add_argument("--max-districts", type=int, default=DEFAULT_MAX_DISTRICTS,
                        help="이번 실행에서 갱신할 구 수(기본 2, 수동 전체 수집은 6)")
    parser.add_argument("--districts", type=str, default="", help="특정 구 코드만(쉼표 구분, 예: 11680,11440)")
    parser.add_argument("--timeout", type=float, default=CALL_TIMEOUT_SEC, help="호출 1회 제한 시간(초)")
    args = parser.parse_args()
    only = [c.strip() for c in args.districts.split(",") if c.strip()] or None
    asyncio.run(collect_seoul_leading(
        args.out,
        months=args.months,
        max_pages=args.max_pages,
        max_districts=args.max_districts,
        only_districts=only,
        timeout=args.timeout,
    ))


if __name__ == "__main__":
    main()
