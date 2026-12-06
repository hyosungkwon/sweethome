"""등록 매물(호가) 분석 정본 — 수집 스크립트·정적 익스포터·테스트가 함께 쓰는 순수 함수 모음 (작업 5).

원칙 (GEMINI_NEXT_TASKS.md 작업 5 / '하지 말 것' 준수)
- 가격은 전부 **만원 정수**로 다룬다. 억/만 표기는 여기서 만든 문장 안에서만 한다.
- 실거래 3개월 중위 표본이 3건 미만이면 중위·갭·급매 판정은 전부 ``None`` (추정 금지).
- 의견 문장은 **결정적 템플릿**만 쓴다(LLM 호출 금지 — 같은 입력이면 같은 문장).
- '매수하세요/관망하세요' 같은 단정형 투자 권유 문구는 넣지 않는다("우위 신호"까지).
"""
from __future__ import annotations

import calendar
from statistics import median

# ── 판정 상수 (문서·UI·알림이 공유) ────────────────────────────────────────────
AREA_MIN_DEFAULT = 82.0          # 전용 84㎡대 하한 (84.92 / 84.12 / 84.98 포함)
AREA_MAX_DEFAULT = 87.0          # 전용 84㎡대 상한 (전용 87㎡ 초과는 제외)
TX_WINDOW_MONTHS = 3             # 실거래 비교 창
MIN_TX_SAMPLES = 3               # 표본 3건 미만 → 갭·급매 판정 보류
BARGAIN_CUT_PCT = -3.0           # 호가 3% 이상 인하 → 급매
CUT_ALERT_MANWON = 1000          # 1,000만 원 이상 인하 → LISTING_PRICE_CUT 알림
REMOVED_RETENTION_DAYS = 7       # status="삭제" 보관 기간

STATUS_NEW = "신규"
STATUS_DOWN = "하락"
STATUS_UP = "상승"
STATUS_FLAT = "유지"
STATUS_REMOVED = "삭제"


# ── 기본 유틸 ────────────────────────────────────────────────────────────────
def area_in_range(area: float | None, lo: float = AREA_MIN_DEFAULT, hi: float = AREA_MAX_DEFAULT) -> bool:
    """전용면적이 84㎡대 범위인지."""
    if area is None:
        return False
    try:
        return lo <= float(area) <= hi
    except (TypeError, ValueError):
        return False


def area_label(area: float | None, lo: float = AREA_MIN_DEFAULT, hi: float = AREA_MAX_DEFAULT) -> str:
    """호가 매물의 평형 라벨(A단계는 84㎡만) — 반올림한 전용면적 정수."""
    if area is None:
        return "84"
    try:
        return str(int(round(float(area))))
    except (TypeError, ValueError):
        return "84"


def median_int(values: list[int | float]) -> int | None:
    """중위값을 만원 정수로 반올림. 빈 입력은 None."""
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return int(round(median(vals)))


def shift_months(ref_ymd: str, months: int) -> str:
    """기준일(YYYY-MM-DD)에서 N개월 전 날짜 (말일 보정) — 프론트 `cutoffDateStr`와 같은 규칙."""
    y, m, d = int(ref_ymd[0:4]), int(ref_ymd[5:7]), int(ref_ymd[8:10])
    total = y * 12 + (m - 1) - months
    ny, nm0 = divmod(total, 12)
    nm = nm0 + 1
    last_day = calendar.monthrange(ny, nm)[1]
    return f"{ny:04d}-{nm:02d}-{min(d, last_day):02d}"


def format_eok(manwon: int | float | None) -> str:
    """만원 → '9.70억' / '8,500만' (앱 표기 톤)."""
    if manwon is None:
        return "-"
    try:
        v = float(manwon)
    except (TypeError, ValueError):
        return "-"
    if v >= 10000:
        return f"{v / 10000:.2f}억"
    return f"{int(round(v)):,}만"


def format_signed_manwon(diff: int | float | None) -> str:
    """변동액 → '+1,000만' / '-5,000만'."""
    if diff is None:
        return "-"
    return f"{int(round(diff)):+,}만"


# ── 실거래 표본 계산 ─────────────────────────────────────────────────────────
def _tx_rows(rows: list) -> list:
    """compact 거래 행 정규화: [id, utid, deal_date, price, floor, area, dt_code, is_canceled]."""
    out = []
    for r in rows or []:
        if not r or len(r) < 6:
            continue
        deal_date = r[2]
        price = r[3]
        if not deal_date or price is None:
            continue
        dt_code = r[6] if len(r) > 6 and r[6] is not None else 0
        is_canceled = bool(r[7]) if len(r) > 7 and r[7] is not None else False
        out.append({
            "id": r[0],
            "deal_date": str(deal_date)[:10],
            "price": int(price),
            "floor": r[4],
            "area": r[5],
            "deal_type_code": int(dt_code),
            "is_canceled": is_canceled,
        })
    return out


