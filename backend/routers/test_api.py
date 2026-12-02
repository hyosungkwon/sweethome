from fastapi import APIRouter
from datetime import datetime

router = APIRouter()


@router.post("/test/telegram")
async def test_telegram():
    """
    텔레그램 연동 end-to-end 테스트.
    성공 시: {"ok": true, "chat_id": "..."}
    실패 시: {"ok": false, "stage": "config|token|chat_id|network|unknown", "error": "설명", "fix": "해결방법"}
    """
    from services.telegram import send_telegram_detailed

    msg = (
        "✅ <b>SweetHome 텔레그램 연동 테스트</b>\n"
        f"📅 {datetime.now().strftime('%Y.%m.%d %H:%M:%S')}\n"
        "🏠 이 메시지가 보이면 알림이 정상 작동합니다."
    )
    result = await send_telegram_detailed(msg)

    if result["ok"]:
        return {"ok": True, "message": "테스트 메시지 발송 완료", "chat_id": result.get("chat_id")}

    # 단계별 해결 힌트 추가
    stage = result.get("stage", "unknown")
    hints = {
        "config": (
            "backend/.env 파일에 다음 두 줄을 추가하세요:\n"
            "TELEGRAM_BOT_TOKEN=123456:ABC...\n"
            "TELEGRAM_CHAT_ID=123456789"
        ),
        "token": (
            "BotFather(@BotFather)에서 /mybots → 봇 선택 → API Token 으로 토큰을 재확인하세요."
        ),
        "chat_id": (
            "1) 텔레그램에서 내 봇에게 /start 전송\n"
            "2) 브라우저에서 아래 URL 접속 후 'id' 값 확인:\n"
            "   https://api.telegram.org/bot{BOT_TOKEN}/getUpdates\n"
            "3) .env의 TELEGRAM_CHAT_ID에 그 숫자값 입력"
        ),
        "network": "서버의 인터넷 연결 또는 방화벽을 확인하세요.",
    }

    return {
        "ok": False,
        "stage": stage,
        "error": result.get("error"),
        "fix": hints.get(stage, "백엔드 콘솔 로그를 확인하세요."),
        "raw": result.get("raw"),
    }
