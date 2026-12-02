from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from database import get_db
from models import CollectLog, Transaction, Complex, UnitType, Region

router = APIRouter()

DISTRICTS = [
    ("41131", "성남 수정구"),
    ("41133", "성남 중원구"),
    ("41135", "성남 분당구"),
    ("41463", "용인 기흥구"),
    ("41465", "용인 수지구+처인구"),
]
MONTHS_EXPECTED = 24


@router.get("/admin/backfill-status")
def backfill_status(db: Session = Depends(get_db)):
    district_rows = []
    total_collected = 0

    for lawd_cd, name in DISTRICTS:
        # 해당 lawd_cd로 backfill 완료된 월 수
        months_done = (
            db.query(func.count())
            .filter(
                CollectLog.dong_code == lawd_cd,
                CollectLog.source == "backfill",
                CollectLog.status == "ok",
            )
            .scalar() or 0
        )

        # 해당 lawd_cd 소속 단지들의 총 거래 건수
        region_codes = [
            r.dong_code for r in
            db.query(Region).filter(Region.dong_code.like(lawd_cd + "%")).all()
        ]
        tx_count = 0
        if region_codes:
            complex_ids = [
                c.id for c in
                db.query(Complex).filter(Complex.dong_code.in_(region_codes)).all()
            ]
            if complex_ids:
                tx_count = (
                    db.query(func.count(Transaction.id))
                    .filter(Transaction.complex_id.in_(complex_ids))
                    .scalar() or 0
                )

        total_collected += months_done
        district_rows.append({
            "lawd_cd": lawd_cd,
            "name": name,
            "months_collected": months_done,
            "months_expected": MONTHS_EXPECTED,
            "percentage": round(months_done / MONTHS_EXPECTED * 100, 1),
            "tx_count": tx_count,
        })

    total_expected = len(DISTRICTS) * MONTHS_EXPECTED
    overall_pct = round(total_collected / total_expected * 100, 1) if total_expected else 0

    last_log = (
        db.query(CollectLog)
        .filter(CollectLog.source == "backfill")
        .order_by(CollectLog.collected_at.desc())
        .first()
    )
    last_run_at = (
        last_log.collected_at.strftime("%Y-%m-%d %H:%M") if last_log else None
    )

    # Prophet 예측 가능 단지 수 (거래 12건 이상)
    eligible_count = (
        db.query(Transaction.complex_id, Transaction.unit_type_id)
        .filter(Transaction.unit_type_id.isnot(None))
        .group_by(Transaction.complex_id, Transaction.unit_type_id)
        .having(func.count() >= 12)
        .count()
    )

    return {
        "districts": district_rows,
        "total_months_expected": total_expected,
        "total_months_collected": total_collected,
        "percentage": overall_pct,
        "last_run_at": last_run_at,
        "eligible_for_prediction": eligible_count,
    }


@router.get("/admin/tx-stats")
def tx_stats(db: Session = Depends(get_db)):
    """단지별 거래 건수 통계 (상위 50개)."""
    rows = (
        db.query(
            Transaction.complex_id,
            Transaction.unit_type_id,
            func.count().label("cnt"),
        )
        .filter(Transaction.unit_type_id.isnot(None))
        .group_by(Transaction.complex_id, Transaction.unit_type_id)
        .order_by(func.count().desc())
        .limit(50)
        .all()
    )

    result = []
    for cid, utid, cnt in rows:
        c = db.query(Complex).filter(Complex.id == cid).first()
        ut = db.query(UnitType).filter(UnitType.id == utid).first()
        result.append({
            "complex_id": cid,
            "complex_name": c.name if c else "?",
            "unit_type_id": utid,
            "unit_type_label": ut.area_type if ut else "?",
            "tx_count": cnt,
            "eligible": cnt >= 12,
        })
    return result