def valid_unit_txs(
    rows: list,
    ref_date: str,
    lo: float = AREA_MIN_DEFAULT,
    hi: float = AREA_MAX_DEFAULT,
) -> list[dict]:
    """해제·직거래 제외, 84㎡대, 최근 TX_WINDOW_MONTHS개월 실거래 (최신순)."""
    if not ref_date:
        return []
    cutoff = shift_months(ref_date, TX_WINDOW_MONTHS)
    picked = [
        t for t in _tx_rows(rows)
        if not t["is_canceled"]
        and t["deal_type_code"] != 1
        and area_in_range(t["area"], lo, hi)
        and t["deal_date"] >= cutoff
    ]
    picked.sort(key=lambda t: (t["deal_date"], t["id"] or 0), reverse=True)
    return picked


def compute_tx_metrics(
    rows: list,
    ref_date: str,
    lo: float = AREA_MIN_DEFAULT,
    hi: float = AREA_MAX_DEFAULT,
) -> dict:
    """{tx_median_3m, tx_median_3m_count, tx_latest, tx_window_start} — 표본 3건 미만이면 중위 None."""
    txs = valid_unit_txs(rows, ref_date, lo, hi)
    prices = [t["price"] for t in txs]
    med = median_int(prices) if len(prices) >= MIN_TX_SAMPLES else None
    return {
        "tx_median_3m": med,
        "tx_median_3m_count": len(prices),
        "tx_latest": (
            {"price": txs[0]["price"], "deal_date": txs[0]["deal_date"], "floor": txs[0]["floor"]}
            if txs else None
        ),
        "tx_window_start": shift_months(ref_date, TX_WINDOW_MONTHS) if ref_date else None,
    }


def nearest_floor_tx(
    rows: list,
    floor: int | None,
    ref_date: str,
    lo: float = AREA_MIN_DEFAULT,
    hi: float = AREA_MAX_DEFAULT,
) -> dict | None:
    """같은 단지·84㎡ 최근 3개월 실거래 중 매물과 층이 가장 가까운 1건 (동점이면 최신)."""
    if floor is None:
        return None
    txs = [t for t in valid_unit_txs(rows, ref_date, lo, hi) if t["floor"] is not None]
    if not txs:
        return None
    best = min(txs, key=lambda t: (abs(int(t["floor"]) - int(floor)), -_date_key(t["deal_date"])))
    return {"floor": int(best["floor"]), "price": best["price"], "deal_date": best["deal_date"]}


def _date_key(ymd: str) -> int:
    return int(str(ymd).replace("-", "")[:8] or 0)


# ── 판정 ────────────────────────────────────────────────────────────────────
def gap_pct(asking_price: int | None, tx_median: int | None) -> float | None:
    """(호가 − 실거래 3개월 중위) / 중위 × 100 (소수 1자리, 양수 = 호가가 비쌈)."""
    if not asking_price or not tx_median:
        return None
    return round((asking_price - tx_median) / tx_median * 100, 1)


def change_pct(prev_price: int | None, price: int | None) -> float | None:
    if not prev_price or not price:
        return None
    return round((price - prev_price) / prev_price * 100, 1)


def is_bargain(gap: float | None, change: float | None) -> bool:
    """호가가 실거래 3개월 중위 이하이거나 3% 이상 인하된 매물."""
    if gap is not None and gap <= 0:
        return True
    if change is not None and change <= BARGAIN_CUT_PCT:
        return True
    return False


