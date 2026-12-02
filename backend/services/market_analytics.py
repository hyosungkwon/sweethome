"""급매 탐지(B-2) · 층수 구간별 시세 분리(B-3) · 전고점 회복률(B-6) 분석 모듈.

프론트엔드 동일 구현: frontend/src/utils/marketAnalytics.js
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import median
from typing import Iterable


BARGAIN_MIN_SAMPLES = 3
FLOOR_MIN_SAMPLES = 3


def classify_discount_badge(discount_pct: float | None) -> str | None:
    if discount_pct is None:
        return None
    if discount_pct >= 5.0:
        return "급매"
    if discount_pct >= 2.0:
        return "저렴"
    if discount_pct <= -5.0:
        return "신고가"
    return None


def _shift_days_str(deal_date: str, days: int) -> str:
    try:
        d = date.fromisoformat(deal_date[:10])
        return (d - timedelta(days=days)).isoformat()
    except Exception:
        return ""


def compute_tx_discounts(txs: list[dict]) -> list[dict]:
    """같은 단지·평형 거래 리스트에 직전 90일 중위가 대비 할인율(discount_pct) 부착.

    입력 각 원소: {id, complex_id, unit_type_id, deal_date, price, floor, area, ...}
    반환: ref_price, sample_count, discount_pct, badge 필드가 추가된 리스트.
    """
    by_unit: dict[tuple[int, int | None], list[dict]] = defaultdict(list)
    for t in txs:
        key = (t.get("complex_id", 0), t.get("unit_type_id"))
        by_unit[key].append(t)

    out: list[dict] = []
    for key, group in by_unit.items():
        # 날짜 오름차순 정렬
        ordered = sorted(group, key=lambda x: (x.get("deal_date") or "", x.get("id") or 0))
        for idx, t in enumerate(ordered):
            d_str = t.get("deal_date") or ""
            cutoff = _shift_days_str(d_str, 90)
            ref_prices = [
                other["price"]
                for j, other in enumerate(ordered)
                if j != idx
                and other.get("price")
                and cutoff <= (other.get("deal_date") or "") <= d_str
            ]
            if len(ref_prices) >= BARGAIN_MIN_SAMPLES and t.get("price"):
                ref_p = int(round(median(ref_prices)))
                disc = round((ref_p - t["price"]) / ref_p * 100, 1) if ref_p > 0 else None
                badge = classify_discount_badge(disc)
            else:
                ref_p = None
                disc = None
                badge = None
            enriched = dict(t)
            enriched["ref_price"] = ref_p
            enriched["sample_count"] = len(ref_prices)
            enriched["discount_pct"] = disc
            enriched["badge"] = badge
            out.append(enriched)
    return out


def compute_recent_bargains(
    all_txs: list[dict],
    complex_lookup: dict[int, dict],
    unit_lookup: dict[int, dict],
    *,
    days: int = 30,
    min_discount: float = 2.0,
    limit: int = 30,
    lawd_cd: str | None = None,
) -> list[dict]:
    """전체 유효 거래 중 최신 거래일 기준 최근 N일 급매 TOP 리스트 산출."""
    valid = [t for t in all_txs if t.get("deal_date") and t.get("price") and not t.get("is_canceled") and t.get("deal_type") != "직거래"]
    if not valid:
        return []

    latest_date = max(t["deal_date"] for t in valid)
    cutoff = _shift_days_str(latest_date, days)

    if lawd_cd:
        prefix = lawd_cd[:5]
        valid = [t for t in valid if (complex_lookup.get(t["complex_id"], {}).get("dong_code") or "").startswith(prefix)]

    # 최근 30일 거래가 존재하는 (complex_id, unit_type_id)만 할인율 계산해 속도 최적화
    active_keys = {
        (t["complex_id"], t.get("unit_type_id"))
        for t in valid
        if t["deal_date"] >= cutoff
    }
    scoped = [t for t in valid if (t["complex_id"], t.get("unit_type_id")) in active_keys]
    enriched = compute_tx_discounts(scoped)

    candidates = [
        t for t in enriched
        if t["deal_date"] >= cutoff
        and t["discount_pct"] is not None
        and t["discount_pct"] >= min_discount
        and t["sample_count"] >= BARGAIN_MIN_SAMPLES
    ]
    candidates.sort(key=lambda x: (-x["discount_pct"], x["deal_date"]), reverse=False)
    candidates.sort(key=lambda x: (-x["discount_pct"], -int(x["deal_date"].replace("-", ""))))

    results = []
    for t in candidates[:limit]:
        c = complex_lookup.get(t["complex_id"], {})
        ut = unit_lookup.get(t.get("unit_type_id"), {})
        results.append({
            "tx_id": t.get("id"),
            "complex_id": t["complex_id"],
            "complex_name": c.get("name", "?"),
            "dong_code": c.get("dong_code", ""),
            "unit_type_id": t.get("unit_type_id"),
            "unit_type_label": ut.get("area_type"),
            "exclusive_area": ut.get("exclusive_area") or t.get("area"),
            "deal_date": t["deal_date"],
            "floor": t.get("floor"),
            "price": t["price"],
            "ref_price": t["ref_price"],
            "discount_pct": t["discount_pct"],
            "sample_count": t["sample_count"],
            "badge": t["badge"],
        })
    return results


def compute_floor_stats(txs: Iterable[dict]) -> dict:
    """층수 구간별(저층 1~5 / 중층 6~15 / 고층 16+ / 로얄층 상위 20%) 시세 통계."""
    valid = [
        t for t in txs
        if t.get("floor") is not None and t.get("price") and not t.get("is_canceled")
    ]
    if not valid:
        return {
            "total_count": 0,
            "royal_min_floor": None,
            "floor_premium_pct": None,
            "tiers": [],
        }

    floors_sorted = sorted(int(t["floor"]) for t in valid)
    p80_idx = min(len(floors_sorted) - 1, int(len(floors_sorted) * 0.8))
    royal_min_floor = floors_sorted[p80_idx]

    def _summarize(key: str, label: str, rows: list[dict]) -> dict:
        ordered = sorted(rows, key=lambda x: (x.get("deal_date") or "", x.get("id") or 0), reverse=True)
        prices = [int(r["price"]) for r in ordered]
        cnt = len(prices)
        insufficient = cnt < FLOOR_MIN_SAMPLES
        return {
            "key": key,
            "label": label,
            "count": cnt,
            "insufficient": insufficient,
            "avg_price": int(round(sum(prices) / cnt)) if cnt else None,
            "median_price": int(round(median(prices))) if cnt else None,
            "min_price": min(prices) if cnt else None,
            "max_price": max(prices) if cnt else None,
            "recent_5": [
                {
                    "deal_date": r.get("deal_date"),
                    "floor": r.get("floor"),
                    "price": r.get("price"),
                    "area": r.get("area"),
                }
                for r in ordered[:5]
            ],
        }

    low_rows = [t for t in valid if 1 <= int(t["floor"]) <= 5]
    mid_rows = [t for t in valid if 6 <= int(t["floor"]) <= 15]
    high_rows = [t for t in valid if int(t["floor"]) >= 16]
    royal_rows = [t for t in valid if int(t["floor"]) >= royal_min_floor]

    low_s = _summarize("low", "저층 (1~5층)", low_rows)
    mid_s = _summarize("mid", "중층 (6~15층)", mid_rows)
    high_s = _summarize("high", "고층 (16층+)", high_rows)
    royal_s = _summarize("royal", f"로얄층 ({royal_min_floor}층+ · 상위 20%)", royal_rows)

    premium = None
    if not low_s["insufficient"] and not high_s["insufficient"] and low_s["median_price"]:
        premium = round((high_s["median_price"] - low_s["median_price"]) / low_s["median_price"] * 100, 1)

    return {
        "total_count": len(valid),
        "royal_min_floor": royal_min_floor,
        "floor_premium_pct": premium,
        "tiers": [low_s, mid_s, high_s, royal_s],
    }
