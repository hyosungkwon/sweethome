from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import List
from database import get_db
from models import Region, Complex, Transaction, UnitType
from schemas import ComplexSummary, ComplexDetail, CollectResult, TransactionOut, UnitTypeOut
from services.molit import collect_dong, fetch_raw

router = APIRouter()

CITY_MAP = {
    "성남시": ["분당구", "수정구", "중원구"],
    "용인시": ["수지구", "기흥구", "처인구"],
}


@router.get("/regions/cities", response_model=List[str])
def get_cities():
    return list(CITY_MAP.keys())


@router.get("/regions/{city}/districts", response_model=List[str])
def get_districts(city: str):
    if city not in CITY_MAP:
        raise HTTPException(status_code=404, detail=f"'{city}'을 찾을 수 없습니다.")
    return CITY_MAP[city]


@router.get("/regions/{district}/dongs", response_model=List[dict])
def get_dongs(district: str, db: Session = Depends(get_db)):
    regions = (
        db.query(Region)
        .filter(Region.sigungu == district)
        .order_by(Region.dong)
        .all()
    )
    if not regions:
        raise HTTPException(status_code=404, detail=f"'{district}'의 동 목록을 찾을 수 없습니다.")
    return [{"dong": r.dong, "dong_code": r.dong_code} for r in regions]


@router.get("/complexes/search", response_model=List[ComplexSummary])
def search_complexes(
    q: str = "",
    lawd_cd: str = "",
    max_price: int | None = None,
    limit: int = 60,
    db: Session = Depends(get_db),
):
    """성남·용인 전체 단지 검색 및 예산 상한 필터."""
    query = db.query(Complex)
    q_clean = (q or "").strip()
    if q_clean:
        like_pat = f"%{q_clean}%"
        query = query.filter(
            (Complex.name.ilike(like_pat)) | (Complex.address.ilike(like_pat))
        )
    if lawd_cd:
        query = query.filter(Complex.dong_code.like(f"{lawd_cd[:5]}%"))

    complexes = query.all()
    if not complexes:
        return []

    cids = [c.id for c in complexes]
    # 단지별 최근 거래일/가격 & 평형 수 집계
    unit_counts = dict(
        db.query(UnitType.complex_id, func.count(UnitType.id))
        .filter(UnitType.complex_id.in_(cids))
        .group_by(UnitType.complex_id)
        .all()
    )

    result = []
    for c in complexes:
        latest = (
            db.query(Transaction)
            .filter(Transaction.complex_id == c.id)
            .order_by(Transaction.deal_date.desc(), Transaction.id.desc())
            .first()
        )
        recent_price = latest.price if latest else None
        if max_price is not None and (recent_price is None or recent_price > max_price):
            continue
        result.append(
            ComplexSummary(
                id=c.id,
                name=c.name,
                dong_code=c.dong_code,
                address=c.address,
                total_units=c.total_units,
                build_year=c.build_year,
                builder=c.builder,
                recent_price=recent_price,
                recent_date=latest.deal_date if latest else None,
                unit_type_count=unit_counts.get(c.id, 0),
            )
        )

    result.sort(key=lambda x: (x.recent_date or "", x.recent_price or 0), reverse=True)
    return result[: max(1, min(limit, 200))]


@router.get("/complexes/dong/{dong_code}", response_model=List[ComplexSummary])
def get_complexes_by_dong(dong_code: str, db: Session = Depends(get_db)):
    # 읍·면을 고르면 그 아래 리 단위 법정동코드로 저장된 단지(예: 처인구 포곡읍 삼계리
    # 4146125021)도 함께 보여야 한다. 동 단위 코드(4113510300)는 리 코드가 없어 영향이 없다.
    code = (dong_code or "").strip()
    query = db.query(Complex)
    if len(code) == 10 and code.endswith("00"):
        query = query.filter(or_(Complex.dong_code == code, Complex.dong_code.like(f"{code[:8]}%")))
    else:
        query = query.filter(Complex.dong_code == code)
    complexes = query.all()

    result = []
    for c in complexes:
        # 최근 거래 1건
        latest = (
            db.query(Transaction)
            .filter(Transaction.complex_id == c.id)
            .order_by(Transaction.deal_date.desc())
            .first()
        )
        unit_count = (
            db.query(func.count(UnitType.id))
            .filter(UnitType.complex_id == c.id)
            .scalar()
        )
        result.append(
            ComplexSummary(
                id=c.id,
                name=c.name,
                dong_code=c.dong_code,
                address=c.address,
                total_units=c.total_units,
                build_year=c.build_year,
                builder=c.builder,
                recent_price=latest.price if latest else None,
                recent_date=latest.deal_date if latest else None,
                unit_type_count=unit_count or 0,
            )
        )

    result.sort(key=lambda x: (x.recent_date or "") , reverse=True)
    return result


@router.get("/complexes/{complex_id}", response_model=ComplexDetail)
def get_complex_detail(complex_id: int, db: Session = Depends(get_db)):
    c = db.query(Complex).filter(Complex.id == complex_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    unit_types = db.query(UnitType).filter(UnitType.complex_id == c.id).all()
    recent_txs = (
        db.query(Transaction)
        .filter(Transaction.complex_id == c.id)
        .order_by(Transaction.deal_date.desc())
        .limit(20)
        .all()
    )

    return ComplexDetail(
        id=c.id,
        name=c.name,
        dong_code=c.dong_code,
        address=c.address,
        total_units=c.total_units,
        build_year=c.build_year,
        builder=c.builder,
        unit_types=[UnitTypeOut.model_validate(ut) for ut in unit_types],
        recent_transactions=[TransactionOut.model_validate(tx) for tx in recent_txs],
    )


@router.get("/collect/debug/{dong_code}")
async def debug_collect(dong_code: str, months: int = 1):
    """API 응답 원문 확인용 디버그 엔드포인트."""
    from datetime import date
    today = date.today()
    results = []
    for i in range(min(months, 3)):
        m = today.month - i
        y = today.year
        while m <= 0:
            m += 12; y -= 1
        yyyymm = f"{y}{str(m).zfill(2)}"
        try:
            items, debug = await fetch_raw(dong_code, yyyymm)
            sample = items[0] if items else None
            results.append({
                "yyyymm": yyyymm,
                "debug": debug,
                "sample_item": sample,
            })
        except Exception as e:
            results.append({"yyyymm": yyyymm, "error": str(e)})
    return {"dong_code": dong_code, "lawd_cd": dong_code[:5], "results": results}


@router.post("/collect/{dong_code}", response_model=CollectResult)
async def collect_transactions(dong_code: str, months: int = 12, db: Session = Depends(get_db)):
    region = db.query(Region).filter(Region.dong_code == dong_code).first()
    if not region:
        raise HTTPException(status_code=404, detail=f"dong_code '{dong_code}' 를 찾을 수 없습니다.")

    months = max(1, min(months, 60))
    try:
        count = await collect_dong(db, dong_code, months=months)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"국토부 API 오류: {str(e)}")

    return CollectResult(
        dong_code=dong_code,
        collected=count,
        message=f"{region.dong} 실거래가 {count}건 수집 완료 ({months}개월)",
    )