# ── 문장 템플릿 (5-3) ────────────────────────────────────────────────────────
def build_summary_opinion(
    *,
    dong: str | None,
    floor: int | None,
    asking_price: int,
    prev_asking_price: int | None,
    status: str,
    last_seen: str | None,
    tx_median: int | None,
    next_floor_tx: dict | None,
    floor_label: str | None = None,
) -> str:
    """개별 매물 1건 문장 — 급매·신규·하락 매물에만 쓰고 나머지는 호출부에서 None 처리.

    ``floor``가 없고 ``floor_label``("저층"/"중층"/"고층")만 있는 매물은 총층을 층으로
    표기하지 않고 구간 이름을 그대로 보여준다(예: "102동 저층").
    """
    where = []
    if dong:
        where.append(f"{dong}동")
    if floor_label:
        where.append(floor_label)
    elif floor is not None:
        where.append(f"{floor}층")
    head = " ".join(where) + " " if where else ""
    parts = [f"{head}{format_eok(asking_price)} —"]

    gap = gap_pct(asking_price, tx_median)
    if gap is None:
        parts.append("실거래 표본 부족(3건 미만)")
    else:
        parts.append(f"최근 3개월 중위 {format_eok(tx_median)} 대비 {gap:+.1f}%")

    if prev_asking_price and prev_asking_price != asking_price:
        month = ""
        if last_seen and len(str(last_seen)) >= 7:
            month = f"{int(str(last_seen)[5:7])}월 "
        word = "호가 인하" if asking_price < prev_asking_price else "호가 인상"
        parts.append(f", {month}{word}({format_signed_manwon(asking_price - prev_asking_price)})")

    text = "".join(parts)
    if next_floor_tx and next_floor_tx.get("price"):
        mmdd = str(next_floor_tx.get("deal_date") or "")[5:10]
        diff = asking_price - int(next_floor_tx["price"])
        text += (
            f" · 같은 {next_floor_tx.get('floor')}층 {mmdd} 실거래 "
            f"{format_eok(next_floor_tx['price'])} 대비 {format_signed_manwon(diff)}"
        )
    return text


def build_complex_opinion(
    *,
    count: int,
    prev_count: int | None,
    ask_min: int | None,
    prev_min: int | None,
    ask_median: int | None,
    tx_median: int | None,
    tx_median_count: int,
    bargain_count: int,
    new_count: int,
    cut_count: int,
    removed_count: int,
    target_price: int | None,
    lowest: dict | None = None,
) -> str:
    """단지 단위 '호가 vs 실거래' 의견 — 5-3 표의 1~6순위를 위에서부터 적용해 첫 문장만.

    실거래 표본이 3건 미만이면 갭·급매 판정이 불가하므로 보류 문장을 쓴다(추정 금지).
    """
    if count <= 0:
        return "등록 매물 없음 — 호가 판정 보류."

    if tx_median is None:
        base = (
            f"실거래 3개월 표본 부족({tx_median_count}건) — 호가 갭 판정 보류 · "
            f"매물 {count}건"
        )
        if ask_min is not None:
            base += f", 최저 호가 {format_eok(ask_min)}"
        if ask_median is not None:
            base += f", 호가 중위 {format_eok(ask_median)}"
        if cut_count:
            base += f" · 오늘 호가 인하 {cut_count}건"
        return base + "."

    gap = gap_pct(ask_min, tx_median)

    # 1. 목표가 이하 매물 존재
    if bargain_count > 0 and target_price and ask_min is not None and ask_min <= target_price:
        where = ""
        if lowest:
            bits = []
            if lowest.get("dong"):
                bits.append(f"{lowest['dong']}동")
            if lowest.get("floor_label"):
                bits.append(str(lowest["floor_label"]))
            elif lowest.get("floor") is not None:
                bits.append(f"{lowest['floor']}층")
            if bits:
                where = "(" + " ".join(bits) + ", "
            else:
                where = "("
            return (
                f"🎯 목표가({format_eok(target_price)}) 이하 매물 {bargain_count}건 — "
                f"최저 {format_eok(ask_min)}{where}실거래 3개월 중위 "
                f"{format_eok(tx_median)} 대비 {gap:+.1f}%)"
            )
        return (
            f"🎯 목표가({format_eok(target_price)}) 이하 매물 {bargain_count}건 — "
            f"최저 {format_eok(ask_min)} (실거래 3개월 중위 {format_eok(tx_median)} 대비 {gap:+.1f}%)"
        )

    if gap is None:
        return f"매물 {count}건 — 호가 갭 판정 보류."

    # 2. 호가가 실거래 중위 이하
    if gap <= 0:
        return f"호가가 실거래 중위보다 {abs(gap):.1f}% 낮음 — 매수자 우위 신호"

    # 3. 호가 프리미엄 10% 이상
    if gap >= 10:
        return f"호가 프리미엄 +{gap:.1f}% — 실거래가 따라오지 않으면 관망 우위"

    # 4. 매물 적체 + 최저 호가 하락
    if prev_count is not None and prev_min is not None and count > prev_count and ask_min <= prev_min:
        return (
            f"매물 +{count - prev_count}건 적체, 최저 호가 "
            f"{format_eok(prev_min)}→{format_eok(ask_min)} — 매도자 우위 약화"
        )

    # 5. 매물 감소 + 최저 호가 상승
    if prev_count is not None and prev_min is not None and count < prev_count and ask_min > prev_min:
        return (
            f"매물 −{prev_count - count}건, 최저 호가 {format_signed_manwon(ask_min - prev_min)} — 하방 지지"
        )

    # 6. 그 외
    return "호가·실거래 모두 보합 — 변동 없음"
