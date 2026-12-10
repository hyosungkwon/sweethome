"""실거래 자동 수집 배치(collect_all_dongs) 회귀 테스트.

배경
----
국토부 아파트매매 실거래 API(`RTMSDataSvcAptTradeDev`)는 **시군구(LAWD_CD) 단위** 응답을
준다. 그런데 배치는 6개 구 86개 동을 동마다 호출해 같은 구 응답을 86번(월 단위로는 172번)
다시 받고 있었다. 응답 항목에는 법정동코드(sggCd+umdCd)가 실려 있어 구 단위 1회 호출로도
동별 저장이 가능하다.

검증 항목
---------
1. 같은 구의 동이 몇 개든 API 호출은 구 단위 1회(× 대상월)다.
2. 그래도 `CollectLog` 는 기존과 같이 동(법정동코드 10자리) 단위로 남고, 건수는 그 동 몫이다.
3. 리(里) 코드로 저장된 건은 소속 읍면 코드의 CollectLog 로 집계된다(법정동 매핑 호환).
4. 구형(한글 필드) 응답처럼 항목에 동 코드가 없으면 동별 호출로 되돌아간다.
5. 같은 응답을 다시 수집해도 중복 저장되지 않는다(멱등).
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from models import Base, CollectLog, Complex, Region, Transaction  # noqa: E402
from services import molit  # noqa: E402
from services.bjdong_codes import BJ_DONGS, BJ_DONG_SIGUNGU  # noqa: E402


def _target_months() -> list[str]:
    today = date.today()
    last = today.replace(day=1) - timedelta(days=1)
    return [
        f"{today.year}{str(today.month).zfill(2)}",
        f"{last.year}{str(last.month).zfill(2)}",
    ]


def _make_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)


def _seed_regions(session_factory) -> list[Region]:
    db = session_factory()
    rows = [
        Region(sido="경기도", sigungu=BJ_DONG_SIGUNGU[code], dong=name, dong_code=code)
        for code, name in BJ_DONGS.items()
    ]
    db.add_all(rows)
    db.commit()
    db.close()
    return rows


def _item(dong_code: str, apt_name: str, price: str = "90,000", day: str = "05") -> dict:
    """영문(신규) 필드 형식의 실거래 항목 — 항목 자체가 법정동코드를 갖는다."""
    sgg, umd = dong_code[:5], dong_code[5:]
    return {
        "aptNm": apt_name,
        "dealAmount": price,
        "excluUseAr": "84.9",
        "dealYear": "2026",
        "dealMonth": "11",
        "dealDay": day,
        "floor": "10",
        "buildYear": "2019",
        "roadNm": "기흥역로16",
        "sggCd": sgg,
        "umdCd": umd,
        "dealingGbn": "중개거래",
    }


def _install_fake_fetch(monkeypatch, per_dong_items: dict[str, list[dict]]):
    """구 코드로 호출하면 그 구에 속한 모든 동의 항목을 한 응답으로 돌려준다."""
    calls: list[tuple[str, str]] = []

    async def fake_fetch_transactions(dong_code: str, yyyymm: str, max_pages: int = 10):
        calls.append((dong_code, yyyymm))
        lawd = dong_code[:5]
        items: list[dict] = []
        for code, rows in per_dong_items.items():
            if code[:5] == lawd:
                items.extend(rows)
        return items

    monkeypatch.setattr(molit, "fetch_transactions", fake_fetch_transactions)
    return calls


def test_batch_calls_once_per_sigungu(monkeypatch):
    """86개 동을 구 단위로 묶어 6개 구 × 2개월 = 12회만 호출한다(기존 172회)."""
    session_factory = _make_session()
    _seed_regions(session_factory)
    months = _target_months()

    per_dong_items = {
        "4113510300": [_item("4113510300", "한솔마을1단지", "120,000", "03"),
                       _item("4113510300", "한솔마을1단지", "118,000", "07")],
        "4113511200": [_item("4113511200", "판교알파리움1단지", "150,000", "04")],
        "4146310200": [_item("4146310200", "기흥역더퍼스트푸르지오", "97,000", "20")],
    }
    calls = _install_fake_fetch(monkeypatch, per_dong_items)
    monkeypatch.setattr("database.SessionLocal", session_factory)

    summary = asyncio.run(molit.collect_all_dongs())

    expected_lawds = {code[:5] for code in BJ_DONGS}
    assert summary["lawd_calls"] == len(expected_lawds) * len(months), summary
    assert summary["dong_calls"] == 0
    assert len(calls) == len(expected_lawds) * len(months)
    # 호출 인자는 모두 5자리 시군구 코드여야 한다(동 단위 호출 없음).
    assert {c[0] for c in calls} == expected_lawds
    assert all(len(c[0]) == 5 for c in calls)
    assert {c[1] for c in calls} == set(months)


def test_collect_log_keeps_per_dong_counts(monkeypatch):
    """구 단위 1회 수집이어도 CollectLog 는 동 단위로 남고 건수는 그 동 몫이다."""
    session_factory = _make_session()
    _seed_regions(session_factory)
    months = _target_months()

    per_dong_items = {
        "4113510300": [_item("4113510300", "한솔마을1단지", "120,000", "03"),
                       _item("4113510300", "한솔마을1단지", "118,000", "07")],
        "4113511200": [_item("4113511200", "판교알파리움1단지", "150,000", "04")],
        "4113510100": [_item("4113510100", "분당파크뷰", "130,000", "11")],
    }
    _install_fake_fetch(monkeypatch, per_dong_items)
    monkeypatch.setattr("database.SessionLocal", session_factory)

    asyncio.run(molit.collect_all_dongs())

    db = session_factory()
    try:
        logs = db.query(CollectLog).all()
        by_dong = {row.dong_code: row for row in logs}
        # 동마다 1행(동 86개), 잘못된 시드 코드가 섞이지 않는다.
        assert len(logs) == len(BJ_DONGS)
        assert set(by_dong) == set(BJ_DONGS)
        assert all(row.source == "batch" for row in logs)
        assert all(row.status == "ok" for row in logs)

        # 대상월 2개에 같은 항목이 한 번씩 응답으로 오지만, 저장은 첫 달에만 일어난다(중복 방지).
        assert by_dong["4113510300"].count == 2
        assert by_dong["4113511200"].count == 1
        assert by_dong["4113510100"].count == 1
        # 거래가 없는 동은 0건으로 남는다(기존 동작과 같다).
        assert by_dong["4113510200"].count == 0

        # 단지·거래도 동 코드(10자리) 그대로 저장된다.
        complexes = db.query(Complex).all()
        assert {c.dong_code for c in complexes} == {"4113510300", "4113511200", "4113510100"}
        assert db.query(Transaction).count() == 4
    finally:
        db.close()


def test_collect_log_rolls_up_ri_codes_to_eupmyeon(monkeypatch):
    """리(里) 코드 거래는 소속 읍면 CollectLog 로 집계된다(bjdong_codes 호환)."""
    session_factory = _make_session()
    _seed_regions(session_factory)
    per_dong_items = {
        # 포곡읍 삼계리(4146125021) — Region 은 포곡읍(4146125000)만 있다.
        "4146125021": [_item("4146125021", "삼계리빌라", "35,000", "12")],
    }
    _install_fake_fetch(monkeypatch, per_dong_items)
    monkeypatch.setattr("database.SessionLocal", session_factory)

    asyncio.run(molit.collect_all_dongs())

    db = session_factory()
    try:
        log = db.query(CollectLog).filter(CollectLog.dong_code == "4146125000").first()
        assert log is not None and log.count == 1
        # 리 코드 자체로 CollectLog 를 만들지 않는다(시드에 없는 코드 노출 방지).
        assert db.query(CollectLog).filter(CollectLog.dong_code == "4146125021").first() is None
    finally:
        db.close()


def test_batch_is_idempotent(monkeypatch):
    """같은 응답을 다시 수집해도 신규 저장 0건 — 중복 적재가 없다."""
    session_factory = _make_session()
    _seed_regions(session_factory)
    per_dong_items = {"4146510100": [_item("4146510100", "수지힐스테이트", "88,000", "09")]}
    _install_fake_fetch(monkeypatch, per_dong_items)
    monkeypatch.setattr("database.SessionLocal", session_factory)

    first = asyncio.run(molit.collect_all_dongs())
    db = session_factory()
    try:
        assert db.query(Transaction).count() == 1
        assert db.query(CollectLog).filter(CollectLog.dong_code == "4146510100").first().count == 1
    finally:
        db.close()

    second = asyncio.run(molit.collect_all_dongs())
    assert second["lawd_calls"] == first["lawd_calls"]
    db = session_factory()
    try:
        assert db.query(Transaction).count() == 1
        latest = (
            db.query(CollectLog)
            .filter(CollectLog.dong_code == "4146510100")
            .order_by(CollectLog.id.desc())
            .first()
        )
        assert latest.count == 0  # 두 번째 실행은 신규 0건
    finally:
        db.close()


def test_legacy_korean_response_falls_back_to_per_dong(monkeypatch):
    """한글 필드(구형) 응답은 항목에 동 코드가 없어 동별 호출로 되돌아간다."""
    session_factory = _make_session()
    _seed_regions(session_factory)
    months = _target_months()
    dong_codes = set(BJ_DONGS)

    calls: list[str] = []

    async def fake_fetch(dong_code: str, yyyymm: str, max_pages: int = 10):
        calls.append(dong_code)
        # 구형 응답(한글 필드) — 동 코드 없음
        return [{
            "아파트": f"{dong_code[-5:]}단지",
            "거래금액": "50,000",
            "전용면적": "59.9",
            "년": "2026",
            "월": "11",
            "일": "01",
            "층": "3",
            "건축년도": "2001",
            "도로명": "테스트로1",
        }]

    monkeypatch.setattr(molit, "fetch_transactions", fake_fetch)
    monkeypatch.setattr("database.SessionLocal", session_factory)

    summary = asyncio.run(molit.collect_all_dongs())

    assert summary["lawd_calls"] == 0
    assert summary["dong_calls"] == len(dong_codes) * len(months)
    # 첫 달에는 형식 확인용 구 호출 1회가 더 있다(이후 달은 바로 동별).
    assert len(calls) == 1 + len(dong_codes) * len(months)
    assert set(calls[1:]) == dong_codes

    db = session_factory()
    try:
        # 동별 호출이므로 단지의 법정동코드는 10자리 동 코드로 남는다.
        assert {c.dong_code for c in db.query(Complex).all()} == dong_codes
        assert db.query(CollectLog).filter(CollectLog.dong_code == "4113510300").first().count == 1
    finally:
        db.close()


def test_save_transactions_fills_counts_by_dong():
    """save_transactions 는 counts_by_dong 을 항목의 법정동코드별 신규 건수로 채운다."""
    session_factory = _make_session()
    db = session_factory()
    try:
        counts: dict[str, int] = {}
        saved = molit.save_transactions(
            db,
            "4113500000",
            [
                _item("4113510300", "A단지", "100,000", "01"),
                _item("4113510300", "A단지", "101,000", "02"),
                _item("4113511200", "B단지", "120,000", "03"),
            ],
            counts_by_dong=counts,
        )
        assert saved == 3
        assert counts == {"4113510300": 2, "4113511200": 1}
    finally:
        db.close()
