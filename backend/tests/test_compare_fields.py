"""비교 카드 데이터 계약 — 평형·거래일 경과·표본 수 병기(P1/P2).

비교 카드(`/api/compare`)와 정적 클라이언트가 같은 필드를 내려 주도록, 백엔드 응답에
`latest_deal_date`·`days_since_deal`·`sample_counts` 가 들어 있는지 확인한다.
거래일이 오래된 시세를 '현재가'로 오해하지 않도록, 표본이 몇 건인지 분모를 함께 보여 주기
위한 필드다.
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from models import Base, Complex, Transaction, UnitType  # noqa: E402
from routers.compare import compare_units  # noqa: E402


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def _seed(db, name="기흥역더퍼스트푸르지오", dong_code="4146310200", area=84.95):
    c = Complex(name=name, dong_code=dong_code, address="기흥역로16", build_year=2019)
    db.add(c)
    db.flush()
    ut = UnitType(complex_id=c.id, exclusive_area=area, area_type="84")
    db.add(ut)
    db.flush()
    return c, ut


def _add_deal(db, c, ut, days_ago: int, price: int):
    d = (date.today() - timedelta(days=days_ago)).isoformat()
    db.add(Transaction(
        complex_id=c.id,
        unit_type_id=ut.id,
        price=price,
        floor=10,
        deal_date=d,
        area=ut.exclusive_area,
        is_canceled=0,
    ))
    db.commit()
    return d


def _compare(db, c, ut):
    return compare_units(
        complex_unit_ids=f"{c.id}:{ut.id}",
        annual_income=None,
        cash=None,
        is_no_home=True,
        existing_monthly=0,
        interest_rate=3.5,
        loan_period=30,
        db=db,
    )[0]


def test_compare_returns_deal_date_and_sample_counts(db):
    c, ut = _seed(db)
    # 최근 3개월 안 3건 + 4개월 전 1건(3개월 창 밖)
    latest = _add_deal(db, c, ut, days_ago=5, price=97_000)
    _add_deal(db, c, ut, days_ago=20, price=95_000)
    _add_deal(db, c, ut, days_ago=60, price=94_000)
    _add_deal(db, c, ut, days_ago=120, price=92_000)

    row = _compare(db, c, ut)

    assert row["latest_deal_date"] == latest
    assert row["days_since_deal"] == 5
    counts = row["sample_counts"]
    assert counts["all"] == 4
    assert counts["m3"] == 3  # 5일·20일·60일 전 (3개월 창)
    assert counts["m6"] >= counts["m3"]
    assert counts["m12"] >= counts["m6"]
    # 평형은 ㎡ 값 그대로 — 프론트가 ㎡·평을 함께 보여 준다.
    assert row["exclusive_area"] == pytest.approx(84.95)


def test_compare_excludes_canceled_from_samples(db):
    c, ut = _seed(db, name="테스트단지", dong_code="4113510300")
    _add_deal(db, c, ut, days_ago=10, price=100_000)
    canceled = Transaction(
        complex_id=c.id,
        unit_type_id=ut.id,
        price=101_000,
        floor=11,
        deal_date=(date.today() - timedelta(days=12)).isoformat(),
        area=ut.exclusive_area,
        is_canceled=1,
    )
    db.add(canceled)
    db.commit()

    row = _compare(db, c, ut)
    assert row["sample_counts"]["all"] == 1  # 해제 거래는 표본에서 뺀다


def test_compare_without_transactions_returns_nulls(db):
    c, ut = _seed(db, name="거래없는단지", dong_code="4146510100")
    row = _compare(db, c, ut)
    assert row["current_price"] is None
    assert row["latest_deal_date"] is None
    assert row["days_since_deal"] is None
    assert row["sample_counts"]["all"] == 0
