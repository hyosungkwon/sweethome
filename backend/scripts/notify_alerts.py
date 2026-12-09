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
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
try:
    from dotenv import load_dotenv
    # 로컬 PC(선택지 ①)에서 backend/.env 의 TELEGRAM_* 를 읽되, 이미 설정된 환경변수/CI 시크릿은 덮어쓰지 않는다.
    load_dotenv(REPO_ROOT / "backend" / ".env", override=False)
except Exception:
    pass
DEFAULT_ALERTS_PATH = REPO_ROOT / "frontend" / "public" / "data" / "alerts.json"
DEFAULT_STATE_PATH = REPO_ROOT / "state" / "alert_sent.json"
DEFAULT_LIVE_URL = "https://hyosungkwon.github.io/sweethome"

SUPPORTED_TYPES = {
    "BELOW_TARGET", "DISCOUNT_5", "NEW_LOW_52W",
    "LISTING_BARGAIN", "LISTING_PRICE_CUT",  # 작업 5: 등록 매물(호가)
}
LISTING_TYPES = {"LISTING_BARGAIN", "LISTING_PRICE_CUT"}
MAX_LISTING_ITEMS = 5  # 매물 알림은 한 통에 최대 5건, 나머지는 요약 1줄 + 라이브 링크
MAX_JEONSE_SUMMARY_COMPLEXES = 3  # 전세 요약은 최대 3단지, 나머지는 '외 N단지'
RENT_MIN_SAMPLES = 3
RETENTION_DAYS = 7
SEED_WINDOW_HOURS = 24  # 상태 파일이 없을 때 alerts.json sent_at 기준 재발송 차단 창
SEED_MIN_AGE_MINUTES = 30  # 이보다 최근에 만들어진 항목은 시드하지 않는다(방금 생성된 미발송 알림 보호)
TELEGRAM_API = "https://api.telegram.org"

