from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, timedelta
from database import get_db
from models import Complex, Transaction, CollectLog, UnitType, Rent
from schemas import PricePoint, PriceSummary, CollectStatus
from services.market_analytics import compute_floor_stats, compute_recent_bargains
from services.molit_rent import compute_rent_metrics

router = APIRouter()

PERIOD_DAYS = {"3m": 90, "6m": 180, "1y": 365, "2y": 730, "3y": 1095}


def _not_canceled():
    return or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None))


def _not_direct():
    return or_(Transaction.deal_type.is_(None), Transaction.deal_type != "직거래")


def _cutoff_date(period: str) -> str:
    days = PERIOD_DAYS.get(period, 365)
    return (date.today() - timedelta(days=days)).strftime("%Y-%m-%d")


@router.get("/prices/{complex_id}", response_model=List[PricePoint])
def get_prices(
    complex_id: int,
    unit_type_id: Optional[int] = None,
    period: str = "1y",
    include_direct: bool = False,
    db: Session = Depends(get_db),
):
    if not db.query(Complex).filter(Complex.id == complex_id).first():
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    cutoff = _cutoff_date(period)
    q = (
        db.query(Transaction)
        .filter(
            Transaction.complex_id == complex_id,
            Transaction.deal_date >= cutoff,
            _not_canceled(),
        )
    )
    if not include_direct:
        q = q.filter(_not_direct())
    if unit_type_id is not None:
        q = q.filter(Transaction.unit_type_id == unit_type_id)

    txs = q.order_by(Transaction.deal_date.asc(), Transaction.price.asc()).all()
    return [
        PricePoint(
            deal_date=tx.deal_date,
            price=tx.price,
            floor=tx.floor,
            area=tx.area,
            deal_type=tx.deal_type,
        )
        for tx in txs
    ]


@router.get("/prices/{complex_id}/summary", response_model=PriceSummary)
def get_price_summary(
    complex_id: int,
    unit_type_id: Optional[int] = None,
    period: str = "1y",
    include_direct: bool = False,
    db: Session = Depends(get_db),
):
    if not db.query(Complex).filter(Complex.id == complex_id).first():
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    cutoff = _cutoff_date(period)
    base_q = db.query(Transaction).filter(
        Transaction.complex_id == complex_id,
        Transaction.deal_date >= cutoff,
    )
    if unit_type_id is not None:
        base_q = base_q.filter(Transaction.unit_type_id == unit_type_id)

    canceled_count = base_q.filter(Transaction.is_canceled == 1).count()
    direct_count = base_q.filter(_not_canceled(), Transaction.deal_type == "직거래").count()

    q = base_q.filter(_not_canceled())
    if not include_direct:
        q = q.filter(_not_direct())

    txs = q.order_by(Transaction.deal_date.desc(), Transaction.id.desc()).all()

    if not txs:
        return PriceSummary(
            recent_price=None,
            max_price=None,
            min_price=None,
            avg_price=None,
            deal_count=0,
            from_peak=None,
            last_deal_date=None,
            canceled_count=canceled_count,
            direct_count=direct_count,
            period_start=cutoff,
            period_end=date.today().isoformat(),
        )

    prices = [tx.price for tx in txs]
    recent_price = txs[0].price
    max_price = max(prices)
    min_price = min(prices)
    avg_price = sum(prices) // len(prices)
    deal_count = len(prices)
    from_peak = round((recent_price - max_price) / max_price * 100, 1) if max_price else None

    return PriceSummary(
        recent_price=recent_price,
        max_price=max_price,
        min_price=min_price,
        avg_price=avg_price,
        deal_count=deal_count,
        from_peak=from_peak,
        last_deal_date=txs[0].deal_date,
        canceled_count=canceled_count,
        direct_count=direct_count,
        period_start=cutoff,
        period_end=txs[0].deal_date,
    )


@router.get("/collect/status", response_model=CollectStatus)
def get_collect_status(db: Session = Depends(get_db)):
    last = (
        db.query(CollectLog)
        .order_by(CollectLog.collected_at.desc())
        .first()
    )
    latest_deal = (
        db.query(func.max(Transaction.deal_date))
        .filter(_not_canceled())
        .scalar()
    )
    stale_days = None
    if latest_deal:
        try:
            stale_days = max(0, (date.today() - date.fromisoformat(latest_deal[:10])).days)
        except ValueError:
            stale_days = None
    if not last:
        return CollectStatus(
            last_collected_at=None,
            last_dong_code=None,
            data_latest_deal_date=latest_deal,
            data_stale_days=stale_days,
        )
    return CollectStatus(
        last_collected_at=last.collected_at.strftime("%Y.%m.%d %H:%M"),
        last_dong_code=last.dong_code,
        data_latest_deal_date=latest_deal,
        data_stale_days=stale_days,
    )


