from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from database import get_db
from models import Complex, Transaction
from services.district_stats import get_district_stats, get_complex_ids_for_district, get_volume_matrix, PYEONG

router = APIRouter()


@router.get("/districts/compare")
def district_compare(db: Session = Depends(get_db)):
    return get_district_stats(db)


@router.get("/districts/volume-matrix")
def district_volume_matrix(months: int = 36, db: Session = Depends(get_db)):
    return get_volume_matrix(db, months=months)


@router.get("/districts/{district_code}/top-complexes")
def district_top_complexes(district_code: str, db: Session = Depends(get_db)):
    cids = get_complex_ids_for_district(db, district_code)
    if not cids:
        return []

    rows = (
        db.query(
            Transaction.complex_id,
            func.count().label("cnt"),
            func.avg(Transaction.price).label("avg_price"),
            func.avg(Transaction.area).label("avg_area"),
        )
        .filter(Transaction.complex_id.in_(cids))
        .group_by(Transaction.complex_id)
        .order_by(func.count().desc())
        .limit(5)
        .all()
    )

    result = []
    for cid, cnt, avg_price, avg_area in rows:
        c = db.query(Complex).filter(Complex.id == cid).first()
        ppp = (
            round(avg_price / (avg_area / PYEONG))
            if avg_price and avg_area and avg_area > 0 else None
        )
        result.append({
            "complex_id": cid,
            "complex_name": c.name if c else "?",
            "tx_count": cnt,
            "avg_price": round(avg_price) if avg_price else None,
            "avg_price_per_pyeong": ppp,
            "build_year": c.build_year if c else None,
        })
    return result
