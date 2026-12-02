import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from database import get_db
from models import Watchlist, AlertLog, Complex, UnitType, Transaction
from schemas import WatchlistCreate, WatchlistUpdate, WatchlistItemOut, AlertLogOut

router = APIRouter()


def _enrich(item: Watchlist, db: Session) -> WatchlistItemOut:
    complex_obj = db.query(Complex).filter(Complex.id == item.complex_id).first()
    unit_type = (
        db.query(UnitType).filter(UnitType.id == item.unit_type_id).first()
        if item.unit_type_id else None
    )

    q = db.query(Transaction).filter(Transaction.complex_id == item.complex_id)
    if item.unit_type_id:
        q = q.filter(Transaction.unit_type_id == item.unit_type_id)
    latest = q.order_by(Transaction.deal_date.desc(), Transaction.id.desc()).first()

    current_price = latest.price if latest else None
    current_date = latest.deal_date if latest else None

    achievement_rate: float | None = None
    if current_price and item.target_price:
        if current_price <= item.target_price:
            achievement_rate = 100.0
        else:
            achievement_rate = round(item.target_price / current_price * 100, 1)

    return WatchlistItemOut(
        id=item.id,
        complex_id=item.complex_id,
        unit_type_id=item.unit_type_id,
        target_price=item.target_price,
        alert_types=json.loads(item.alert_types or "[]"),
        is_active=bool(item.is_active),
        created_at=item.created_at.strftime("%Y-%m-%d") if item.created_at else None,
        complex_name=complex_obj.name if complex_obj else "알 수 없음",
        complex_address=complex_obj.address if complex_obj else None,
        dong_code=complex_obj.dong_code if complex_obj else None,
        unit_type_label=unit_type.area_type if unit_type else None,
        exclusive_area=unit_type.exclusive_area if unit_type else None,
        current_price=current_price,
        current_date=current_date,
        achievement_rate=achievement_rate,
    )


@router.get("/watchlist", response_model=List[WatchlistItemOut])
def get_watchlist(db: Session = Depends(get_db)):
    items = (
        db.query(Watchlist)
        .order_by(Watchlist.created_at.desc())
        .all()
    )
    return [_enrich(item, db) for item in items]


@router.post("/watchlist", response_model=WatchlistItemOut, status_code=201)
def create_watchlist(body: WatchlistCreate, db: Session = Depends(get_db)):
    if not db.query(Complex).filter(Complex.id == body.complex_id).first():
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    item = Watchlist(
        complex_id=body.complex_id,
        unit_type_id=body.unit_type_id,
        target_price=body.target_price,
        alert_types=json.dumps(body.alert_types, ensure_ascii=False),
        is_active=1,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _enrich(item, db)


@router.put("/watchlist/{item_id}", response_model=WatchlistItemOut)
def update_watchlist(item_id: int, body: WatchlistUpdate, db: Session = Depends(get_db)):
    item = db.query(Watchlist).filter(Watchlist.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="즐겨찾기 항목을 찾을 수 없습니다.")

    if body.target_price is not None:
        item.target_price = body.target_price
    if body.alert_types is not None:
        item.alert_types = json.dumps(body.alert_types, ensure_ascii=False)
    if body.is_active is not None:
        item.is_active = 1 if body.is_active else 0

    db.commit()
    db.refresh(item)
    return _enrich(item, db)


@router.delete("/watchlist/{item_id}", status_code=204)
def delete_watchlist(item_id: int, db: Session = Depends(get_db)):
    item = db.query(Watchlist).filter(Watchlist.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="즐겨찾기 항목을 찾을 수 없습니다.")
    db.delete(item)
    db.commit()


@router.post("/telegram/test")
async def test_telegram():
    from services.telegram import send_telegram
    from datetime import datetime
    msg = (
        "✅ <b>SweetHome 텔레그램 연결 성공!</b>\n"
        f"📅 {datetime.now().strftime('%Y.%m.%d %H:%M')}\n"
        "🏠 알림이 이 채팅으로 전송됩니다."
    )
    success = await send_telegram(msg)
    if not success:
        raise HTTPException(status_code=502, detail="텔레그램 발송 실패. BOT_TOKEN / CHAT_ID 확인 필요")
    return {"ok": True, "message": "테스트 메시지 발송 완료"}


@router.get("/alert-logs", response_model=List[AlertLogOut])
def get_alert_logs(limit: int = 30, db: Session = Depends(get_db)):
    logs = (
        db.query(AlertLog)
        .order_by(AlertLog.sent_at.desc())
        .limit(limit)
        .all()
    )
    result = []
    for log in logs:
        wl = db.query(Watchlist).filter(Watchlist.id == log.watchlist_id).first()
        complex_name = None
        unit_label = None
        if wl:
            c = db.query(Complex).filter(Complex.id == wl.complex_id).first()
            complex_name = c.name if c else None
            if wl.unit_type_id:
                ut = db.query(UnitType).filter(UnitType.id == wl.unit_type_id).first()
                unit_label = ut.area_type if ut else None

        result.append(AlertLogOut(
            id=log.id,
            watchlist_id=log.watchlist_id,
            alert_type=log.alert_type,
            price=log.price,
            sent_at=log.sent_at.strftime("%Y-%m-%d %H:%M") if log.sent_at else "",
            message=log.message,
            complex_name=complex_name,
            unit_type_label=unit_label,
        ))
    return result
