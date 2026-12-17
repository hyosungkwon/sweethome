"""「서울 선행 · 기흥구 거래절벽 · 전세 하방 · 관망 신호」 단위 테스트 (v1.27.0).

검증 항목
- 기흥구 3개월 거래량 증감률·가격 변화·거래절벽 단계 판정
- 서울 선행지표 1순위(서울 실거래 집계 파일) · 2순위(뉴스 방향) 폴백
- 전세 하방 신호: 전월세 실거래가 있으면 전세가율, 없으면 뉴스 폴백
- 12/26 관망 판단 문구(D-day)와 종합 레벨
- 데이터가 하나도 없을 때 예외 없이 available:false 로 내려가는지
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, Complex, News, Rent, Transaction
from services.market_pulse import (
    DEFAULT_CONFIG,
    compute_giheung_cliff,
    compute_jeonse,
    compute_market_pulse,
    compute_seoul_leading,
    judge_pulse,
)

REF = date(2026, 12, 17)
LAWD = "41463"


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _complex(db, cid: int = 1, lawd: str = LAWD) -> Complex:
    c = Complex(id=cid, name=f"테스트단지{cid}", dong_code=lawd + "10100", address="경기 용인시 기흥구")
    db.add(c)
    db.commit()
    return c


def _tx(db, cid: int, deal_date: str, price: int, area: float = 84.9, canceled: int = 0, tid: int | None = None):
    t = Transaction(
        id=tid,
        complex_id=cid,
        unit_type_id=None,
        deal_date=deal_date,
        price=price,
        floor=10,
        area=area,
        is_canceled=canceled,
    )
    db.add(t)
    return t


def _seed_cliff(db, cid: int = 1):
    """직전 3개월(6/1~9/1) 200건 · 최근 3개월(9/1~) 50건 → 거래량 -75%."""
    _complex(db, cid)
    tid = 1
    for i in range(200):
        _tx(db, cid, (date(2026, 6, 2) + timedelta(days=i % 85)).isoformat(), 80000, tid=tid)
        tid += 1
    for i in range(50):
        _tx(db, cid, (date(2026, 9, 2) + timedelta(days=(i * 3) % 100)).isoformat(), 90000, tid=tid)
        tid += 1
    # 해제 거래는 집계에서 빠져야 한다
    for i in range(40):
        _tx(db, cid, (date(2026, 9, 5) + timedelta(days=(i * 2) % 90)).isoformat(), 99000, canceled=1, tid=tid)
        tid += 1
    db.commit()


def test_giheung_cliff_volume_and_price(db):
    _seed_cliff(db)
    gi = compute_giheung_cliff(db, dict(DEFAULT_CONFIG), REF)

    assert gi["available"] is True
    assert gi["deal_count_3m"] == 50
    assert gi["deal_count_prev_3m"] == 200
    assert gi["volume_change_pct"] == pytest.approx(-75.0)
    assert gi["level"] == "거래절벽"
    assert gi["tone"] == "bad"
    # 최근 50건 9.0억 vs 직전 200건 8.0억 → 84㎡ 중위 +12.5%
    assert gi["median_84_price_change_pct"] == pytest.approx(12.5)
    assert len(gi["monthly"]) == 6


def test_giheung_cliff_small_sample_is_not_labeled_cliff(db):
    _complex(db, 2)
    _tx(db, 2, (REF - timedelta(days=5)).isoformat(), 80000, tid=1)
    db.commit()
    gi = compute_giheung_cliff(db, dict(DEFAULT_CONFIG), REF)
    assert gi["deal_count_3m"] == 1
    assert gi["level"] == "표본 부족"


def test_seoul_leading_prefers_molit_aggregate(db, tmp_path):
    payload = {
        "available": True,
        "schema": 1,
        "as_of": REF.isoformat(),
        "generated_at": "2026-12-17 07:10",
        "districts": [
            {"code": "11680", "name": "강남구", "deal_count_3m": 300, "deal_count_prev_3m": 600,
             "volume_change_pct": -50.0, "price_per_pyeong_3m": 12000, "price_per_pyeong_prev": 12400,
             "price_change_3m_pct": -3.2},
            {"code": "11440", "name": "마포구", "deal_count_3m": 120, "deal_count_prev_3m": 200,
             "volume_change_pct": -40.0, "price_per_pyeong_3m": 8000, "price_per_pyeong_prev": 8000,
             "price_change_3m_pct": 0.0},
        ],
    }
    (tmp_path / "seoul_leading.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    seoul = compute_seoul_leading(db, payload, REF)
    assert seoul["available"] is True
    assert seoul["source"] == "molit"
    assert seoul["deal_count_3m"] == 420
    assert seoul["volume_change_pct"] == pytest.approx(-47.5)
    assert seoul["direction"] == "하락"
    assert seoul["score"] < 0


def test_seoul_leading_falls_back_to_news(db):
    base = datetime(2026, 12, 15, 8, 0)
    titles = [
        "서울 아파트값 2주 연속 하락…낙폭 확대",
        "강남 집값 하락 전환, 거래절벽 본격화",
        "마용성 아파트도 급매물 늘며 약세",
        "서초 아파트 신고가 경신",
    ]
    for i, t in enumerate(titles):
        db.add(News(title=t, url=f"https://news.example/{i}", published_at=base - timedelta(days=i),
                    region="서울시", sentiment="중립"))
    db.commit()

    seoul = compute_seoul_leading(db, None, REF)
    assert seoul["available"] is True
    assert seoul["source"] == "news"
    assert seoul["direction"] == "하락"
    assert seoul["counts"]["total"] == 4


def test_seoul_leading_without_any_signal(db):
    seoul = compute_seoul_leading(db, None, REF)
    assert seoul["available"] is False
    assert seoul["source"] == "none"


def test_seoul_leading_ignores_stale_aggregate(db):
    stale = {
        "available": True,
        "generated_at": "2026-11-20 07:10",  # 27일 전 — 믿지 않고 뉴스로 대체
        "districts": [{"code": "11680", "name": "강남구", "deal_count_3m": 1,
                       "deal_count_prev_3m": 9, "volume_change_pct": -88.9}],
    }
    db.add(News(title="서울 아파트값 하락", url="https://news.example/s", region="서울시",
                published_at=datetime(2026, 12, 15), sentiment="중립"))
    db.commit()
    seoul = compute_seoul_leading(db, stale, REF)
    assert seoul["source"] == "news"
    assert "갱신되지 않음" in seoul["note"]


def test_jeonse_falls_back_to_news(db):
    base = datetime(2026, 12, 14, 8, 0)
    for i, t in enumerate(["서울 전세값 상승세 이어져", "전셋값 오름폭 확대, 월세 전환도 증가"]):
        db.add(News(title=t, url=f"https://news.example/j{i}", published_at=base - timedelta(days=i),
                    region="서울시", sentiment="중립"))
    db.commit()

    jeonse = compute_jeonse(db, dict(DEFAULT_CONFIG), REF)
    assert jeonse["available"] is True
    assert jeonse["source"] == "news"
    assert jeonse["direction"] == "상승"


def test_jeonse_uses_rent_rows_when_available(db):
    _complex(db, 3)
    for i in range(4):
        db.add(Rent(id=100 + i, complex_id=3, unit_type_id=None,
                    deposit=60000 + i * 1000, monthly_rent=0,
                    deal_date=(REF - timedelta(days=10 + i)).isoformat(), floor=5, area=84.9))
    for i in range(4):
        db.add(Rent(id=200 + i, complex_id=3, unit_type_id=None,
                    deposit=55000, monthly_rent=0,
                    deal_date=(REF - timedelta(days=110 + i)).isoformat(), floor=5, area=84.9))
    db.commit()

    jeonse = compute_jeonse(db, dict(DEFAULT_CONFIG), REF, med84_3m=90000)
    assert jeonse["source"] == "rent"
    assert jeonse["direction"] == "상승"
    assert jeonse["jeonse_ratio"] == pytest.approx(68.3, abs=0.5)
    assert jeonse["jeonse_deposit_median_3m"] > 0


def test_judge_pulse_wait_until_deadline():
    seoul = {"available": True, "direction": "하락", "score": -0.8}
    giheung = {"level": "거래절벽"}
    jeonse = {"direction": "상승"}
    verdict = judge_pulse(seoul, giheung, jeonse, dict(DEFAULT_CONFIG), REF)

    assert verdict["level"] == "관망(급매 대기)"
    assert verdict["days_left"] == 9
    assert "2026-12-26" in verdict["action"]
    assert "월세 연장" in verdict["action"]
    assert verdict["jeonse_support"].startswith("전세 상승")
    assert "서울 선행 하락" in verdict["headline"]


def test_judge_pulse_after_deadline():
    verdict = judge_pulse(
        {"direction": "하락", "score": -0.8}, {"level": "거래절벽"}, {"direction": "보합"},
        dict(DEFAULT_CONFIG), date(2026, 12, 28),
    )
    assert verdict["deadline_passed"] is True
    assert "기한 도래" in verdict["action"]


def test_compute_market_pulse_shape_and_fallback(db, tmp_path):
    _seed_cliff(db)
    db.add(News(title="서울 아파트값 하락, 강남 거래절벽", url="https://news.example/x",
                published_at=datetime(2026, 12, 15), region="서울시", sentiment="악재"))
    db.add(News(title="기흥 전셋값 상승세", url="https://news.example/y",
                published_at=datetime(2026, 12, 15), region="용인시 기흥구", sentiment="중립"))
    db.commit()

    pulse = compute_market_pulse(db, tmp_path, today=REF)
    assert pulse["schema"] == 1
    assert pulse["title"] == "서울 선행 · 기흥구 거래절벽 · 관망 신호"
    assert set(pulse["signals"]) == {"seoul_leading", "giheung_cliff", "jeonse"}
    assert len(pulse["summary_lines"]) == 3
    assert pulse["verdict"]["level"].startswith("관망")
    assert pulse["signals"]["giheung_cliff"]["district_code"] == LAWD
    # 파일은 export_static 이 쓰지만, 반환값은 그대로 JSON 직렬화 가능해야 한다
    json.dumps(pulse, ensure_ascii=False)


def test_compute_market_pulse_empty_db_does_not_raise(db, tmp_path):
    pulse = compute_market_pulse(db, tmp_path, today=REF)
    assert pulse["signals"]["giheung_cliff"]["available"] is False
    assert pulse["signals"]["seoul_leading"]["available"] is False
    assert pulse["signals"]["jeonse"]["available"] is False
    assert pulse["verdict"]["level"] in {"관망(급매 대기)", "관망", "혼조", "매수 검토"}
