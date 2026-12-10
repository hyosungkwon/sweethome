from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import Optional
from datetime import date, timedelta
from database import get_db
from models import Complex, UnitType, Transaction, News, Prediction, Region
from services.scorer import compute_score
from services.simulator import simulate as _simulate_loan
from services.region_rules import REGULATION_NAME


def _not_canceled():
    return or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None))

PYEONG = 3.3058

router = APIRouter()


def _date_str(months_ago: int) -> str:
    today = date.today()
    y, m = today.year, today.month - months_ago
    while m <= 0:
        m += 12
        y -= 1
    return f"{y}-{m:02d}-01"


def _avg_price(db, cid, utid, from_str, to_str):
    q = db.query(func.avg(Transaction.price)).filter(
        Transaction.complex_id == cid,
        Transaction.deal_date >= from_str,
        Transaction.deal_date <= to_str,
        _not_canceled(),
    )
    if utid:
        q = q.filter(Transaction.unit_type_id == utid)
    v = q.scalar()
    return round(v) if v else None


def _monthly_history(db, cid, utid, months: int = 18):
    today = date.today()
    result = []
    for i in range(months, -1, -1):
        y, m = today.year, today.month - i
        while m <= 0:
            m += 12
            y -= 1
        ym = f"{y}-{m:02d}"
        q = db.query(func.avg(Transaction.price)).filter(
            Transaction.complex_id == cid,
            Transaction.deal_date >= f"{ym}-01",
            Transaction.deal_date <= f"{ym}-31",
            _not_canceled(),
        )
        if utid:
            q = q.filter(Transaction.unit_type_id == utid)
        avg = q.scalar()
        if avg:
            result.append({"month": ym, "price": round(avg)})
    return result


def _loan_sim(current_price, dong_code, annual_income, cash, is_no_home, existing_monthly, interest_rate, loan_period):
    if not annual_income or not current_price:
        return None
    sim = _simulate_loan(
        property_price=current_price,
        cash=cash or 0,
        annual_income=annual_income,
        existing_monthly=existing_monthly,
        is_no_home=is_no_home,
        interest_rate=interest_rate,
        loan_period=loan_period,
        region_code=(dong_code or "")[:5],
    )
    user_cash = cash or 0
    stress_dsr = sim["stress_dsr"]
    if user_cash >= sim["required_cash"] and stress_dsr <= 40:
        affordability = 'ok' if stress_dsr <= 37 else 'tight'
    elif user_cash >= sim["required_cash"] * 0.92 and stress_dsr <= 40:
        affordability = 'tight'
    else:
        affordability = 'no'

    return {
        "max_loan": sim["max_loan"],
        "required_cash": sim["required_cash"],
        "monthly_payment": round(sim["monthly_payment"]),
        "dsr": sim["dsr"],
        "stress_dsr": sim["stress_dsr"],
        "ltv_pct": sim["ltv_pct"],
        "affordability": affordability,
    }