@router.get("/prices/{complex_id}/floors")
def get_floor_stats(
    complex_id: int,
    unit_type_id: Optional[int] = None,
    period: str = "3y",
    include_direct: bool = False,
    db: Session = Depends(get_db),
):
    if not db.query(Complex).filter(Complex.id == complex_id).first():
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    cutoff = _cutoff_date(period)
    q = db.query(Transaction).filter(
        Transaction.complex_id == complex_id,
        Transaction.deal_date >= cutoff,
        _not_canceled(),
    )
    if not include_direct:
        q = q.filter(_not_direct())
    if unit_type_id is not None:
        q = q.filter(Transaction.unit_type_id == unit_type_id)

    txs = [
        {"id": t.id, "deal_date": t.deal_date, "price": t.price, "floor": t.floor, "area": t.area, "is_canceled": 0}
        for t in q.all()
    ]
    return compute_floor_stats(txs)


@router.get("/prices/{complex_id}/rent")
def get_rent_metrics(
    complex_id: int,
    unit_type_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    c_obj = db.query(Complex).filter(Complex.id == complex_id).first()
    if not c_obj:
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    from statistics import median
    from services.region_rules import REGION_RULES

    tx_q = db.query(Transaction).filter(
        Transaction.complex_id == complex_id,
        _not_canceled(),
        _not_direct(),
    )
    if unit_type_id is not None:
        tx_q = tx_q.filter(Transaction.unit_type_id == unit_type_id)
    all_sales = tx_q.order_by(Transaction.deal_date.desc(), Transaction.id.desc()).all()

    sale_price = None
    sale_price_basis = "매매 3개월 중위가"
    ref_date = None
    if all_sales:
        ref_date = all_sales[0].deal_date
        try:
            cut_3m = (date.fromisoformat(ref_date[:10]) - timedelta(days=90)).isoformat()
        except ValueError:
            cut_3m = ""
        prices_3m = [t.price for t in all_sales if (t.deal_date or "") >= cut_3m and t.price]
        if prices_3m:
            sale_price = int(round(median(prices_3m)))
        else:
            sale_price = all_sales[0].price
            sale_price_basis = "최근 매매 실거래가"

    area = 84.9
    if unit_type_id is not None:
        ut_obj = db.query(UnitType).filter(UnitType.id == unit_type_id).first()
        if ut_obj and ut_obj.exclusive_area:
            area = float(ut_obj.exclusive_area)
    lawd = (c_obj.dong_code or "")[:5]
    rule = REGION_RULES.get(lawd, {})
    is_regulated = rule.get("type") in ("투기과열", "조정대상")

    # 구 단위 수집 월 수(6개월 미만이면 전세가율 미표시 — 작업 2 원칙)
    district_rent_dates = (
        db.query(Rent.deal_date)
        .join(Complex, Rent.complex_id == Complex.id)
        .filter(Complex.dong_code.like(f"{lawd}%"))
        .all()
        if lawd
        else []
    )
    coverage_months = len({d[:7] for (d,) in district_rent_dates if d and len(d) >= 7})

    r_q = db.query(Rent).filter(Rent.complex_id == complex_id)
    if unit_type_id is not None:
        r_q = r_q.filter(Rent.unit_type_id == unit_type_id)
    rent_rows = [
        {
            "id": r.id,
            "unit_type_id": r.unit_type_id,
            "deal_date": r.deal_date,
            "deposit": r.deposit,
            "monthly_rent": r.monthly_rent,
            "floor": r.floor,
            "area": r.area,
            "contract_type": r.contract_type,
            "is_canceled": r.is_canceled or 0,
        }
        for r in r_q.all()
    ]
    return compute_rent_metrics(
        sale_price,
        rent_rows,
        ref_date=ref_date,
        window_days=90,
        min_months=6,
        coverage_months=coverage_months,
        area=area,
        is_no_home=True,
        is_regulated=is_regulated,
        sale_price_basis=sale_price_basis,
    )


@router.get("/market/bargains")
def get_market_bargains(
    lawd_cd: Optional[str] = None,
    days: int = 30,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    """최근 N일 직전 3개월 중위가 대비 할인율 상위 급매 거래."""
    cut_120 = (date.today() - timedelta(days=days + 100)).isoformat()
    tx_rows = (
        db.query(Transaction)
        .filter(
            Transaction.deal_date >= cut_120,
            _not_canceled(),
            _not_direct(),
        )
        .all()
    )
    tx_dicts = [
        {
            "id": t.id,
            "complex_id": t.complex_id,
            "unit_type_id": t.unit_type_id,
            "deal_date": t.deal_date,
            "price": t.price,
            "floor": t.floor,
            "area": t.area,
            "deal_type": t.deal_type,
            "is_canceled": 0,
        }
        for t in tx_rows
    ]
    complex_lookup = {
        c.id: {"id": c.id, "name": c.name, "dong_code": c.dong_code}
        for c in db.query(Complex).all()
    }
    unit_lookup = {
        u.id: {"id": u.id, "area_type": u.area_type, "exclusive_area": u.exclusive_area}
        for u in db.query(UnitType).all()
    }
    return compute_recent_bargains(
        tx_dicts,
        complex_lookup,
        unit_lookup,
        days=days,
        min_discount=2.0,
        limit=limit,
        lawd_cd=lawd_cd,
    )
