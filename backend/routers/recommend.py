from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database import get_db
from models import Watchlist, Complex, UnitType, Transaction, Prediction
from services.scorer import compute_score

router = APIRouter()


def _profile_params(
    annual_income: Optional[int] = Query(None),
    cash: Optional[int] = Query(None),
    is_no_home: bool = Query(True),
    existing_monthly: int = Query(0),
    interest_rate: float = Query(3.5),
    loan_period: int = Query(30),
) -> dict:
    return dict(
        annual_income=annual_income, cash=cash,
        is_no_home=is_no_home, existing_monthly=existing_monthly,
        interest_rate=interest_rate, loan_period=loan_period,
    )


@router.get("/recommend/top")
def get_top_recommend(
    limit: int = Query(10),
    profile: dict = Depends(_profile_params),
    db: Session = Depends(get_db),
):
    items = db.query(Watchlist).filter(Watchlist.is_active == 1).all()

    results = []
    for item in items:
        complex_obj = db.query(Complex).filter(Complex.id == item.complex_id).first()
        if not complex_obj:
            continue

        unit_type = None
        if item.unit_type_id:
            unit_type = db.query(UnitType).filter(UnitType.id == item.unit_type_id).first()

        q = db.query(Transaction).filter(Transaction.complex_id == item.complex_id)
        if item.unit_type_id:
            q = q.filter(Transaction.unit_type_id == item.unit_type_id)
        latest = q.order_by(Transaction.deal_date.desc(), Transaction.id.desc()).first()

        pred = None
        if item.unit_type_id:
            pred = db.query(Prediction).filter(
                Prediction.complex_id == item.complex_id,
                Prediction.unit_type_id == item.unit_type_id,
            ).first()

        score = compute_score(db, item.complex_id, item.unit_type_id, **profile)

        results.append({
            "watchlist_id": item.id,
            "complex_id": item.complex_id,
            "complex_name": complex_obj.name,
            "dong_code": complex_obj.dong_code,
            "unit_type_id": item.unit_type_id,
            "unit_type_label": unit_type.area_type if unit_type else None,
            "exclusive_area": unit_type.exclusive_area if unit_type else None,
            "current_price": latest.price if latest else None,
            "pred_12m": pred.pred_12m if pred else None,
            "target_price": item.target_price,
            "score": score,
        })

    results.sort(key=lambda x: x["score"]["total"], reverse=True)
    return results[:limit]


@router.get("/recommend/score/{complex_id}/{unit_type_id}")
def get_score(
    complex_id: int,
    unit_type_id: int,
    profile: dict = Depends(_profile_params),
    db: Session = Depends(get_db),
):
    return compute_score(db, complex_id, unit_type_id, **profile)
