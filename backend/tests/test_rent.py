"""전세가율·갭 분석(B-1 / 작업 2) 단위 테스트."""
from __future__ import annotations

import asyncio
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.molit_rent import compute_rent_metrics, estimate_acquisition_and_brokerage


def test_giheung_the_first_jeonse_ratio():
    """수용 기준: 기흥역더퍼스트푸르지오 84㎡ 전세 6.8억 / 매매 9.7억 -> 전세가율 70.1%, 갭 2.9억 + B-1 정본 부대비용."""
    rents = [
        {"id": 1, "deal_date": "2026-11-24", "deposit": 68000, "monthly_rent": 0, "floor": 12, "area": 84.95, "is_canceled": 0},
        {"id": 2, "deal_date": "2026-10-15", "deposit": 10000, "monthly_rent": 170, "floor": 8, "area": 84.95, "is_canceled": 0},
    ]
    m = compute_rent_metrics(97000, rents, ref_date="2026-12-03")
    assert m["jeonse_price"] == 68000
    assert m["jeonse_ratio"] == 70.1
    assert m["gap"] == 29000
    # B-1 정본: 9.7억 취득세 3,395만(3.5%) + 중개보수 533.5만(0.5%+VAT) = 3,928.5 -> 3,929만
    assert m["closing_cost"] == 3929
    assert estimate_acquisition_and_brokerage(97000) == 3929
    assert m["gap_cash"] == 29000 + 3929
    assert m["monthly_convert"] == 27000  # 10,000 + 170 * 100
    assert m["jeonse_count"] == 1
    assert m["wolse_count"] == 1
    assert m["as_of"] == "2026-12-03"
    assert "RTMSDataSvcAptRent" in m["source"]


def test_min_months_six_blocks_ratio_estimation():
    """작업 2: 전월세 수집 기간이 6개월 미만이면 전세가율·갭을 추정하지 않고 None 반환."""
    rents_3m = [
        {"id": 1, "deal_date": "2026-11-24", "deposit": 68000, "monthly_rent": 0, "floor": 12, "area": 84.95, "is_canceled": 0},
        {"id": 2, "deal_date": "2026-10-15", "deposit": 67000, "monthly_rent": 0, "floor": 9, "area": 84.95, "is_canceled": 0},
        {"id": 3, "deal_date": "2026-09-10", "deposit": 66000, "monthly_rent": 0, "floor": 7, "area": 84.95, "is_canceled": 0},
    ]
    blocked = compute_rent_metrics(97000, rents_3m, ref_date="2026-12-03", min_months=6)
    assert blocked["insufficient_months"] is True
    assert blocked["jeonse_ratio"] is None
    assert blocked["gap"] is None
    assert blocked["gap_cash"] is None

    # 6개월 이상 수집이 확보되면 최근 3개월 중위가 기준으로 정상 산출
    ok = compute_rent_metrics(97000, rents_3m, ref_date="2026-12-03", min_months=6, coverage_months=12)
    assert ok["insufficient_months"] is False
    assert ok["jeonse_price"] == 67000
    assert ok["gap"] == 30000
    assert ok["gap_cash"] == 30000 + 3929


def test_no_rent_data_returns_none():
    """전세 데이터가 없으면 추정하지 않고 None 반환."""
    m = compute_rent_metrics(97000, [], ref_date="2026-12-03")
    assert m["jeonse_price"] is None
    assert m["jeonse_ratio"] is None
    assert m["gap"] is None
    assert m["gap_cash"] is None


def test_collect_rent_403_stops_gracefully(tmp_path, monkeypatch):
    """작업 2 수용 기준: 403 Forbidden 시 전월세 수집만 중단하고 예외 없이 0 반환."""
    import scripts.collect_rent as cr

    summary_path = tmp_path / "summary.md"
    monkeypatch.setenv("MOLIT_API_KEY", "DUMMY_TEST_KEY")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))

    calls = {"n": 0}

    async def fake_fetch_403(*args, **kwargs):
        calls["n"] += 1
        raise RuntimeError("Client error '403 Forbidden' for url ...")

    monkeypatch.setattr(cr, "fetch_rent_raw", fake_fetch_403)
    saved = asyncio.run(cr.collect_rent_months(db=None, months=12, district_codes=["41463"]))
    assert saved == 0
    assert calls["n"] == 1  # 첫 403에서 즉시 중단
    assert "403 Forbidden" in summary_path.read_text(encoding="utf-8")


if __name__ == "__main__":
    test_giheung_the_first_jeonse_ratio()
    test_min_months_six_blocks_ratio_estimation()
    test_no_rent_data_returns_none()
    print("ALL RENT TESTS PASSED")