@router.get("/compare")
def compare_units(
    complex_unit_ids: str = Query(...),
    annual_income: Optional[int] = None,
    cash: Optional[int] = None,
    is_no_home: bool = True,
    existing_monthly: int = 0,
    interest_rate: float = 3.5,
    loan_period: int = 30,
    db: Session = Depends(get_db),
):
    pairs = []
    for part in complex_unit_ids.split(",")[:3]:
        try:
            cid_s, utid_s = part.strip().split(":")
            utid = int(utid_s) if utid_s and utid_s not in ("null", "0") else None
            pairs.append((int(cid_s), utid))
        except Exception:
            continue

    today_str = date.today().isoformat()
    d3  = _date_str(3)
    d6  = _date_str(6)
    d12 = _date_str(12)
    d15 = _date_str(15)

    results = []
    for cid, utid in pairs:
        c = db.query(Complex).filter(Complex.id == cid).first()
        if not c:
            continue

        ut = db.query(UnitType).filter(UnitType.id == utid).first() if utid else None

        q = db.query(Transaction).filter(Transaction.complex_id == cid)
        if utid:
            q = q.filter(Transaction.unit_type_id == utid)
        all_txs = q.all()

        current_price = price_per_pyeong = from_peak = None
        if all_txs:
            latest = max(all_txs, key=lambda t: (t.deal_date or '', t.id))
            current_price = latest.price
            if latest.area and latest.area > 0:
                price_per_pyeong = round(current_price / (latest.area / PYEONG))
            max_price = max(t.price for t in all_txs)
            if max_price and current_price:
                from_peak = round((current_price - max_price) / max_price * 100, 1)

        cur_avg  = _avg_price(db, cid, utid, d3, today_str)
        prev3    = _avg_price(db, cid, utid, d6, d3)
        prev6    = _avg_price(db, cid, utid, d12, d6)
        prev12   = _avg_price(db, cid, utid, d15, d12)
        ref = cur_avg or current_price

        # 표본 수(분모) 병기 — 평균·변동률이 몇 건으로 계산됐는지 밝힌다(작은 표본 오해 방지).
        def _count_since(from_str: str) -> int:
            qc = db.query(func.count(Transaction.id)).filter(
                Transaction.complex_id == cid,
                Transaction.deal_date >= from_str,
                Transaction.deal_date <= today_str,
                _not_canceled(),
            )
            if utid:
                qc = qc.filter(Transaction.unit_type_id == utid)
            return int(qc.scalar() or 0)

        valid_all = [t for t in all_txs if not t.is_canceled]
        sample_counts = {
            "all": len(valid_all),
            "m3": _count_since(d3),
            "m6": _count_since(d6),
            "m12": _count_since(d12),
        }
        latest_deal_date = latest.deal_date if all_txs else None
        days_since_deal = None
        if latest_deal_date:
            try:
                days_since_deal = max(0, (date.today() - date.fromisoformat(latest_deal_date[:10])).days)
            except ValueError:
                days_since_deal = None

        price_3m_change = round((ref - prev3)  / prev3  * 100, 1) if ref and prev3  else None
        price_6m_change = round((ref - prev6)  / prev6  * 100, 1) if ref and prev6  else None
        price_1y_change = round((ref - prev12) / prev12 * 100, 1) if ref and prev12 else None

        pred = None
        if utid:
            pred = db.query(Prediction).filter(
                Prediction.complex_id == cid,
                Prediction.unit_type_id == utid,
            ).first()

        score_data = compute_score(
            db, cid, utid,
            annual_income=annual_income,
            cash=cash,
            is_no_home=is_no_home,
            existing_monthly=existing_monthly,
            interest_rate=interest_rate,
            loan_period=loan_period,
        )

        dong_code = c.dong_code or ''
        loan_sim = _loan_sim(
            current_price, dong_code,
            annual_income, cash, is_no_home,
            existing_monthly, interest_rate, loan_period,
        )

        region_code = dong_code[:5]
        regulation = REGULATION_NAME.get(region_code, "일반")

        region_obj = db.query(Region).filter(Region.dong_code == dong_code).first()
        sigungu = region_obj.sigungu if region_obj else None

        news_count = 0
        if sigungu:
            cutoff = (date.today() - timedelta(days=7)).isoformat()
            news_count = (
                db.query(func.count(News.id))
                .filter(News.region.contains(sigungu), News.published_at >= cutoff)
                .scalar() or 0
            )

        results.append({
            "complex_id": cid,
            "unit_type_id": utid,
            "complex_name": c.name,
            "unit_type_label": ut.area_type if ut else None,
            "exclusive_area": ut.exclusive_area if ut else None,
            "build_year": c.build_year,
            "current_price": current_price,
            "latest_deal_date": latest_deal_date,
            "days_since_deal": days_since_deal,
            "sample_counts": sample_counts,
            "price_per_pyeong": price_per_pyeong,
            "from_peak": from_peak,
            "price_3m_change": price_3m_change,
            "price_6m_change": price_6m_change,
            "price_1y_change": price_1y_change,
            "prediction_12m": pred.pred_12m if pred else None,
            "prediction_confidence": pred.confidence if pred else None,
            "recommend_score": score_data,
            "loan_simulation": loan_sim,
            "district_regulation": regulation,
            "nearby_news_count_7d": news_count,
            "walk_to_subway": None,
            "walk_to_school": None,
            "price_history": _monthly_history(db, cid, utid),
        })

    return results
