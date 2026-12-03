"""국토부 API 페이지네이션(A-5) 및 해제 신고·직거래 필터링(A-4) 단위 테스트.

실행: python backend/tests/test_molit.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, Transaction
from services.molit import _parse_item, fetch_raw, save_transactions


def _make_xml(total_count: int, items: list[dict]) -> str:
    body_items = []
    for it in items:
        tags = "".join(f"<{k}>{v}</{k}>" for k, v in it.items())
        body_items.append(f"<item>{tags}</item>")
    return (
        "<response>"
        "<header><resultCode>000</resultCode><resultMsg>OK</resultMsg></header>"
        f"<body><items>{''.join(body_items)}</items><totalCount>{total_count}</totalCount></body>"
        "</response>"
    )


def test_pagination_merges_two_pages():
    """1,240건 응답 시 pageNo=1(1,000건) + pageNo=2(240건) 자동 병합 확인."""
    page1_items = [
        {"aptNm": f"단지{i}", "dealAmount": "90,000", "excluUseAr": "84.9", "dealYear": "2026", "dealMonth": "06", "dealDay": "01", "floor": "10", "sggCd": "41463", "umdCd": "10200"}
        for i in range(1000)
    ]
    page2_items = [
        {"aptNm": f"단지{1000 + i}", "dealAmount": "91,000", "excluUseAr": "84.9", "dealYear": "2026", "dealMonth": "06", "dealDay": "02", "floor": "11", "sggCd": "41463", "umdCd": "10200"}
        for i in range(240)
    ]

    xml1 = _make_xml(1240, page1_items)
    xml2 = _make_xml(1240, page2_items)

    call_pages = []

    async def fake_get(url, params=None):
        p = params["pageNo"]
        call_pages.append(p)
        resp = MagicMock()
        resp.status_code = 200
        resp.url = f"{url}?pageNo={p}"
        resp.text = xml1 if p == 1 else xml2
        resp.raise_for_status = MagicMock()
        return resp

    fake_client = MagicMock()
    fake_client.get = AsyncMock(side_effect=fake_get)
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=None)

    with patch("services.molit.httpx.AsyncClient", return_value=fake_client):
        with patch("services.molit.PAGE_DELAY_SEC", 0.0):
            items, debug = asyncio.run(fetch_raw("4146300000", "202606", max_pages=10))

    assert call_pages == [1, 2], f"expected [1, 2], got {call_pages}"
    assert debug["pages"] == 2
    assert debug["total_count"] == 1240
    assert debug["items_count"] == 1240
    assert len(items) == 1240


def test_parse_and_save_canceled_and_direct():
    """해제 신고(cdealType=O)와 직거래(dealingGbn=직거래) 파싱·저장·공존 처리 확인."""
    f_cancel = _parse_item(
        {
            "aptNm": "기흥역더퍼스트푸르지오",
            "dealAmount": "97,000",
            "excluUseAr": "84.95",
            "dealYear": "2026",
            "dealMonth": "11",
            "dealDay": "20",
            "floor": "8",
            "sggCd": "41463",
            "umdCd": "10200",
            "dealingGbn": "중개거래",
            "cdealType": "O",
            "cdealDay": "26.11.25",
            "aptDong": "102",
        },
        "4146310200",
    )
    assert f_cancel["is_canceled"] == 1
    assert f_cancel["deal_type"] == "중개거래"
    assert f_cancel["cancel_day"] == "26.11.25"
    assert f_cancel["apt_dong"] == "102"

    f_direct = _parse_item(
        {
            "aptNm": "기흥역더퍼스트푸르지오",
            "dealAmount": "85,000",
            "excluUseAr": "84.95",
            "dealYear": "2026",
            "dealMonth": "11",
            "dealDay": "10",
            "floor": "5",
            "sggCd": "41463",
            "umdCd": "10200",
            "dealingGbn": "직거래",
        },
        "4146310200",
    )
    assert f_direct["is_canceled"] == 0
    assert f_direct["deal_type"] == "직거래"

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    try:
        # 1) 정상 + 해제(동일 키) + 직거래 저장
        raw_batch = [
            {
                "aptNm": "기흥역더퍼스트푸르지오", "dealAmount": "97,000", "excluUseAr": "84.95",
                "dealYear": "2026", "dealMonth": "11", "dealDay": "20", "floor": "8",
                "sggCd": "41463", "umdCd": "10200", "dealingGbn": "중개거래",
            },
            {
                "aptNm": "기흥역더퍼스트푸르지오", "dealAmount": "97,000", "excluUseAr": "84.95",
                "dealYear": "2026", "dealMonth": "11", "dealDay": "20", "floor": "8",
                "sggCd": "41463", "umdCd": "10200", "dealingGbn": "중개거래", "cdealType": "O", "cdealDay": "26.11.22",
            },
            {
                "aptNm": "기흥역더퍼스트푸르지오", "dealAmount": "85,000", "excluUseAr": "84.95",
                "dealYear": "2026", "dealMonth": "11", "dealDay": "10", "floor": "5",
                "sggCd": "41463", "umdCd": "10200", "dealingGbn": "직거래",
            },
            {
                "aptNm": "기흥역더퍼스트푸르지오", "dealAmount": "105,000", "excluUseAr": "84.95",
                "dealYear": "2026", "dealMonth": "10", "dealDay": "05", "floor": "15",
                "sggCd": "41463", "umdCd": "10200", "dealingGbn": "중개거래",
            },
        ]
        saved = save_transactions(db, "4146300000", raw_batch)
        # 같은 응답에 정상·해제가 함께 온 97,000 건은 해제 우선으로 1행만 저장된다(v1.13.1 / A-1).
        assert saved == 3

        valid_rows = db.query(Transaction).filter(Transaction.is_canceled == 0).all()
        canceled_rows = db.query(Transaction).filter(Transaction.is_canceled == 1).all()
        assert len(valid_rows) == 2
        assert len(canceled_rows) == 1

        # 2) 다음 달 재조회 시 기존 105,000 거래가 해제된 경우 -> 기존 정상 행이 is_canceled=1로 전환
        save_transactions(
            db,
            "4146300000",
            [
                {
                    "aptNm": "기흥역더퍼스트푸르지오", "dealAmount": "105,000", "excluUseAr": "84.95",
                    "dealYear": "2026", "dealMonth": "10", "dealDay": "05", "floor": "15",
                    "sggCd": "41463", "umdCd": "10200", "dealingGbn": "중개거래", "cdealType": "O", "cdealDay": "26.11.28",
                }
            ],
        )
        valid_after = db.query(Transaction).filter(Transaction.is_canceled == 0).all()
        canceled_after = db.query(Transaction).filter(Transaction.is_canceled == 1).all()
        assert len(valid_after) == 1
        assert len(canceled_after) == 2
        # 해제 제외 평균(85,000) vs 전체 포함 평균 변동 검증
        avg_valid = sum(t.price for t in valid_after) / len(valid_after)
        avg_all = sum(t.price for t in valid_after + canceled_after) / len(valid_after + canceled_after)
        assert avg_valid != avg_all
    finally:
        db.close()


if __name__ == "__main__":
    test_pagination_merges_two_pages()
    print("PASS: test_pagination_merges_two_pages")
    test_parse_and_save_canceled_and_direct()
    print("PASS: test_parse_and_save_canceled_and_direct")
    print("ALL 2 MOLIT TESTS PASSED")
