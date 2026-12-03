"""07:00 스냅샷 갱신 연동 텔레그램 급매·목표가 알림 발송기 (Phase 13-4 / B-3).

기능:
1. frontend/public/data/alerts.json 에서 BELOW_TARGET · DISCOUNT_5 · NEW_LOW_52W 항목을 읽는다.
2. state/alert_sent.json (7일 보관)을 조회해 동일 (tx_id, alert_type) 중복 발송을 차단한다.
3. 신규 항목을 1통의 요약 HTML 메시지로 묶어 텔레그램(TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)으로 발송한다.
4. 자격증명 미설정·네트워크 오류 시에도 워크플로를 실패시키지 않고(기본 exit 0) 로그만 남긴다.

실행 예:
  python backend/scripts/notify_alerts.py --dry-run
  python backend/scripts/notify_alerts.py --test
  python backend/scripts/notify_alerts.py --alerts frontend/public/data/alerts.json --state state/alert_sent.json
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ALERTS_PATH = REPO_ROOT / "frontend" / "public" / "data" / "alerts.json"
DEFAULT_STATE_PATH = REPO_ROOT / "state" / "alert_sent.json"
DEFAULT_LIVE_URL = "https://hyosungkwon.github.io/sweethome"

SUPPORTED_TYPES = {"BELOW_TARGET", "DISCOUNT_5", "NEW_LOW_52W"}
RETENTION_DAYS = 7
TELEGRAM_API = "https://api.telegram.org"

TYPE_LABEL = {
    "BELOW_TARGET": "🎯 목표가 도달",
    "DISCOUNT_5": "🔥 급매(3M 대비 -5%+)",
    "NEW_LOW_52W": "📉 52주 신저가",
}


def format_eok(manwon: int | None) -> str:
    """만원 단위 가격을 '9.50억' / '10.21억' 또는 '8,500만' 형식으로 표기."""
    if manwon is None:
        return "-"
    if manwon >= 10000:
        return f"{manwon / 10000:.2f}억"
    return f"{manwon:,}만"


def format_target_eok(manwon: int | None) -> str:
    if manwon is None:
        return "-"
    if manwon >= 10000:
        val = manwon / 10000
        return f"{val:.1f}억" if abs(val * 10 - round(val * 10)) < 1e-6 else f"{val:.2f}억"
    return f"{manwon:,}만"


def make_dedup_key(item: dict) -> str:
    """동일 거래(tx_id)와 알림 유형 조합에 대한 고유 중복 방지 키 생성."""
    alert_type = str(item.get("alert_type") or "")
    tx_id = item.get("tx_id")
    if tx_id is not None:
        return f"{alert_type}:tx:{tx_id}"
    cid = item.get("complex_id") or 0
    deal_date = item.get("deal_date") or ""
    price = item.get("price") or 0
    return f"{alert_type}:fallback:{cid}:{deal_date}:{price}"


def load_sent_state(state_path: Path, now: datetime | None = None) -> dict[str, str]:
    """발송 이력 로드 및 7일 초과 항목 자동 정리."""
    if not state_path.exists():
        return {}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        entries = raw.get("sent", raw) if isinstance(raw, dict) else {}
    except Exception:
        return {}

    ref = now or datetime.now(timezone.utc)
    cutoff = ref - timedelta(days=RETENTION_DAYS)
    cleaned: dict[str, str] = {}
    for k, ts_str in entries.items():
        if not isinstance(ts_str, str):
            continue
        try:
            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt >= cutoff:
                cleaned[str(k)] = dt.isoformat()
        except ValueError:
            continue
    return cleaned


def save_sent_state(state_path: Path, sent_map: dict[str, str], now: datetime | None = None) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    ref = now or datetime.now(timezone.utc)
    payload = {
        "updated_at": ref.isoformat(),
        "retention_days": RETENTION_DAYS,
        "sent": sent_map,
    }
    state_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def filter_unsent_alerts(items: list[dict], sent_map: dict[str, str]) -> list[dict]:
    """지원 유형 중 미발송 항목만 반환 (같은 실행 내 중복 키도 1회만 포함)."""
    out: list[dict] = []
    seen_now: set[str] = set()
    for it in items:
        if it.get("alert_type") not in SUPPORTED_TYPES:
            continue
        key = make_dedup_key(it)
        if key in sent_map or key in seen_now:
            continue
        seen_now.add(key)
        out.append(it)
    return out


def format_alert_line(item: dict, live_url: str = DEFAULT_LIVE_URL) -> str:
    """단일 알림 항목 포맷팅.

    예:
      🎯 기흥역더퍼스트푸르지오 84㎡ <b>9.50억</b>(11-20, 23층) — 목표 9.5억 도달 · 직전 3개월 중위 대비 -4.2%
      🔗 상세 보기
    """
    name = html.escape(str(item.get("complex_name") or "단지"))
    unit_raw = str(item.get("unit_type_label") or "").strip()
    unit_str = f" {html.escape(unit_raw)}㎡" if unit_raw and not unit_raw.endswith("㎡") else (f" {html.escape(unit_raw)}" if unit_raw else "")
    price_str = format_eok(item.get("price"))

    deal_date = str(item.get("deal_date") or "")
    mmdd = deal_date[5:10] if len(deal_date) >= 10 else deal_date
    floor = item.get("floor")
    meta_parts = [p for p in (mmdd, f"{floor}층" if floor is not None else None) if p]
    meta_str = f"({', '.join(meta_parts)})" if meta_parts else ""

    reasons: list[str] = []
    atype = item.get("alert_type")
    if atype == "BELOW_TARGET" and item.get("target_price"):
        reasons.append(f"목표 {format_target_eok(item['target_price'])} 도달")
    elif atype == "NEW_LOW_52W":
        reasons.append("52주 신저가")
    elif atype == "DISCOUNT_5":
        reasons.append("급매 조건 충족")

    disc = item.get("discount_pct")
    if disc is not None and disc > 0:
        reasons.append(f"직전 3개월 중위 대비 -{disc:.1f}%")
    elif not reasons and item.get("message"):
        reasons.append(html.escape(str(item["message"])))

    reason_str = " · ".join(reasons)
    badge = TYPE_LABEL.get(atype or "", "📌")
    cid = item.get("complex_id")
    link = f"{live_url.rstrip('/')}/#/complex/{cid}" if cid else f"{live_url.rstrip('/')}/#/alerts"

    return (
        f"• {badge}\n"
        f"  <b>{name}{unit_str} {price_str}</b>{meta_str}\n"
        f"  {reason_str} · <a href=\"{link}\">상세 보기</a>"
    )


def build_consolidated_message(
    items: list[dict],
    generated_at: str | None = None,
    live_url: str = DEFAULT_LIVE_URL,
) -> str:
    """신규 알림 항목을 1통의 텔레그램 HTML 요약 메시지로 통합한다."""
    # 동일 단지·거래에 BELOW_TARGET + DISCOUNT_5 등이 동시에 걸리면 깔끔하게 거래별로 묶어 가독성 향상
    grouped: dict[tuple, dict] = {}
    for it in items:
        gkey = (it.get("complex_id"), it.get("tx_id") or f"{it.get('deal_date')}:{it.get('price')}")
        if gkey not in grouped:
            grouped[gkey] = {**it, "_types": [it.get("alert_type")]}
        else:
            grouped[gkey]["_types"].append(it.get("alert_type"))
            if it.get("target_price") and not grouped[gkey].get("target_price"):
                grouped[gkey]["target_price"] = it["target_price"]
            if it.get("discount_pct") is not None and grouped[gkey].get("discount_pct") is None:
                grouped[gkey]["discount_pct"] = it["discount_pct"]

    header_time = f" ({generated_at})" if generated_at else ""
    lines = [
        f"🏠 <b>SweetHome 실거래 알림{html.escape(header_time)}</b>",
        f"신규 포착 <b>{len(grouped)}건</b> (조건 {len(items)}개 충족)",
        "",
    ]
    for g in grouped.values():
        types = g["_types"]
        # 여러 조건 동시 충족 시 대표 포맷 + 모든 조건 표기
        if len(types) == 1:
            lines.append(format_alert_line(g, live_url=live_url))
        else:
            name = html.escape(str(g.get("complex_name") or "단지"))
            unit_raw = str(g.get("unit_type_label") or "").strip()
            unit_str = f" {html.escape(unit_raw)}㎡" if unit_raw and not unit_raw.endswith("㎡") else (f" {html.escape(unit_raw)}" if unit_raw else "")
            price_str = format_eok(g.get("price"))
            deal_date = str(g.get("deal_date") or "")
            mmdd = deal_date[5:10] if len(deal_date) >= 10 else deal_date
            floor = g.get("floor")
            meta_parts = [p for p in (mmdd, f"{floor}층" if floor is not None else None) if p]
            meta_str = f"({', '.join(meta_parts)})" if meta_parts else ""

            reasons = []
            if "BELOW_TARGET" in types and g.get("target_price"):
                reasons.append(f"목표 {format_target_eok(g['target_price'])} 도달")
            if "NEW_LOW_52W" in types:
                reasons.append("52주 신저가")
            if g.get("discount_pct") is not None and g["discount_pct"] > 0:
                reasons.append(f"직전 3개월 중위 대비 -{g['discount_pct']:.1f}%")
            elif "DISCOUNT_5" in types:
                reasons.append("급매 포착")

            badges = " + ".join(TYPE_LABEL.get(t, t) for t in types)
            cid = g.get("complex_id")
            link = f"{live_url.rstrip('/')}/#/complex/{cid}" if cid else f"{live_url.rstrip('/')}/#/alerts"
            lines.append(
                f"• {badges}\n"
                f"  <b>{name}{unit_str} {price_str}</b>{meta_str}\n"
                f"  {' · '.join(reasons)} · <a href=\"{link}\">상세 보기</a>"
            )

    alerts_url = f"{live_url.rstrip('/')}/#/alerts"
    lines.append("")
    lines.append(f"📋 <a href=\"{alerts_url}\">전체 알림 이력 확인</a>")
    return "\n".join(lines)


def send_telegram_sync(message: str, token: str, chat_id: str, timeout: float = 10.0) -> tuple[bool, str]:
    """텔레그램 Bot API sendMessage 동기 호출 (최대 2회 시도)."""
    url = f"{TELEGRAM_API}/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    last_err = ""
    for attempt in range(2):
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, json=payload)
            if resp.status_code == 200:
                body = resp.json()
                if body.get("ok"):
                    return True, "ok"
                last_err = str(body.get("description") or "unknown error")
            else:
                try:
                    last_err = str(resp.json().get("description") or f"HTTP {resp.status_code}")
                except Exception:
                    last_err = f"HTTP {resp.status_code}"
        except Exception as e:
            last_err = str(e)
        if attempt == 0:
            continue
    return False, last_err


def run_notify(
    alerts_path: Path = DEFAULT_ALERTS_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
    live_url: str = DEFAULT_LIVE_URL,
    dry_run: bool = False,
    test_mode: bool = False,
    sender=send_telegram_sync,
    now: datetime | None = None,
) -> dict:
    """알림 평가 → 중복 제거 → 텔레그램 발송 → 상태 저장."""
    ref_now = now or datetime.now(timezone.utc)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if test_mode:
        msg = (
            "🔔 <b>SweetHome 텔레그램 알림 연동 테스트</b>\n"
            f"시각: {ref_now.astimezone(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M KST')}\n"
            "매일 07:00 KST 스냅샷 갱신 후 목표가 도달·급매·신저가 발생 시 이 채팅방으로 요약 알림이 발송됩니다.\n"
            f"🔗 <a href=\"{live_url.rstrip('/')}/#/alerts\">SweetHome 라이브 열기</a>"
        )
        if dry_run:
            print("[Notify][DRY-RUN][TEST]\n" + msg)
            return {"status": "dry_run", "sent": 0, "message": msg}
        if not token or not chat_id:
            print("[Notify] TELEGRAM_BOT_TOKEN 또는 TELEGRAM_CHAT_ID 미설정 — 테스트 발송 건너뜀")
            return {"status": "skipped_no_creds", "sent": 0}
        ok, err = sender(msg, token, chat_id)
        if ok:
            print("[Notify] 텔레그램 테스트 발송 성공")
            return {"status": "test_sent", "sent": 1}
        print(f"[Notify] 텔레그램 테스트 발송 실패 (워크플로 유지): {err}")
        return {"status": "error", "sent": 0, "error": err}

    if not alerts_path.exists():
        print(f"[Notify] alerts.json 없음({alerts_path}) — 건너뜀")
        return {"status": "no_file", "sent": 0}

    data = json.loads(alerts_path.read_text(encoding="utf-8"))
    items = data.get("items") or []
    generated_at = data.get("generated_at")

    sent_map = load_sent_state(state_path, now=ref_now)
    unsent = filter_unsent_alerts(items, sent_map)

    if not unsent:
        # 7일 초과 만료 항목만 정리해 저장
        if state_path.exists():
            save_sent_state(state_path, sent_map, now=ref_now)
        print(f"[Notify] 신규 미발송 알림 0건 (전체 {len(items)}건 중 기존 발송 완료 또는 대상 외)")
        return {"status": "no_new_alerts", "sent": 0, "total": len(items)}

    msg = build_consolidated_message(unsent, generated_at=generated_at, live_url=live_url)

    if dry_run:
        print(f"[Notify][DRY-RUN] 신규 {len(unsent)}건:\n{msg}")
        return {"status": "dry_run", "sent": len(unsent), "message": msg}

    if not token or not chat_id:
        print(f"[Notify] 신규 알림 {len(unsent)}건 있으나 TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID 미설정 — 발송 건너뜀")
        return {"status": "skipped_no_creds", "sent": 0, "pending": len(unsent)}

    ok, err = sender(msg, token, chat_id)
    if not ok:
        print(f"[Notify] 텔레그램 발송 실패 (워크플로 성공 유지): {err}")
        return {"status": "error", "sent": 0, "error": err}

    ts_iso = ref_now.isoformat()
    for it in unsent:
        sent_map[make_dedup_key(it)] = ts_iso
    save_sent_state(state_path, sent_map, now=ref_now)
    print(f"[Notify] 텔레그램 알림 1통 발송 완료 (신규 조건 {len(unsent)}건 기록)")
    return {"status": "sent", "sent": len(unsent), "message": msg}


def main() -> int:
    parser = argparse.ArgumentParser(description="SweetHome 텔레그램 알림 발송기 (Phase 13-4 / B-3)")
    parser.add_argument("--alerts", type=Path, default=DEFAULT_ALERTS_PATH, help="alerts.json 경로")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE_PATH, help="발송 이력 상태 JSON 경로")
    parser.add_argument("--live-url", type=str, default=DEFAULT_LIVE_URL, help="GitHub Pages 라이브 URL")
    parser.add_argument("--dry-run", action="store_true", help="실제 발송·상태 저장 없이 메시지 미리보기만 출력")
    parser.add_argument("--test", action="store_true", help="텔레그램 테스트 메시지 1회 발송")
    parser.add_argument("--strict", action="store_true", help="발송 오류 시 종료 코드 1 반환 (기본은 0 유지)")
    args = parser.parse_args()

    res = run_notify(
        alerts_path=args.alerts,
        state_path=args.state,
        live_url=args.live_url,
        dry_run=args.dry_run,
        test_mode=args.test,
    )
    if args.strict and res.get("status") == "error":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
