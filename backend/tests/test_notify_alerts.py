"""텔레그램 알림 발송기(notify_alerts.py) 단위 테스트 (Phase 13-4 / B-3).

검증 항목:
1. 문구 포맷 (단지명·평형·억 가격·날짜/층·목표가·3M 중위 대비 할인율·라이브 링크)
2. tx_id 기반 중복 발송 방지 (동일 거래 2회차 발송 0건)
3. 7일 보관 만료 정리
4. 발송 실패·자격증명 미설정 시 예외 없이 안전 종료 & 실패 항목은 미발송 상태 유지
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.notify_alerts import (
    build_consolidated_message,
    load_sent_state,
    run_notify,
    save_sent_state,
)


SAMPLE_ALERTS = {
    "generated_at": "2026-12-04 07:05",
    "items": [
        {
            "id": 1,
            "tx_id": 88001,
            "complex_id": 1040,
            "complex_name": "기흥역더퍼스트푸르지오",
            "unit_type_label": "84",
            "alert_type": "BELOW_TARGET",
            "price": 95000,
            "floor": 23,
            "target_price": 95000,
            "discount_pct": 4.2,
            "deal_date": "2026-11-20",
            "message": "목표가(95,000만) 이하 거래 도달",
        },
        {
            "id": 2,
            "tx_id": 88002,
            "complex_id": 36,
            "complex_name": "힐스테이트기흥",
            "unit_type_label": "84",
            "alert_type": "DISCOUNT_5",
            "price": 102100,
            "floor": 12,
            "target_price": 110000,
            "discount_pct": 19.4,
            "deal_date": "2026-12-01",
            "message": "직전 3개월 중위가 대비 -19.4% 급매 포착",
        },
    ],
}


def test_message_formatting():
    msg = build_consolidated_message(SAMPLE_ALERTS["items"], generated_at="2026-12-04 07:05")
    first_line = msg.splitlines()[0]
    assert "[웹·07:00] 생성 07:05" in first_line
    assert msg.count("07:05") == 1
    assert "기흥역더퍼스트푸르지오 84㎡ 9.50억" in msg
    assert "(11-20, 23층)" in msg
    assert "목표 9.5억 도달" in msg
    assert "직전 3개월 중위 대비 -4.2%" in msg
    assert "https://hyosungkwon.github.io/sweethome/#/complex/1040" in msg
    assert "힐스테이트기흥 84㎡ 10.21억" in msg


def test_delayed_generated_time_shown_once_on_first_line():
    """작업 7-2: 지연 실행 시각(16:24)이 첫 줄 `[웹·07:00]` 뒤에 1회만 표기된다(중복 시각 없음)."""
    mixed_items = [
        *SAMPLE_ALERTS["items"],
        {
            "id": 99,
            "listing_id": "L-DELAY-1",
            "complex_id": 1040,
            "complex_name": "기흥역더퍼스트푸르지오",
            "unit_type_label": "84",
            "alert_type": "LISTING_BARGAIN",
            "dong": "102",
            "floor": 8,
            "price": 97000,
            "status": "하락",
            "is_bargain": True,
            "gap_pct": -5.6,
        },
    ]
    msg = build_consolidated_message(mixed_items, generated_at="2026-12-08 16:24")
    first_line = msg.splitlines()[0]
    assert "[웹·07:00] 생성 16:24" in first_line
    assert "(2026-12-08)" in first_line
    assert msg.count("16:24") == 1


def test_dedup_prevents_double_send_and_prunes_after_7_days(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "999999")

    alerts_path = tmp_path / "alerts.json"
    state_path = tmp_path / "state" / "alert_sent.json"
    alerts_path.write_text(json.dumps(SAMPLE_ALERTS, ensure_ascii=False), encoding="utf-8")

    sent_payloads: list[str] = []

    def fake_sender(msg, token, chat_id):
        sent_payloads.append(msg)
        return True, "ok"

    t0 = datetime(2026, 12, 4, 7, 0, tzinfo=timezone.utc)

    # 1차 실행: 신규 2건 → 1통 발송
    r1 = run_notify(alerts_path=alerts_path, state_path=state_path, sender=fake_sender, now=t0)
    assert r1["status"] == "sent"
    assert r1["sent"] == 2
    assert len(sent_payloads) == 1

    # 2차 실행(같은 날/다음 날): 같은 거래 → 발송 0건
    r2 = run_notify(
        alerts_path=alerts_path,
        state_path=state_path,
        sender=fake_sender,
        now=t0 + timedelta(days=1),
    )
    assert r2["status"] == "no_new_alerts"
    assert r2["sent"] == 0
    assert len(sent_payloads) == 1

    # 8일 경과 후: 7일 보관 만료되어 오래된 키 자동 정리
    pruned = load_sent_state(state_path, now=t0 + timedelta(days=8))
    assert pruned == {}


def test_failure_does_not_mark_sent_and_missing_creds_skips(tmp_path, monkeypatch):
    alerts_path = tmp_path / "alerts.json"
    state_path = tmp_path / "state" / "alert_sent.json"
    alerts_path.write_text(json.dumps(SAMPLE_ALERTS, ensure_ascii=False), encoding="utf-8")

    # 1) 시크릿 미설정 시 안전 스킵
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    r_skip = run_notify(alerts_path=alerts_path, state_path=state_path)
    assert r_skip["status"] == "skipped_no_creds"
    assert not state_path.exists()

    # 2) API 오류 발생 시 예외 없이 error 반환 + 상태 파일 미기록(다음 실행 재시도 가능)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:BAD")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "999999")
    r_err = run_notify(
        alerts_path=alerts_path,
        state_path=state_path,
        sender=lambda msg, tok, cid: (False, "Unauthorized"),
    )
    assert r_err["status"] == "error"
    assert not state_path.exists()


def test_missing_creds_writes_step_summary_and_source_tag(tmp_path, monkeypatch):
    """작업 1-4 / 4-3: 키 미설정 시 GITHUB_STEP_SUMMARY에 발송 생략 사유가 기록된다."""
    alerts_path = tmp_path / "alerts.json"
    state_path = tmp_path / "state" / "alert_sent.json"
    summary_path = tmp_path / "step_summary.md"
    alerts_path.write_text(json.dumps(SAMPLE_ALERTS, ensure_ascii=False), encoding="utf-8")

    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))

    r_skip = run_notify(alerts_path=alerts_path, state_path=state_path)
    assert r_skip["status"] == "skipped_no_creds"
    assert "TELEGRAM_BOT_TOKEN 미설정" in r_skip["reason"]
    summary_text = summary_path.read_text(encoding="utf-8")
    assert "TELEGRAM_BOT_TOKEN 미설정 — 발송 생략" in summary_text

    # 테스트 모드 dry-run에도 [웹·07:00] 출처 태그 포함
    r_test = run_notify(test_mode=True, dry_run=True)
    assert "[웹·07:00]" in r_test["message"]


def test_watch_targets_and_n8n_v2_role_separation():
    """작업 1: watch_targets.json 단일 소스 통합 & n8n v2 역할 분리(목표가 판정 없음 · 시크릿 미포함)."""
    repo_root = Path(__file__).resolve().parents[2]
    wt_path = repo_root / "watch_targets.json"
    targets = json.loads(wt_path.read_text(encoding="utf-8"))
    by_cid = {int(t["complex_id"]): t for t in targets}

    # NAS 기존 감시 단지(7·96) + 웹 기존 단지(1040·17·36) 통합
    assert {1040, 17, 7, 96, 36}.issubset(set(by_cid.keys()))
    # 1040 목표가는 사용자 확정 전 임의 변경 금지 + TODO(owner) 표시
    assert by_cid[1040]["target_price"] == 95000
    assert "TODO(owner)" in (by_cid[1040].get("note") or "")
    for cid in (1040, 17, 7, 96, 36):
        assert by_cid[cid].get("complex_name"), f"{cid} missing complex_name"

    n8n_path = repo_root / "n8n" / "sweethome-alert-v2.json"
    assert n8n_path.exists()
    raw = n8n_path.read_text(encoding="utf-8")
    wf = json.loads(raw)
    assert wf["nodes"], "n8n v2 must define workflow nodes"
    # watch_targets.json HTTP 동적 로드, 출처 태그 [NAS·07:15], 목표가 판정 제거 확인
    assert "watch_targets.json" in raw
    assert "[NAS·07:15]" in raw
    assert "BELOW_TARGET" not in raw
    assert "DISCOUNT_5" not in raw
    # 환경변수 참조만 사용(하드코딩 시크릿 금지)
    assert "$env.MOLIT_API_KEY" in raw
    assert "$env.TELEGRAM_BOT_TOKEN" in raw
    assert "$env.TELEGRAM_CHAT_ID" in raw

