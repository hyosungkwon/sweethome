"""
「서울 선행 · 기흥구 거래절벽 · 전세 하방 · 관망 신호」 통합 지표 (v1.27.0).

매일 07:00 스냅샷(`update_snapshot.py`) → `export_static()` 이 `market_pulse.json` 을 만들고,
같은 값을 `meta.json` 의 `market_pulse` 에 요약해 둔다. 07:20 NAS 브리핑(n8n)과 대시보드 카드가
같은 파일을 읽으므로 웹·텔레그램이 같은 판단을 말한다.

세 신호
1) 서울 선행  — 서울 핵심 6개 구(강남·서초·송파·마포·용산·성동) 실거래 3개월 거래량·가격 변화.
   · `collect_seoul_leading.py` 가 매일 아침 남긴 `seoul_leading.json` 이 있으면 그것을 쓴다(1순위).
   · 없으면(API 키 없음·수집 실패·로컬 실행) 뉴스 제목의 서울·강남권 방향 키워드로 대체한다(2순위).
2) 기흥구 거래절벽 — 기흥구(41463) 전체 실거래 최근 90일 거래량 vs 직전 90일 증감률 + 가격 변화.
3) 전세 하방 — 전월세 실거래(Rent)가 있으면 전세 보증금 중위·전세가율, 없으면 전세 뉴스 방향.

모든 값은 있는 데이터로만 계산하고, 없으면 `available: false` 와 사유를 남긴다(추정 금지).
네트워크·API 키가 없어도 이 모듈 자체는 항상 동작한다.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from sqlalchemy import or_
from sqlalchemy.orm import Session

from models import News, Rent, Transaction
from services.district_stats import (
    _avg_ppp,
    _date_str,
    _deal_count,
    _not_canceled,
    _resolve_ref_date,
    get_complex_ids_for_district,
)

KST = timezone(timedelta(hours=9))

# 서울 선행지표 대상 — 강남3구 + 마용성
SEOUL_CORE_DISTRICTS: dict[str, str] = {
    "11680": "강남구",
    "11650": "서초구",
    "11710": "송파구",
    "11440": "마포구",
    "11170": "용산구",
    "11200": "성동구",
}

DEFAULT_CONFIG: dict = {
    "district": "41463",
    "district_name": "용인시 기흥구",
    "target_price": 92000,      # 84㎡ 목표가(만원) — 12/26 관망 판단 기준
    "deadline": "2026-12-26",   # 집주인 연락·월세 연장 결정 기한
}

# 뉴스 방향 판정 키워드 (제목 + 요약)
DOWN_WORDS = (
    "하락", "급락", "내려", "내림", "약세", "조정", "거래절벽", "급매", "떨어",
    "한파", "침체", "위축", "관망", "축소", "감소", "빠져", "빠진", "꺾",
)
UP_WORDS = (
    "상승", "오름", "올라", "신고가", "강세", "반등", "급등", "상승세", "최고가",
    "회복", "늘어", "증가", "치솟",
)
SEOUL_TOKENS = ("서울", "강남", "서초", "송파", "마포", "용산", "성동", "마용성", "강남3구", "한강벨트")
JEONSE_TOKENS = ("전세", "전셋값", "월세", "전세가율", "임대차")

# 서울 실거래 집계가 이 구 수 미만이면 흐름을 대표한다고 보지 않고 뉴스 방향을 쓴다.
MIN_DISTRICTS_FOR_SIGNAL = 3
# 3개월에 이 폭을 넘는 평당가 변화는 시장이 아니라 표본(평형 믹스) 문제로 본다.
PRICE_SANITY_PCT = 20.0


# ─── 공통 유틸 ────────────────────────────────────────────────────────────────

def _pct(cur: float | None, prev: float | None) -> float | None:
    if cur is None or prev in (None, 0):
        return None
    return round((cur - prev) / prev * 100, 1)


def _resolve_ref(db: Session) -> date:
    """구별 비교(districts.json)와 같은 기준일을 쓴다."""
    return _resolve_ref_date(db)


def _window_count(db: Session, cids: list[int], start: str, end: str) -> int:
    return _deal_count(db, cids, start, end)


def _window_avg_pyeong(db: Session, cids: list[int], start: str, end: str) -> float | None:
    """기간 내 평당가 평균(만원) — districts.json 구별 비교와 같은 계산."""
    return _avg_ppp(db, cids, start, end)


def _window_median_price(
    db: Session,
    cids: list[int],
    start: str,
    end: str,
    area_min: float,
    area_max: float,
) -> tuple[float | None, int]:
    """기간 내 특정 평형대 거래가(만원) 중위값."""
    if not cids:
        return None, 0
    rows = (
        db.query(Transaction.price)
        .filter(
            Transaction.complex_id.in_(cids),
            Transaction.area >= area_min,
            Transaction.area <= area_max,
            Transaction.deal_date >= start,
            Transaction.deal_date <= end,
            _not_canceled(),
        )
        .all()
    )
    vals = [int(p) for (p,) in rows if p]
    if not vals:
        return None, 0
    return float(median(vals)), len(vals)


def _direction_from_text(text: str) -> int:
    """뉴스 문장의 방향: 하락 -1 · 상승 +1 · 판단 불가 0."""
    down = sum(1 for w in DOWN_WORDS if w in text)
    up = sum(1 for w in UP_WORDS if w in text)
    if down > up:
        return -1
    if up > down:
        return 1
    return 0


def _news_direction(rows: list[tuple]) -> dict:
    """(title, url, published_at, sentiment) 목록 → 방향 점수·대표 기사."""
    downs, ups, flat = [], [], []
    for title, url, pub, sentiment, _region in rows:
        text = title or ""
        d = _direction_from_text(text)
        if d == 0 and sentiment == "악재":
            d = -1
        elif d == 0 and sentiment == "호재":
            d = 1
        item = {
            "title": (title or "")[:120],
            "url": url,
            "date": pub.strftime("%Y-%m-%d") if isinstance(pub, datetime) else None,
            "direction": "하락" if d < 0 else ("상승" if d > 0 else "중립"),
        }
        if d < 0:
            downs.append(item)
        elif d > 0:
            ups.append(item)
        else:
            flat.append(item)
    total = len(downs) + len(ups) + len(flat)
    score = round((len(ups) - len(downs)) / total, 2) if total else None
    if score is None:
        direction = None
    elif score <= -0.2:
        direction = "하락"
    elif score >= 0.2:
        direction = "상승"
    else:
        direction = "혼조"
    return {
        "direction": direction,
        "score": score,
        "counts": {"down": len(downs), "up": len(ups), "flat": len(flat), "total": total},
        "samples_down": downs[:2],
        "samples_up": ups[:2],
    }


def _load_json(path: Path) -> dict | None:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return None


def load_config(config_path: Path | None = None) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    path = config_path or (Path(__file__).resolve().parents[2] / "config" / "market_pulse.json")
    data = _load_json(path) or {}
    for key, value in data.items():
        if key in cfg and value is not None:
            cfg[key] = value
    return cfg


# ─── 1) 기흥구 거래절벽 ─────────────────────────────────────────────────────

def _volume_level(change: float | None, count_3m: int) -> tuple[str, str]:
    """거래량 증감률 → (단계, 톤). 톤: bad(경계) · warn · neutral · good."""
    if count_3m == 0:
        return ("집계중", "neutral")
    if count_3m < 30:
        return ("표본 부족", "neutral")
    if change is None:
        return ("집계중", "neutral")
    if change <= -40:
        return ("거래절벽", "bad")
    if change <= -20:
        return ("급감", "warn")
    if change <= -5:
        return ("둔화", "warn")
    if change < 5:
        return ("보합", "neutral")
    return ("활발", "good")


def compute_giheung_cliff(db: Session, config: dict, ref_date: date | None = None) -> dict:
    lawd = str(config.get("district") or "41463")
    ref = ref_date or _resolve_ref_date(db)
    # districts.json 구별 비교와 **같은 구간**을 쓴다(최근 3개월 d3~오늘 · 직전 3개월 d6~d3).
    # 그래야 대시보드의 구별 표와 이 카드의 거래량·가격 변화가 어긋나지 않는다.
    d3 = _date_str(ref, 3)
    d6 = _date_str(ref, 6)
    today_str = ref.isoformat()

    cids = get_complex_ids_for_district(db, lawd)
    count_3m = _window_count(db, cids, d3, today_str)
    count_prev = _window_count(db, cids, d6, d3)
    volume_change = _pct(count_3m, count_prev)

    ppp_3m = _window_avg_pyeong(db, cids, d3, today_str)
    ppp_prev = _window_avg_pyeong(db, cids, d6, d3)
    price_change_3m = _pct(ppp_3m, ppp_prev)

    med84_3m, n84_3m = _window_median_price(db, cids, d3, today_str, 80.0, 90.0)
    med84_prev, _ = _window_median_price(db, cids, d6, d3, 80.0, 90.0)
    med84_change = _pct(med84_3m, med84_prev)

    level, tone = _volume_level(volume_change, count_3m)

    # 최근 6개 **완료** 월별 건수 — 카드의 미니 추세용.
    # 이번 달(진행 중)은 신고 기한(30일) 때문에 항상 적게 보여 빼고, 완료 월만 그린다.
    monthly: list[dict] = []
    y, m = ref.year, ref.month
    m -= 1
    if m == 0:
        m = 12
        y -= 1
    ym_list = []
    for _ in range(6):
        ym_list.append(f"{y}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    ym_list.reverse()
    if cids:
        rows = (
            db.query(Transaction.deal_date)
            .filter(
                Transaction.complex_id.in_(cids),
                Transaction.deal_date >= f"{ym_list[0]}-01",
                _not_canceled(),
            )
            .all()
        )
        by_ym: dict[str, int] = {ym: 0 for ym in ym_list}
        for (dd,) in rows:
            if dd and len(dd) >= 7 and str(dd)[:7] in by_ym:
                by_ym[str(dd)[:7]] += 1
        monthly = [{"ym": ym, "count": by_ym[ym]} for ym in ym_list]

    note_parts = []
    if volume_change is not None:
        note_parts.append(f"최근 3개월 {count_3m}건 · 직전 3개월 {count_prev}건 ({volume_change:+.1f}%)")
    if price_change_3m is not None:
        note_parts.append(f"평당 평균 {price_change_3m:+.1f}%")
    if med84_change is not None:
        note_parts.append(f"84㎡ 중위 {med84_change:+.1f}%")

    return {
        "available": bool(cids),
        "district": config.get("district_name") or "용인시 기흥구",
        "district_code": lawd,
        "as_of": ref.isoformat(),
        "window": {"current": [d3, today_str], "previous": [d6, d3]},
        "deal_count_3m": count_3m,
        "deal_count_prev_3m": count_prev,
        "volume_change_pct": volume_change,
        "level": level,
        "tone": tone,
        "price_per_pyeong_3m": ppp_3m,
        "price_change_3m_pct": price_change_3m,
        "median_84_price_3m": med84_3m,
        "median_84_price_change_pct": med84_change,
        "samples": {"deals_3m": count_3m, "median_84_3m": n84_3m},
        "monthly": monthly,
        "note": " · ".join(note_parts) if note_parts else "거래 데이터 없음",
    }


# ─── 2) 서울 선행지표 ───────────────────────────────────────────────────────

def compute_seoul_leading(db: Session, seoul_data: dict | None, ref_date: date) -> dict:
    """1순위: 서울 실거래 집계 파일 · 2순위: 뉴스 방향."""
    stale_note = None
    if seoul_data and seoul_data.get("available") and seoul_data.get("districts") and not _file_fresh(seoul_data, ref_date):
        stale_note = f"서울 실거래 집계가 {seoul_data.get('generated_at') or '?'} 이후 갱신되지 않음 → 뉴스 방향으로 대체"
        seoul_data = None
    if seoul_data and seoul_data.get("available") and seoul_data.get("districts"):
        parsed = []
        total_cur = total_prev = 0
        counted = 0
        weighted_price_cur: list[float] = []
        weighted_price_prev: list[float] = []
        for d in seoul_data["districts"]:
            cur = d.get("deal_count_3m") or 0
            prev = d.get("deal_count_prev_3m") or 0
            # 최근·직전 3개월 중 한쪽이 비면 증감률이 -100%처럼 왜곡된다 → 합산에서 뺀다
            complete = d.get("complete")
            if complete is None:
                complete = cur > 0 and prev > 0
            if not complete:
                parsed.append({
                    "code": d.get("code"),
                    "name": d.get("name"),
                    "deal_count_3m": cur,
                    "deal_count_prev_3m": prev,
                    "volume_change_pct": None,
                    "price_change_3m_pct": None,
                    "complete": False,
                })
                continue
            counted += 1
            total_cur += cur
            total_prev += prev
            price_chg = d.get("price_change_3m_pct")
            if price_chg is not None and abs(float(price_chg)) > PRICE_SANITY_PCT:
                price_chg = None  # 평형 믹스 차이로 생긴 이상치 → 가격은 판단 보류
            if price_chg is not None and d.get("price_per_pyeong_3m") and d.get("price_per_pyeong_prev"):
                weighted_price_cur.append(float(d["price_per_pyeong_3m"]))
                weighted_price_prev.append(float(d["price_per_pyeong_prev"]))
            parsed.append({
                "code": d.get("code"),
                "name": d.get("name"),
                "deal_count_3m": cur,
                "deal_count_prev_3m": prev,
                "volume_change_pct": d.get("volume_change_pct"),
                "price_change_3m_pct": price_chg,
                "price_band": d.get("price_band"),
                "complete": True,
            })
        if counted < MIN_DISTRICTS_FOR_SIGNAL:
            stale_note = (
                f"서울 실거래 집계가 {counted}/{len(SEOUL_CORE_DISTRICTS)}개 구뿐"
                f"({seoul_data.get('generated_at') or '?'} 수집) → 뉴스 방향으로 대체"
            )
            seoul_data = None
        else:
            volume_change = _pct(total_cur, total_prev)
            price_cur = round(median(weighted_price_cur), 0) if weighted_price_cur else None
            price_prev = round(median(weighted_price_prev), 0) if weighted_price_prev else None
            price_change = _pct(price_cur, price_prev)
            score = _seoul_score(volume_change, price_change)
            direction = _score_to_direction(score)
            total_districts = len(SEOUL_CORE_DISTRICTS)
            return {
                "available": True,
                "source": "molit",
                "source_label": f"서울 핵심 {counted}개 구 실거래(국토부)",
                "as_of": seoul_data.get("as_of"),
                "collected_at": seoul_data.get("generated_at"),
                "districts": parsed,
                "districts_counted": counted,
                "districts_total": total_districts,
                "deal_count_3m": total_cur,
                "deal_count_prev_3m": total_prev,
                "volume_change_pct": volume_change,
                "price_change_3m_pct": price_change,
                "direction": direction,
                "score": score,
                "note": _seoul_note(direction, volume_change, price_change)
                + (f" · {counted}/{total_districts}개 구" if counted < total_districts else ""),
            }

    # ── 뉴스 대체 신호
    cutoff = ref_date - timedelta(days=21)
    rows = (
        db.query(News.title, News.url, News.published_at, News.sentiment, News.region)
        .filter(News.published_at >= datetime.combine(cutoff, datetime.min.time()))
        .order_by(News.published_at.desc())
        .all()
    )
    matched = [
        r for r in rows
        if any(tok in ((r[0] or "") + " " + (r[4] or "")) for tok in SEOUL_TOKENS)
    ]
    news = _news_direction(matched)
    if not news["counts"]["total"]:
        return {
            "available": False,
            "source": "none",
            "source_label": "없음",
            "direction": None,
            "score": None,
            "districts": [],
            "note": stale_note or "서울 실거래·뉴스 신호 없음(수집 전)",
        }
    return {
        "available": True,
        "source": "news",
        "source_label": "서울·강남권 뉴스 방향(21일)",
        "as_of": ref_date.isoformat(),
        "districts": [],
        "direction": news["direction"],
        "score": news["score"],
        "volume_change_pct": None,
        "price_change_3m_pct": None,
        "counts": news["counts"],
        "samples_down": news["samples_down"],
        "samples_up": news["samples_up"],
        "note": _seoul_news_note(news) + (f" ({stale_note})" if stale_note else ""),
    }


def _file_fresh(seoul_data: dict, ref_date: date, max_age_days: int = 10) -> bool:
    """서울 집계 파일이 오래되면(기본 10일) 믿지 않고 뉴스 신호로 대체한다."""
    raw = seoul_data.get("generated_at")
    if not raw:
        return True
    try:
        gen = datetime.strptime(str(raw)[:16], "%Y-%m-%d %H:%M").date()
    except ValueError:
        return True
    return (ref_date - gen).days <= max_age_days


def _seoul_score(volume_change: float | None, price_change: float | None) -> float | None:
    """거래량(60%) + 가격(40%) → -1(하락) ~ +1(상승)."""
    if volume_change is None and price_change is None:
        return None
    vol_part = 0.0
    if volume_change is not None:
        vol_part = max(-1.0, min(1.0, volume_change / 40.0))
    price_part = 0.0
    if price_change is not None:
        price_part = max(-1.0, min(1.0, price_change / 2.0))
    return round(vol_part * 0.6 + price_part * 0.4, 2)


def _score_to_direction(score: float | None) -> str | None:
    if score is None:
        return None
    if score <= -0.2:
        return "하락"
    if score >= 0.2:
        return "상승"
    return "혼조"


def _seoul_note(direction: str | None, volume_change: float | None, price_change: float | None) -> str:
    bits = []
    if volume_change is not None:
        bits.append(f"3개월 거래량 {volume_change:+.1f}%")
    if price_change is not None:
        bits.append(f"평당 중위 {price_change:+.1f}%")
    head = f"서울 핵심 6구 {direction}" if direction else "서울 핵심 6구"
    return f"{head} — " + " · ".join(bits) if bits else head


def _seoul_news_note(news: dict) -> str:
    c = news["counts"]
    return (
        f"서울·강남권 기사 {c['total']}건 중 하락 {c['down']} · 상승 {c['up']} → {news['direction']}"
    )


# ─── 3) 전세 하방 ───────────────────────────────────────────────────────────

def compute_jeonse(db: Session, config: dict, ref_date: date, med84_3m: float | None = None) -> dict:
    lawd = str(config.get("district") or "41463")
    cids = get_complex_ids_for_district(db, lawd)
    d3 = _date_str(ref_date, 3)
    d6 = _date_str(ref_date, 6)  # 전세도 구별 비교와 같은 3개월 구간

    jeonse_rows = []
    if cids:
        jeonse_rows = (
            db.query(Rent.deposit, Rent.deal_date)
            .filter(
                Rent.complex_id.in_(cids),
                or_(Rent.monthly_rent == 0, Rent.monthly_rent.is_(None)),
                Rent.deposit > 0,
                Rent.deal_date >= d6,
            )
            .all()
        )
    cur = [float(dep) for dep, dd in jeonse_rows if dd and dd >= d3]
    prev = [float(dep) for dep, dd in jeonse_rows if dd and d6 <= dd < d3]
    if cur:
        cur_med = round(median(cur), 0)
        prev_med = round(median(prev), 0) if prev else None
        change = _pct(cur_med, prev_med)
        ratio = round(cur_med / med84_3m * 100, 1) if med84_3m else None
        if change is None:
            direction = "집계중"
        elif change >= 1.0:
            direction = "상승"
        elif change <= -1.0:
            direction = "하락"
        else:
            direction = "보합"
        note = f"기흥구 전세 보증금 중위 {int(cur_med):,}만"
        if change is not None:
            note += f" ({change:+.1f}%)"
        if ratio is not None:
            note += f" · 전세가율 {ratio}%"
        return {
            "available": True,
            "source": "rent",
            "source_label": "기흥구 전월세 실거래(국토부)",
            "as_of": ref_date.isoformat(),
            "direction": direction,
            "jeonse_deposit_median_3m": cur_med,
            "jeonse_change_pct": change,
            "jeonse_ratio": ratio,
            "samples": {"jeonse_3m": len(cur)},
            "note": note,
        }

    # 전월세 API 미신청(활용신청 전) — 전세 뉴스 방향으로 대체
    cutoff = ref_date - timedelta(days=21)
    rows = (
        db.query(News.title, News.url, News.published_at, News.sentiment, News.region)
        .filter(News.published_at >= datetime.combine(cutoff, datetime.min.time()))
        .order_by(News.published_at.desc())
        .all()
    )
    matched = [r for r in rows if any(tok in (r[0] or "") for tok in JEONSE_TOKENS)]
    news = _news_direction(matched)
    if not news["counts"]["total"]:
        return {
            "available": False,
            "source": "none",
            "source_label": "없음",
            "direction": None,
            "note": "전월세 실거래·전세 뉴스 없음(전월세 API 활용신청 전)",
        }
    return {
        "available": True,
        "source": "news",
        "source_label": "전세·월세 뉴스 방향(21일)",
        "as_of": ref_date.isoformat(),
        "direction": news["direction"],
        "jeonse_ratio": None,
        "counts": news["counts"],
        "samples_down": news["samples_down"],
        "samples_up": news["samples_up"],
        "note": f"전세 기사 {news['counts']['total']}건 중 상승 {news['counts']['up']} · 하락 {news['counts']['down']} → {news['direction']}",
    }


# ─── 4) 종합 판단 ───────────────────────────────────────────────────────────

_LEVEL_TONE = {
    "관망(급매 대기)": "warn",
    "관망": "warn",
    "혼조": "neutral",
    "매수 검토": "good",
}


def judge_pulse(seoul: dict, giheung: dict, jeonse: dict, config: dict, today: date) -> dict:
    direction_sign = {"하락": -1, "혼조": 0, "상승": 1}
    seoul_part = direction_sign.get(seoul.get("direction"), 0) * (abs(seoul.get("score") or 0) or 0.5)
    vol_level = giheung.get("level")
    vol_part = {
        "거래절벽": -1.0, "급감": -0.7, "둔화": -0.35, "보합": 0.0, "활발": 0.7,
    }.get(vol_level, 0.0)
    market_score = round(seoul_part * 0.55 + vol_part * 0.45, 2)

    if market_score <= -0.5:
        level = "관망(급매 대기)"
    elif market_score <= -0.15:
        level = "관망"
    elif market_score < 0.2:
        level = "혼조"
    else:
        level = "매수 검토"

    target = int(config.get("target_price") or 0)
    deadline_str = config.get("deadline") or ""
    days_left = None
    deadline_passed = False
    if deadline_str:
        try:
            dl = date.fromisoformat(deadline_str)
            days_left = (dl - today).days
            deadline_passed = days_left < 0
        except ValueError:
            pass

    target_label = f"{target / 10000:.2f}".rstrip("0").rstrip(".") + "억" if target else "목표가"
    if level == "매수 검토":
        action = (
            f"거래량·가격이 회복 신호 — {target_label} 이하 급매가 나오면 조건 확인 후 협상 착수"
        )
    elif level == "혼조":
        action = f"{target_label} 이하 급매만 확인하고, {deadline_str or '기한'}까지 추가 신호를 기다림"
    else:
        if deadline_passed:
            action = f"{deadline_str} 기한 도래 — 집주인 연락·월세 연장 여부를 결정"
        else:
            action = (
                f"{deadline_str or '기한'} 집주인 연락 전까지 {target_label} 이하 급매만 확인, "
                f"없으면 월세 연장"
                + (f" (D-{days_left})" if days_left is not None and days_left >= 0 else "")
            )

    jeonse_dir = jeonse.get("direction")
    jeonse_support = None
    if jeonse_dir == "상승":
        jeonse_support = "전세 상승이 매매 하방을 지지 → 급매 출회가 늦어질 수 있음"
    elif jeonse_dir == "하락":
        jeonse_support = "전세 하락은 매매 하방 지지 약화 신호"
    elif jeonse_dir == "보합":
        jeonse_support = "전세 보합 — 하방 지지 중립"

    headline_bits = []
    if seoul.get("direction"):
        headline_bits.append(f"서울 선행 {seoul['direction']}")
    if giheung.get("level") and giheung.get("level") != "집계중":
        headline_bits.append(f"기흥구 {giheung['level']}")
    headline_bits.append(level)
    headline = " · ".join(headline_bits)

    return {
        "level": level,
        "tone": _LEVEL_TONE.get(level, "neutral"),
        "market_score": market_score,
        "headline": headline,
        "action": action,
        "target_price": target or None,
        "deadline": deadline_str or None,
        "days_left": days_left,
        "deadline_passed": deadline_passed,
        "jeonse_support": jeonse_support,
    }


def _fmt_eok(man: float | None) -> str:
    if not man:
        return "-"
    eok = man / 10000
    return f"{eok:.2f}".rstrip("0").rstrip(".") + "억"


def build_summary_lines(seoul: dict, giheung: dict, jeonse: dict, verdict: dict) -> tuple[list[str], list[str]]:
    """카드용 요약 3줄 + 텔레그램 브리핑용 3줄."""
    seoul_line = f"서울 선행: {seoul.get('note') or '신호 없음'}"
    parts = []
    if giheung.get("volume_change_pct") is not None:
        parts.append(
            f"3개월 {giheung['deal_count_3m']}건({giheung['volume_change_pct']:+.1f}%)"
        )
    elif giheung.get("deal_count_3m"):
        parts.append(f"3개월 {giheung['deal_count_3m']}건")
    if giheung.get("price_change_3m_pct") is not None:
        parts.append(f"평당 {giheung['price_change_3m_pct']:+.1f}%")
    if giheung.get("median_84_price_3m"):
        parts.append(f"84㎡ 중위 {_fmt_eok(giheung['median_84_price_3m'])}")
    giheung_line = f"기흥구 {giheung.get('level') or '집계중'}: " + (" · ".join(parts) if parts else "거래 데이터 없음")
    jeonse_line = f"전세 하방: {jeonse.get('note') or '신호 없음'}"

    lines = [seoul_line, giheung_line, jeonse_line]
    briefing = [
        f"서울 선행 {seoul.get('direction') or '-'} — {seoul.get('note') or '신호 없음'}",
        f"기흥구 {giheung.get('level') or '집계중'} — " + (" · ".join(parts) if parts else "거래 데이터 없음"),
        f"전세 하방 {jeonse.get('direction') or '-'} — {jeonse.get('note') or '신호 없음'}",
    ]
    if verdict.get("jeonse_support"):
        briefing.append(verdict["jeonse_support"])
    return lines, briefing


def compute_market_pulse(db: Session, out_dir: Path, today: date | None = None) -> dict:
    """market_pulse.json 본문. 어떤 데이터가 빠져도 예외 없이 dict 를 돌려준다."""
    config = load_config()
    ref_date = today or _resolve_ref_date(db)
    seoul_data = _load_json(out_dir / "seoul_leading.json")

    giheung = compute_giheung_cliff(db, config, ref_date)
    seoul = compute_seoul_leading(db, seoul_data, ref_date)
    jeonse = compute_jeonse(db, config, ref_date, giheung.get("median_84_price_3m"))
    verdict = judge_pulse(seoul, giheung, jeonse, config, today or date.today())
    summary_lines, briefing_lines = build_summary_lines(seoul, giheung, jeonse, verdict)

    return {
        "schema": 1,
        "generated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "as_of": giheung.get("as_of") or ref_date.isoformat(),
        "title": "서울 선행 · 기흥구 거래절벽 · 관망 신호",
        "signals": {
            "seoul_leading": seoul,
            "giheung_cliff": giheung,
            "jeonse": jeonse,
        },
        "verdict": verdict,
        "summary_lines": summary_lines,
        "briefing_lines": briefing_lines,
    }
