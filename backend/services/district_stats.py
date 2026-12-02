from __future__ import annotations
from datetime import date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import Region, Complex, Transaction, News
from services.region_rules import DISTRICTS, REGION_LTV, REGION_RULES

PYEONG = 3.3058  # 1평 = 3.3058 m²


def get_complex_ids_for_district(db: Session, lawd_cd: str) -> list[int]:
    """시군구 코드(5자리) prefix로 직접 조회해 미등록 법정동 단지도 누락 없이 포함."""
    return [
        c.id for c in
        db.query(Complex).filter(Complex.dong_code.like(lawd_cd + "%")).all()
    ]


def _avg_ppp(db: Session, complex_ids: list[int], from_date: str, to_date: str) -> float | None:
    if not complex_ids:
        return None
    rows = (
        db.query(Transaction.price, Transaction.area)
        .filter(
            Transaction.complex_id.in_(complex_ids),
            Transaction.area.isnot(None),
            Transaction.area > 0,
            Transaction.deal_date >= from_date,
            Transaction.deal_date <= to_date,
        )
        .all()
    )
    vals = [p / (a / PYEONG) for p, a in rows if a and a > 0]
    return round(sum(vals) / len(vals), 0) if vals else None


def _deal_count(db: Session, complex_ids: list[int], from_date: str, to_date: str) -> int:
    if not complex_ids:
        return 0
    return (
        db.query(func.count(Transaction.id))
        .filter(
            Transaction.complex_id.in_(complex_ids),
            Transaction.deal_date >= from_date,
            Transaction.deal_date <= to_date,
        )
        .scalar() or 0
    )


def _news_sentiment(db: Session, sigungu: str, city: str, days: int = 7) -> float | None:
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    rows = []
    if sigungu:
        rows = (
            db.query(News.sentiment)
            .filter(
                News.region.like(f"%{sigungu}%"),
                News.published_at >= cutoff,
            )
            .all()
        )
    if not rows and city:
        rows = (
            db.query(News.sentiment)
            .filter(
                News.region.like(f"%{city}%"),
                News.published_at >= cutoff,
            )
            .all()
        )
    if not rows:
        return None
    score_map = {
        "호재": 1, "악재": -1, "중립": 0,
        "positive": 1, "negative": -1, "neutral": 0,
    }
    scores = [score_map.get(r.sentiment, 0) for r in rows if r.sentiment]
    return round(sum(scores) / len(scores), 2) if scores else None


def _date_str(months_ago: int) -> str:
    today = date.today()
    y, m = today.year, today.month - months_ago
    while m <= 0:
        m += 12
        y -= 1
    return f"{y}-{m:02d}-01"


def get_district_stats(db: Session) -> list[dict]:
    today_str = date.today().isoformat()
    d3  = _date_str(3)
    d6  = _date_str(6)
    d12 = _date_str(12)
    d15 = _date_str(15)

    results = []
    for lawd_cd, name, regulation in DISTRICTS:
        cids = get_complex_ids_for_district(db, lawd_cd)
        ltv = REGION_LTV.get(lawd_cd, {"ltv_no_home": 70, "ltv_1home": 50})

        cur_ppp     = _avg_ppp(db, cids, d3, today_str)
        prev3m_ppp  = _avg_ppp(db, cids, d6, d3)
        prev1y_ppp  = _avg_ppp(db, cids, d15, d12)

        price_change_3m = (
            round((cur_ppp - prev3m_ppp) / prev3m_ppp * 100, 1)
            if cur_ppp and prev3m_ppp else None
        )
        price_change_1y = (
            round((cur_ppp - prev1y_ppp) / prev1y_ppp * 100, 1)
            if cur_ppp and prev1y_ppp else None
        )

        cnt_3m      = _deal_count(db, cids, d3, today_str)
        cnt_prev_3m = _deal_count(db, cids, d6, d3)
        deal_change = (
            round((cnt_3m - cnt_prev_3m) / cnt_prev_3m * 100, 1)
            if cnt_prev_3m > 0 else None
        )

        city = name.split()[0]
        sigungu = REGION_RULES.get(lawd_cd, {}).get("sigungu", "")
        sentiment = _news_sentiment(db, sigungu, city, days=7)

        results.append({
            "district_code": lawd_cd,
            "district_name": name,
            "avg_price_per_pyeong": cur_ppp,
            "price_change_3m": price_change_3m,
            "price_change_1y": price_change_1y,
            "deal_count_3m": cnt_3m,
            "deal_count_change": deal_change,
            "regulation_type": regulation,
            "ltv_no_home": ltv["ltv_no_home"],
            "news_sentiment_7d": sentiment,
        })

    return results
