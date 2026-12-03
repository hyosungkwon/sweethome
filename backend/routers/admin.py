from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from database import get_db
from models import CollectLog, Transaction, Complex, UnitType, Region
from services.region_rules import DEFAULT_BACKFILL_MONTHS, DISTRICT_LIST as DISTRICTS

router = APIRouter()

MONTHS_EXPECTED = DEFAULT_BACKFILL_MONTHS - 1  # 직전 35개월 완료 기준 (당월은 신고 대기)


def _expected_yyyymm_set(n: int) -> tuple[set[str], str]:
    """당월(신고 대기)을 제외한 직전 n개월(YYYYMM)과 당월 문자열 반환."""
    today = date.today()
    current_ym = f"{today.year}{str(today.month).zfill(2)}"
    out = set()
    y, m = today.year, today.month
    for idx in range(n + 1):
        if idx > 0:
            out.add(f"{y}{str(m).zfill(2)}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return out, current_ym


@router.get("/admin/backfill-status")
def backfill_status(db: Session = Depends(get_db)):
    district_rows = []
    total_collected = 0
    total_zero_tx = 0

    expected_yms, current_ym = _expected_yyyymm_set(MONTHS_EXPECTED)
    not_canceled = or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None))

    for lawd_cd, name in DISTRICTS:
        # CollectLog 중 status='ok' & count > 0 인 월 (직전 35개월 대상 내)
        months_done = (
            db.query(func.count(func.distinct(CollectLog.yyyymm)))
            .filter(
                CollectLog.dong_code == lawd_cd,
                CollectLog.source == "backfill",
                CollectLog.status == "ok",
                CollectLog.count > 0,
                CollectLog.yyyymm.in_(expected_yms),
            )
            .scalar() or 0
        )
        zero_tx_months = (
            db.query(func.count(func.distinct(CollectLog.yyyymm)))
            .filter(
                CollectLog.dong_code == lawd_cd,
                CollectLog.source == "backfill",
                CollectLog.status == "ok",
                CollectLog.count == 0,
                CollectLog.yyyymm.in_(expected_yms),
            )
            .scalar() or 0
        )
        cur_month_done = (
            db.query(func.count(func.distinct(CollectLog.yyyymm)))
            .filter(
                CollectLog.dong_code == lawd_cd,
                CollectLog.source == "backfill",
                CollectLog.status == "ok",
                CollectLog.count > 0,
                CollectLog.yyyymm == current_ym,
            )
            .scalar() or 0
        ) > 0

        # 해당 lawd_cd 소속 단지들의 총 거래 건수 (해제 제외)
        complex_ids = [
            c.id for c in
            db.query(Complex).filter(Complex.dong_code.like(lawd_cd + "%")).all()
        ]
        tx_count = 0
        if complex_ids:
            tx_count = (
                db.query(func.count(Transaction.id))
                .filter(Transaction.complex_id.in_(complex_ids), not_canceled)
                .scalar() or 0
            )

        months_done = min(months_done, MONTHS_EXPECTED)
        total_collected += months_done
        total_zero_tx += zero_tx_months
        district_rows.append({
            "lawd_cd": lawd_cd,
            "name": name,
            "months_collected": months_done,
            "zero_tx_months": zero_tx_months,
            "months_expected": MONTHS_EXPECTED,
            "current_month": current_ym,
            "current_month_pending": not cur_month_done,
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
        "total_zero_tx_months": total_zero_tx,
        "current_month": current_ym,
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
