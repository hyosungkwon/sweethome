import os
import json
import httpx
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from models import Watchlist, AlertLog, Transaction, Complex, UnitType

TELEGRAM_API = "https://api.telegram.org"

ALERT_LABELS = {
    "BELOW_TARGET": "목표가 이하 거래",
    "PRICE_DROP_5": "5% 급락",
    "NEW_LOW_52W":  "52주 신저가",
    "VOLUME_SPIKE": "거래량 급증",
}


def _fmt(manwon: int) -> str:
    if manwon >= 10000:
        eok = manwon // 10000
        rem = manwon % 10000
        return f"{eok}억 {rem:,}만" if rem else f"{eok}억"
    return f"{manwon:,}만"


def _get_credentials() -> tuple[str, str, str | None]:
    """(token, chat_id, error_msg) 반환. 정상이면 error_msg=None."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token:
        return "", "", "TELEGRAM_BOT_TOKEN이 .env에 설정되지 않았습니다"
    if not chat_id:
        return token, "", "TELEGRAM_CHAT_ID가 .env에 설정되지 않았습니다"
    return token, chat_id, None


async def send_telegram(message: str) -> bool:
    """메시지 발송. 실패해도 앱이 중단되지 않음."""
    token, chat_id, err = _get_credentials()
    if err:
        print(f"[Telegram] 설정 오류: {err}")
        return False

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    f"{TELEGRAM_API}/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
                )
            if resp.status_code == 200:
                print(f"[Telegram] 발송 성공")
                return True
            # 텔레그램 API 오류 응답 파싱
            body = resp.json()
            tg_err = body.get("description", f"HTTP {resp.status_code}")
            print(f"[Telegram] API 오류 (시도 {attempt+1}/2): {tg_err}")
            if attempt == 0:
                continue  # 1회 재시도
            return False
        except httpx.TimeoutException:
            print(f"[Telegram] 타임아웃 (시도 {attempt+1}/2)")
        except httpx.NetworkError as e:
            print(f"[Telegram] 네트워크 오류 (시도 {attempt+1}/2): {e}")
        except Exception as e:
            print(f"[Telegram] 예외 (시도 {attempt+1}/2): {e}")
            return False  # 알 수 없는 오류는 재시도 없이 종료

    return False


async def send_telegram_detailed(message: str) -> dict:
    """테스트용. 성공/실패 상세 정보를 dict로 반환."""
    token, chat_id, err = _get_credentials()
    if err:
        return {"ok": False, "stage": "config", "error": err}

    # 토큰 형식 검증 (간단히 콜론 포함 여부)
    if ":" not in token:
        return {"ok": False, "stage": "config", "error": "BOT_TOKEN 형식이 잘못됐습니다 (숫자:문자열 형식이어야 함)"}

    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    f"{TELEGRAM_API}/bot{token}/sendMessage",
                    json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
                )
            body = resp.json()
            if resp.status_code == 200 and body.get("ok"):
                print(f"[Telegram] 테스트 발송 성공 → chat_id={chat_id}")
                return {"ok": True, "chat_id": chat_id}

            tg_err = body.get("description", f"HTTP {resp.status_code}")
            # 오류 유형 분류
            stage = "unknown"
            if resp.status_code == 401 or "Unauthorized" in tg_err:
                stage = "token"
                hint = "BOT_TOKEN이 잘못됐습니다. BotFather에서 다시 확인하세요."
            elif "chat not found" in tg_err.lower() or "chat_id" in tg_err.lower():
                stage = "chat_id"
                hint = "CHAT_ID가 잘못됐습니다. /start 후 getUpdates로 재확인하세요."
            elif "blocked" in tg_err.lower():
                stage = "chat_id"
                hint = "봇이 차단됐습니다. 텔레그램에서 봇을 언블록 후 /start를 보내세요."
            else:
                hint = tg_err

            print(f"[Telegram] 테스트 실패 (시도 {attempt+1}/2): {tg_err}")
            if attempt == 0:
                continue
            return {"ok": False, "stage": stage, "error": hint, "raw": tg_err}

        except httpx.TimeoutException:
            print(f"[Telegram] 타임아웃 (시도 {attempt+1}/2)")
            if attempt == 1:
                return {"ok": False, "stage": "network", "error": "요청 타임아웃. 인터넷 연결을 확인하세요."}
        except httpx.NetworkError as e:
            return {"ok": False, "stage": "network", "error": f"네트워크 오류: {e}"}
        except Exception as e:
            return {"ok": False, "stage": "unknown", "error": str(e)}

    return {"ok": False, "stage": "unknown", "error": "알 수 없는 오류"}


async def send_news_alert(news) -> bool:
    emoji = "📈" if news.sentiment == "호재" else "📉" if news.sentiment == "악재" else "📰"
    lines = [
        f"{emoji} <b>[{news.sentiment}] {news.category or '기타'}</b>",
        f"📍 영향지역: {news.region or '미분류'}",
        f"⭐ 영향강도: {int(news.impact_score or 0)}/10",
        f"📋 {news.title[:120]}",
    ]
    if news.url:
        lines.append(f'🔗 <a href="{news.url}">원문 보기</a>')
    return await send_telegram("\n".join(lines))


# ─── 중복 방지 ────────────────────────────────────────────────────────────────

def _recently_sent(db: Session, watchlist_id: int, alert_type: str) -> bool:
    cutoff = datetime.utcnow() - timedelta(days=7)
    return (
        db.query(AlertLog)
        .filter(
            AlertLog.watchlist_id == watchlist_id,
            AlertLog.alert_type == alert_type,
            AlertLog.sent_at >= cutoff,
        )
        .first()
    ) is not None


def _log_alert(db: Session, watchlist_id: int, alert_type: str, price: int, message: str):
    db.add(AlertLog(
        watchlist_id=watchlist_id,
        alert_type=alert_type,
        price=price,
        message=message,
    ))
    db.commit()


# ─── 알림 조건 체크 ──────────────────────────────────────────────────────────

def _latest_tx(db: Session, complex_id: int, unit_type_id: int | None) -> Transaction | None:
    q = (
        db.query(Transaction)
        .filter(Transaction.complex_id == complex_id)
    )
    if unit_type_id:
        q = q.filter(Transaction.unit_type_id == unit_type_id)
    return q.order_by(Transaction.deal_date.desc(), Transaction.id.desc()).first()


def _txs_since(db: Session, complex_id: int, unit_type_id: int | None, days: int) -> list[Transaction]:
    cutoff = (date.today() - timedelta(days=days)).strftime("%Y-%m-%d")
    q = (
        db.query(Transaction)
        .filter(Transaction.complex_id == complex_id, Transaction.deal_date >= cutoff)
    )
    if unit_type_id:
        q = q.filter(Transaction.unit_type_id == unit_type_id)
    return q.all()


def _check_below_target(item: Watchlist, latest: Transaction) -> bool:
    return item.target_price is not None and latest.price <= item.target_price


def _check_price_drop_5(db: Session, item: Watchlist, latest: Transaction) -> bool:
    txs = _txs_since(db, item.complex_id, item.unit_type_id, 90)
    if not txs or len(txs) < 2:
        return False
    avg = sum(t.price for t in txs) / len(txs)
    return latest.price <= avg * 0.95


def _check_new_low_52w(db: Session, item: Watchlist, latest: Transaction) -> bool:
    txs = _txs_since(db, item.complex_id, item.unit_type_id, 365)
    if not txs:
        return False
    return latest.price <= min(t.price for t in txs)


def _check_volume_spike(db: Session, item: Watchlist) -> tuple[bool, int]:
    today = date.today()
    month_start = today.replace(day=1).strftime("%Y-%m-%d")
    q_base = db.query(Transaction).filter(Transaction.complex_id == item.complex_id)
    if item.unit_type_id:
        q_base = q_base.filter(Transaction.unit_type_id == item.unit_type_id)

    current_month_count = q_base.filter(Transaction.deal_date >= month_start).count()

    monthly_counts = []
    for i in range(1, 7):
        m_date = today.replace(day=1) - timedelta(days=i * 28)
        m_start = m_date.replace(day=1).strftime("%Y-%m-%d")
        m_end = (m_date.replace(day=1) + timedelta(days=32)).replace(day=1).strftime("%Y-%m-%d")
        cnt = q_base.filter(
            Transaction.deal_date >= m_start,
            Transaction.deal_date < m_end,
        ).count()
        monthly_counts.append(cnt)

    avg_monthly = sum(monthly_counts) / max(len(monthly_counts), 1)
    triggered = avg_monthly > 0 and current_month_count >= avg_monthly * 2
    return triggered, current_month_count


# ─── 메시지 빌드 ──────────────────────────────────────────────────────────────

def _build_message(
    alert_type: str,
    complex_name: str,
    unit_label: str | None,
    latest: Transaction,
    target_price: int | None,
    from_peak: float | None,
) -> str:
    label = ALERT_LABELS.get(alert_type, alert_type)
    unit_str = f" {unit_label}" if unit_label else ""
    lines = [
        f"🏠 <b>[{label}]</b>",
        f"📌 {complex_name}{unit_str}",
        f"💰 실거래가: {_fmt(latest.price)}",
    ]
    if target_price:
        achieved = "✅" if latest.price <= target_price else ""
        lines.append(f"🎯 목표가: {_fmt(target_price)} 이하 {achieved}")
    lines.append(f"📅 거래일: {(latest.deal_date or '').replace('-', '.')}")
    if from_peak is not None:
        lines.append(f"📊 전고점 대비: {from_peak:+.1f}%")
    return "\n".join(lines)


def _from_peak(db: Session, item: Watchlist, latest: Transaction) -> float | None:
    txs = _txs_since(db, item.complex_id, item.unit_type_id, 365)
    if not txs:
        return None
    max_price = max(t.price for t in txs)
    if max_price == 0:
        return None
    return round((latest.price - max_price) / max_price * 100, 1)


# ─── 전체 체크 진입점 ─────────────────────────────────────────────────────────

async def check_and_notify_all() -> None:
    from database import SessionLocal

    _, _, config_err = _get_credentials()
    if config_err:
        print(f"[Alert] 텔레그램 미설정, 알림 스킵: {config_err}")
        return

    db = SessionLocal()
    try:
        items = (
            db.query(Watchlist)
            .filter(Watchlist.is_active == 1)
            .all()
        )
        print(f"[Alert] 알림 조건 체크: {len(items)}개 항목")

        for item in items:
            alert_types = json.loads(item.alert_types or "[]")
            if not alert_types:
                continue

            complex_obj = db.query(Complex).filter(Complex.id == item.complex_id).first()
            unit_type = (
                db.query(UnitType).filter(UnitType.id == item.unit_type_id).first()
                if item.unit_type_id else None
            )
            complex_name = complex_obj.name if complex_obj else "알 수 없음"
            unit_label = unit_type.area_type if unit_type else None

            latest = _latest_tx(db, item.complex_id, item.unit_type_id)
            if not latest:
                continue

            peak_pct = _from_peak(db, item, latest)

            for alert_type in alert_types:
                if _recently_sent(db, item.id, alert_type):
                    continue

                triggered = False

                if alert_type == "BELOW_TARGET":
                    triggered = _check_below_target(item, latest)
                elif alert_type == "PRICE_DROP_5":
                    triggered = _check_price_drop_5(db, item, latest)
                elif alert_type == "NEW_LOW_52W":
                    triggered = _check_new_low_52w(db, item, latest)
                elif alert_type == "VOLUME_SPIKE":
                    triggered, _ = _check_volume_spike(db, item)

                if triggered:
                    msg = _build_message(
                        alert_type, complex_name, unit_label,
                        latest, item.target_price, peak_pct,
                    )
                    try:
                        success = await send_telegram(msg)
                        status = "발송 완료" if success else "발송 실패 (로그만 저장)"
                        print(f"[Alert] {complex_name} {alert_type} → {status}")
                    except Exception as e:
                        print(f"[Alert] {complex_name} {alert_type} 발송 중 예외: {e}")
                    _log_alert(db, item.id, alert_type, latest.price, msg)
    finally:
        db.close()