TYPE_LABEL = {
    "BELOW_TARGET": "🎯 목표가 도달",
    "DISCOUNT_5": "🔥 급매(3M 대비 -5%+)",
    "NEW_LOW_52W": "📉 52주 신저가",
    "LISTING_BARGAIN": "🏠 매물 급매",
    "LISTING_PRICE_CUT": "✂️ 호가 인하",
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
    """알림 유형별 고유 중복 방지 키.

    - 실거래 알림: 기존처럼 (alert_type, tx_id)
    - **매물 알림(작업 5)**: listing_id 기준. 실거래 tx_id 기준으로 쓰면 매물 알림이 전부
      같은 키로 뭉개지므로 반드시 분기한다. listing_id가 없으면
      (단지·동·층·호가) 조합을 쓴다 — 가격이 바뀌면 새 알림(의도된 동작).
    """
    alert_type = str(item.get("alert_type") or "")
    if alert_type in LISTING_TYPES or item.get("listing_id"):
        listing_id = item.get("listing_id")
        if listing_id:
            if alert_type == "LISTING_PRICE_CUT" and item.get("price") is not None:
                return f"{alert_type}:listing:{listing_id}:{item['price']}"
            return f"{alert_type}:listing:{listing_id}"
        cid = item.get("complex_id") or 0
        dong = item.get("dong") or ""
        floor = item.get("floor") if item.get("floor") is not None else (item.get("floor_label") or "")
        price = item.get("price") or 0
        return f"{alert_type}:listing:{cid}:{dong}:{floor}:{price}"
    tx_id = item.get("tx_id")
    if tx_id is not None:
        return f"{alert_type}:tx:{tx_id}"
    cid = item.get("complex_id") or 0
    deal_date = item.get("deal_date") or ""
    price = item.get("price") or 0
    return f"{alert_type}:fallback:{cid}:{deal_date}:{price}"


def _parse_ts(raw) -> datetime | None:
    """'2026-12-04 07:05' / ISO 문자열 → aware datetime(오프셋 없으면 UTC로 간주)."""
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def seed_sent_from_alerts(items: list[dict], now: datetime | None = None,
                          hours: int = SEED_WINDOW_HOURS) -> dict[str, str]:
    """상태 파일(캐시)이 사라졌을 때 재발송을 막는 시드 (작업 1-5 / 4-2).

    alerts.json 항목의 ``sent_at`` 이 최근 ``hours`` 시간 이내면 이미 발송된 것으로 본다.
    한 번도 보내지 않은 상태에서 파일을 지우고 다시 돌리는 경우에도 중복 발송이 없도록 한다.
    다만 ``sent_at`` 은 ``export_static`` 이 알림을 만들 때 찍는 값이라, **방금 만든 알림**(예: 07:00
    익스포트 직후 첫 발송)까지 시드하면 그날 알림이 영영 나가지 않는다. 그래서 ``SEED_MIN_AGE_MINUTES``
    보다 최근 항목은 시드하지 않고 정상 발송한다.
    (시각 문자열에 오프셋이 없으면 UTC로 해석 — 최대 9시간 오차는 24시간 창에서 허용)
    """
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    cutoff = ref - timedelta(hours=hours)
    fresh_cutoff = ref - timedelta(minutes=SEED_MIN_AGE_MINUTES)
    seeds: dict[str, str] = {}
    for it in items:
        if it.get("alert_type") not in SUPPORTED_TYPES:
            continue
        dt = _parse_ts(it.get("sent_at"))
        if dt is None or dt < cutoff or dt > fresh_cutoff:
            continue
        seeds[make_dedup_key(it)] = dt.isoformat()
    return seeds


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


def format_listing_change_fragments(item: dict) -> list[str]:
    """호가 인하·재등장·등록일 문구 조각 생성 — 값이 없는 조각은 생략한다('—' 금지)."""
    parts: list[str] = []
    ca = item.get("change_amount")
    if isinstance(ca, (int, float)) and not isinstance(ca, bool) and ca < 0:
        cut_str = f"▼{abs(int(round(ca))):,}만"
        pct = item.get("change_pct")
        if isinstance(pct, (int, float)) and not isinstance(pct, bool):
            cut_str += f" ({pct:+.1f}%)"
        parts.append(cut_str)
    if item.get("relisting") is True:
        parts.append("재등장")
    dom = item.get("days_on_market")
    if isinstance(dom, (int, float)) and not isinstance(dom, bool) and int(dom) > 0:
        parts.append(f"등록 {int(dom)}일")
    return parts


def format_listing_line(item: dict, live_url: str = DEFAULT_LIVE_URL) -> str:
    """매물(호가) 알림 1건 포맷팅 (작업 5 · 작업 10-B).

    예:
      • 🔥급매 하락 기흥역더퍼스트푸르지오 84㎡ 102동 8층
        10.85억 (전일 11.00억) · ▼1,500만 (-1.4%) · 재등장 · 등록 12일
        실거래 3개월 중위 대비 +4.3% · <a>상세 보기</a>
    """
    name = html.escape(str(item.get("complex_name") or "단지"))
    unit_raw = str(item.get("unit_type_label") or "").strip()
    unit_str = f" {html.escape(unit_raw)}㎡" if unit_raw else ""
    where = []
    if item.get("dong"):
        where.append(f"{html.escape(str(item['dong']))}동")
    if item.get("floor_label"):
        where.append(html.escape(str(item["floor_label"])))
    elif item.get("floor") is not None:
        where.append(f"{item['floor']}층")
    where_str = f" {' '.join(where)}" if where else ""

    badges = []
    if item.get("is_bargain"):
        badges.append("🔥급매")
    if item.get("status") == "삭제":
        badges.append("제외")
    elif item.get("status"):
        badges.append(str(item["status"]))
    badge_str = f"{' '.join(badges)} " if badges else ""

    types_set = set(item.get("_types") or [])
    if item.get("alert_type"):
        types_set.add(item.get("alert_type"))
    is_price_cut = "LISTING_PRICE_CUT" in types_set

    detail = ""
    prev = item.get("prev_price")
    if is_price_cut:
        fragments = format_listing_change_fragments(item)
        prev_tag = f" (전일 {format_eok(prev)})" if prev else ""
        frag_tag = f" · {' · '.join(fragments)}" if fragments else ""
        detail = f"{prev_tag}{frag_tag}"
    else:
        if prev:
            pct = item.get("change_pct")
            pct_str = f" · {pct:+.1f}%" if isinstance(pct, (int, float)) else ""
            detail = f" (전일 {format_eok(prev)}, {format_signed_manwon(item.get('change_amount'))}{pct_str})"
        extra_bits: list[str] = []
        if item.get("relisting") is True:
            extra_bits.append("재등장")
        dom = item.get("days_on_market")
        if isinstance(dom, (int, float)) and not isinstance(dom, bool) and int(dom) > 0:
            extra_bits.append(f"등록 {int(dom)}일")
        if extra_bits:
            detail += f" · {' · '.join(extra_bits)}"

    reasons = []
    opinion = item.get("opinion")
    gap = item.get("gap_pct")
    if opinion:
        reasons.append(html.escape(str(opinion)))
    elif isinstance(gap, (int, float)):
        reasons.append(f"실거래 3개월 중위 대비 {gap:+.1f}%")
    eta = item.get("target_price")
    if eta and item.get("price") and item["price"] <= int(eta):
        reasons.append(f"목표 {format_target_eok(eta)} 이하")

    cid = item.get("complex_id")
    link = f"{live_url.rstrip('/')}/#/complex/{cid}" if cid else f"{live_url.rstrip('/')}/#/alerts"
    tail = " · ".join(r for r in reasons if r)
    third = f"  {tail} · <a href=\"{link}\">상세 보기</a>" if tail else f"  <a href=\"{link}\">상세 보기</a>"
    return (
        f"• {badge_str}{name}{unit_str}{where_str}\n"
        f"  <b>{format_eok(item.get('price'))}</b>{detail}\n"
        f"{third}"
    )


def format_signed_manwon(diff) -> str:
    """변동액 → '+1,000만' / '-5,000만'."""
    if not isinstance(diff, (int, float)):
        return "-"
    return f"{int(round(diff)):+,}만"


def _split_generated_at(generated_at: str | None) -> tuple[str, str]:
    """'2026-12-08 16:24' 또는 ISO 문자열에서 (YYYY-MM-DD, HH:MM)을 분리한다."""
    if not generated_at:
        return "", ""
    s = str(generated_at).strip()
    date_m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
    time_m = re.search(r"(?:^|\s|T)(\d{2}:\d{2})", s)
    return (date_m.group(1) if date_m else ""), (time_m.group(1) if time_m else "")


def _compute_ratio_prev_delta(
    listings_history: dict | None,
    cid: str,
    current_ratio: float | None,
    current_as_of: str | None = None,
) -> tuple[float | None, float | None]:
    """listings_history.json에서 해당 단지의 직전(가능하면 7일 전 전주) 전세가율과 변화량(%p) 계산."""
    if current_ratio is None or isinstance(current_ratio, bool) or not isinstance(listings_history, dict):
        return None, None
    days = listings_history.get("days") or []
    cur_ymd = str(current_as_of)[:10] if current_as_of else None
    cur_val = round(float(current_ratio), 1)

    earlier: list[tuple[str, float]] = []
    for d in sorted(days, key=lambda x: str((x or {}).get("as_of") or ""), reverse=True):
        if not isinstance(d, dict) or not d.get("as_of"):
            continue
        d_ymd = str(d["as_of"])[:10]
        if cur_ymd and d_ymd >= cur_ymd:
            continue
        c_entry = (d.get("complexes") or {}).get(str(cid))
        if not isinstance(c_entry, dict):
            continue
        r = c_entry.get("jeonse_ratio_asking_pct")
        if isinstance(r, (int, float)) and not isinstance(r, bool):
            earlier.append((d_ymd, round(float(r), 1)))

    if not earlier:
        return None, None

    prev_val = earlier[0][1]
    if cur_ymd:
        try:
            cur_d = datetime.strptime(cur_ymd, "%Y-%m-%d").date()
            for d_ymd, r_val in earlier:
                d_d = datetime.strptime(d_ymd, "%Y-%m-%d").date()
                if (cur_d - d_d).days >= 7:
                    prev_val = r_val
                    break
        except ValueError:
            pass
    return prev_val, round(cur_val - prev_val, 1)


def format_jeonse_summary_lines(
    complex_ids: list[int | str],
    listings_index: dict | None,
    meta: dict | None = None,
    max_complexes: int = MAX_JEONSE_SUMMARY_COMPLEXES,
    listings_history: dict | None = None,
    ratio_changes_by_cid: dict[str, dict] | None = None,
) -> list[str]:
    """매물 알림 첫 줄 아래에 붙이는 단지별 전세 호가 요약(작업 9-3 · 10-B).

    - 최대 3단지, 나머지는 '· 외 N단지'.
    - 전세 표본 3건 미만이면 '전세 호가 표본 부족(N건)'으로만 쓰고 0%·0원으로 채우지 않는다.
    - 직전 이력 점이 있으면 '(전주 58.2%, +2.7%p)'를 붙이고, 직전 점이 없으면 괄호를 생략한다.
    - 실거래 전세(meta.total_rents)가 0인 동안 '(호가 기준)' 표기를 유지한다.
    """
    if not isinstance(listings_index, dict) or not listings_index.get("available"):
        return []
    c_map = listings_index.get("complexes") or {}
    total_rents = int((meta or {}).get("total_rents") or 0)
    basis_tag = " (호가 기준)" if total_rents == 0 else ""

    seen: set[str] = set()
    entries: list[str] = []
    for raw_cid in complex_ids:
        cid = str(raw_cid)
        if not cid or cid in seen:
            continue
        seen.add(cid)
        idx = c_map.get(cid)
        if not isinstance(idx, dict):
            continue
        rent = idx.get("rent")
        if not isinstance(rent, dict):
            continue
        jeonse = rent.get("jeonse")
        if not isinstance(jeonse, dict):
            continue
        cname = html.escape(str(idx.get("complex_name") or f"단지 {cid}"))
        j_cnt = int(jeonse.get("count") or 0)
        if j_cnt < RENT_MIN_SAMPLES:
            entries.append(f"· {cname} 전세 호가 표본 부족({j_cnt}건){basis_tag}")
            continue
        dep = jeonse.get("min_deposit") or jeonse.get("median_deposit")
        ratio = idx.get("jeonse_ratio_asking_pct")
        gap = idx.get("gap_asking_manwon")
        if ratio is not None and gap is not None:
            ratio_f = float(ratio)
            prev_ratio = None
            delta_ratio = None
            item_rc = (ratio_changes_by_cid or {}).get(cid)
            if isinstance(item_rc, dict) and item_rc.get("jeonse_ratio_prev_pct") is not None and item_rc.get("jeonse_ratio_delta_pct") is not None:
                prev_ratio = float(item_rc["jeonse_ratio_prev_pct"])
                delta_ratio = float(item_rc["jeonse_ratio_delta_pct"])
            elif listings_history:
                prev_ratio, delta_ratio = _compute_ratio_prev_delta(
                    listings_history, cid, ratio_f, current_as_of=idx.get("as_of")
                )

            if prev_ratio is not None and delta_ratio is not None:
                ratio_part = f"전세가율(호가) {ratio_f:.1f}% (전주 {prev_ratio:.1f}%, {delta_ratio:+.1f}%p)"
            else:
                r_str = f"{round(ratio_f)}%" if abs(ratio_f - round(ratio_f)) < 1e-6 else f"{ratio_f:.1f}%"
                ratio_part = f"전세가율(호가) {r_str}"
            entries.append(
                f"· {cname} 전세 {format_target_eok(dep)} · {ratio_part} · "
                f"갭(호가) {format_target_eok(gap)}{basis_tag}"
            )
        else:
            entries.append(f"· {cname} 전세 {format_target_eok(dep)} · 매매 호가 표본 부족{basis_tag}")

    if not entries:
        return []
    out = entries[:max_complexes]
    if len(entries) > max_complexes:
        out.append(f"· 외 {len(entries) - max_complexes}단지")
    return out


def build_consolidated_message(
    items: list[dict],
    generated_at: str | None = None,
    live_url: str = DEFAULT_LIVE_URL,
    listings_index: dict | None = None,
    meta: dict | None = None,
    listings_history: dict | None = None,
) -> str:
    """신규 알림 항목을 1통의 텔레그램 HTML 요약 메시지로 통합한다.

    실거래 알림과 매물(호가) 알림을 나누고, 매물은 한 통에 최대 MAX_LISTING_ITEMS건까지만
    본문에 넣는다(나머지는 요약 1줄 + 라이브 링크 — 노이즈 상한).
    첫 줄에는 `[웹·07:00]` 태그 뒤에 실제 생성 시각(`생성 HH:MM`)을 1회만 표기한다(작업 7-2).
    """
    tx_items = [it for it in items if (it.get("alert_type") or "") not in LISTING_TYPES]
    listing_items = [it for it in items if (it.get("alert_type") or "") in LISTING_TYPES]

    # 동일 단지·거래에 BELOW_TARGET + DISCOUNT_5 등이 동시에 걸리면 거래별로 묶어 가독성 향상
    grouped: dict[tuple, dict] = {}
    for it in tx_items:
        gkey = (it.get("complex_id"), it.get("tx_id") or f"{it.get('deal_date')}:{it.get('price')}")
        if gkey not in grouped:
            grouped[gkey] = {**it, "_types": [it.get("alert_type")]}
        else:
            grouped[gkey]["_types"].append(it.get("alert_type"))
            if it.get("target_price") and not grouped[gkey].get("target_price"):
                grouped[gkey]["target_price"] = it["target_price"]
            if it.get("discount_pct") is not None and grouped[gkey].get("discount_pct") is None:
                grouped[gkey]["discount_pct"] = it["discount_pct"]

    day, gen_hhmm = _split_generated_at(generated_at)
    gen_tag = f" 생성 {gen_hhmm}" if gen_hhmm else ""
    day_suffix = f" ({day})" if day else (f" ({generated_at})" if generated_at and not gen_hhmm else "")
    lines = [f"🏠 <b>[웹·07:00]{html.escape(gen_tag)} SweetHome 실거래 알림{html.escape(day_suffix)}</b>"]
    if tx_items:
        lines.append(f"신규 포착 <b>{len(grouped)}건</b> (조건 {len(tx_items)}개 충족)")
        lines.append("")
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

    if listing_items:
        # 같은 매물(동일 listing_id 또는 여러 중개사가 중복 등록한 동일 단지·동·층·호가)은 1줄로 묶어
        # 5건 상한 슬롯이 같은 호실 중복으로 채워지지 않도록 한다.
        by_listing: dict[str, dict] = {}
        for it in listing_items:
            if it.get("dong") or it.get("floor") is not None or it.get("floor_label"):
                floor_key = it.get("floor") if it.get("floor") is not None else (it.get("floor_label") or "")
                key = f"{it.get('complex_id')}:{it.get('dong') or ''}:{floor_key}:{it.get('price')}"
            else:
                key = str(it.get("listing_id") or f"{it.get('complex_id')}:{it.get('price')}")
            cur = by_listing.get(key)
            if cur is None:
                by_listing[key] = {**it, "_types": [it.get("alert_type")], "_dup_count": 1}
            else:
                cur["_types"].append(it.get("alert_type"))
                cur["_dup_count"] = cur.get("_dup_count", 1) + 1
                if it.get("change_amount") is not None and cur.get("change_amount") is None:
                    cur["change_amount"] = it["change_amount"]
                if it.get("change_pct") is not None and cur.get("change_pct") is None:
                    cur["change_pct"] = it["change_pct"]
                if it.get("days_on_market") is not None and cur.get("days_on_market") is None:
                    cur["days_on_market"] = it["days_on_market"]
                cur["relisting"] = bool(cur.get("relisting") or it.get("relisting"))
                cur["is_bargain"] = bool(cur.get("is_bargain") or it.get("is_bargain"))
        ordered = sorted(
            by_listing.values(),
            key=lambda x: (0 if x.get("is_bargain") else 1, x.get("change_amount") or 0, x.get("gap_pct") if x.get("gap_pct") is not None else 999),
        )
        shown = ordered[:MAX_LISTING_ITEMS]
        day = (generated_at or "")[:10]
        lines.append("")
        lines.append(f"🏠 <b>[웹·07:00] 매물 신규·호가 변동{f' ({day})' if day else ''}</b>")
        ordered_cids = [g.get("complex_id") for g in ordered if g.get("complex_id") is not None]
        ratio_changes_by_cid: dict[str, dict] = {}
        for g in ordered:
            cid_k = str(g.get("complex_id")) if g.get("complex_id") is not None else ""
            if cid_k and cid_k not in ratio_changes_by_cid and g.get("jeonse_ratio_prev_pct") is not None:
                ratio_changes_by_cid[cid_k] = {
                    "jeonse_ratio_pct": g.get("jeonse_ratio_pct"),
                    "jeonse_ratio_prev_pct": g.get("jeonse_ratio_prev_pct"),
                    "jeonse_ratio_delta_pct": g.get("jeonse_ratio_delta_pct"),
                }
        jeonse_lines = format_jeonse_summary_lines(
            ordered_cids,
            listings_index,
            meta=meta,
            listings_history=listings_history,
            ratio_changes_by_cid=ratio_changes_by_cid,
        )
        if jeonse_lines:
            lines.extend(jeonse_lines)
        for g in shown:
            lines.append(format_listing_line(g, live_url=live_url))
        if len(ordered) > len(shown):
            lines.append(
                f"· 외 <b>{len(ordered) - len(shown)}건</b> — "
                f"<a href=\"{live_url.rstrip('/')}/#/complex/{shown[0].get('complex_id') if shown else ''}\">라이브에서 보기</a>"
            )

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


def _write_step_summary(line: str) -> None:
    """GitHub Actions 실행 요약($GITHUB_STEP_SUMMARY)에 알림 발송/생략 사유를 기록한다(작업 4-3)."""
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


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
            "🔔 <b>[웹·07:00] SweetHome 텔레그램 알림 연동 테스트</b>\n"
            f"시각: {ref_now.astimezone(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M KST')}\n"
            "매일 07:00 KST 스냅샷 갱신 후 목표가 도달·급매·신저가 발생 시 이 채팅방으로 요약 알림이 발송됩니다.\n"
            f"🔗 <a href=\"{live_url.rstrip('/')}/#/alerts\">SweetHome 라이브 열기</a>"
        )
        if dry_run:
            print("[Notify][DRY-RUN][TEST]\n" + msg)
            return {"status": "dry_run", "sent": 0, "message": msg}
        if not token or not chat_id:
            reason = "TELEGRAM_BOT_TOKEN 또는 TELEGRAM_CHAT_ID 미설정 — 테스트 발송 생략"
            print(f"[Notify] {reason}")
            _write_step_summary(f"- 텔레그램 알림 테스트: **{reason}**")
            return {"status": "skipped_no_creds", "sent": 0, "reason": reason}
        ok, err = sender(msg, token, chat_id)
        if ok:
            print("[Notify] 텔레그램 테스트 발송 성공")
            _write_step_summary("- 텔레그램 알림 테스트: 발송 성공")
            return {"status": "test_sent", "sent": 1}
        print(f"[Notify] 텔레그램 테스트 발송 실패 (워크플로 유지): {err}")
        _write_step_summary(f"- 텔레그램 알림 테스트: **발송 실패(워크플로 유지)** — `{err}`")
        return {"status": "error", "sent": 0, "error": err}

    if not alerts_path.exists():
        print(f"[Notify] alerts.json 없음({alerts_path}) — 건너뜀")
        _write_step_summary("- 텔레그램 알림: `alerts.json` 없음 — 발송 생략")
        return {"status": "no_file", "sent": 0}

    data = json.loads(alerts_path.read_text(encoding="utf-8"))
    items = data.get("items") or []
    generated_at = data.get("generated_at")

    sent_map = load_sent_state(state_path, now=ref_now)
    seeded = 0
    if not sent_map:
        # 상태 파일(캐시)이 없거나 만료 → 24시간 내 발송 표시된 항목은 발송 완료로 시드(작업 4-2)
        seeds = seed_sent_from_alerts(items, now=ref_now)
        if seeds:
            sent_map.update(seeds)
            seeded = len(seeds)
            print(f"[Notify] 상태 파일 없음 — alerts.json sent_at 최근 {SEED_WINDOW_HOURS}시간 {seeded}건을 발송 완료로 시드(재발송 차단)")
    unsent = filter_unsent_alerts(items, sent_map)

    if not unsent:
        # 7일 초과 만료 항목만 정리해 저장 (dry-run에서는 상태 파일을 건드리지 않는다)
        if not dry_run and (state_path.exists() or sent_map):
            save_sent_state(state_path, sent_map, now=ref_now)
        print(f"[Notify] 신규 미발송 알림 0건 (전체 {len(items)}건 중 기존 발송 완료 또는 대상 외)")
        if not dry_run:
            _write_step_summary(f"- 텔레그램 알림: 신규 미발송 0건 (전체 {len(items)}건 중 기발송/시드 {seeded}건)")
        return {"status": "no_new_alerts", "sent": 0, "total": len(items), "seeded": seeded}

    data_dir = alerts_path.parent
    listings_index = None
    listings_history = None
    meta_data = None
    try:
        li_path = data_dir / "listings_index.json"
        if li_path.exists():
            listings_index = json.loads(li_path.read_text(encoding="utf-8"))
    except Exception:
        listings_index = None
    try:
        lh_path = data_dir / "listings_history.json"
        if lh_path.exists():
            listings_history = json.loads(lh_path.read_text(encoding="utf-8"))
    except Exception:
        listings_history = None
    try:
        meta_path = data_dir / "meta.json"
        if meta_path.exists():
            meta_data = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        meta_data = None

    msg = build_consolidated_message(
        unsent,
        generated_at=generated_at,
        live_url=live_url,
        listings_index=listings_index,
        meta=meta_data,
        listings_history=listings_history,
    )

    if dry_run:
        print(f"[Notify][DRY-RUN] 신규 {len(unsent)}건:\n{msg}")
        return {"status": "dry_run", "sent": len(unsent), "message": msg, "seeded": seeded}

    if not token or not chat_id:
        reason = "TELEGRAM_BOT_TOKEN 미설정 — 발송 생략" if not token else "TELEGRAM_CHAT_ID 미설정 — 발송 생략"
        print(f"[Notify] 신규 알림 {len(unsent)}건 있으나 {reason}(워크플로 성공 유지)")
        _write_step_summary(f"- 텔레그램 알림: **{reason}** (대기 알림 {len(unsent)}건)")
        return {"status": "skipped_no_creds", "sent": 0, "pending": len(unsent), "reason": reason}

    ok, err = sender(msg, token, chat_id)
    if not ok:
        print(f"[Notify] 텔레그램 발송 실패 (워크플로 성공 유지): {err}")
        _write_step_summary(f"- 텔레그램 알림: **발송 실패(워크플로 유지)** — `{err}`")
        return {"status": "error", "sent": 0, "error": err}

    ts_iso = ref_now.isoformat()
    for it in unsent:
        sent_map[make_dedup_key(it)] = ts_iso
    save_sent_state(state_path, sent_map, now=ref_now)
    print(f"[Notify] 텔레그램 알림 1통 발송 완료 (신규 조건 {len(unsent)}건 기록)")
    _write_step_summary(f"- 텔레그램 알림: `[웹·07:00]` 1통 발송 완료 (신규 {len(unsent)}건)")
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
