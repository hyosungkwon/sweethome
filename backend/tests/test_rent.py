"""전세가율·갭 분석(B-1 / 12-3-A) 단위 테스트."""
from __future__ import annotations

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.molit_rent import compute_rent_metrics


def test_giheung_the_first_jeonse_ratio():
    """수용 기준: 기흥역더퍼스트푸르지오 84㎡ 전세 6.8억 / 매매 9.7억 -> 전세가율 70.1%, 갭 2.9억."""
    rents = [
        {"id": 1, "deal_date": "2026-11-24", "deposit": 68000, "monthly_rent": 0, "floor": 12, "area": 84.95, "is_canceled": 0},
        {"id": 2, "deal_date": "2026-10-15", "deposit": 10000, "monthly_rent": 170, "floor": 8, "area": 84.95, "is_canceled": 0},
    ]
    m = compute_rent_metrics(97000, rents, ref_date="2026-12-03")
    assert m["jeonse_price"] == 68000
    assert m["jeonse_ratio"] == 70.1
    assert m["gap"] == 29000
    assert m["gap_cash"] > 29000
    assert m["monthly_convert"] == 27000  # 10,000 + 170 * 100
    assert m["jeonse_count"] == 1
    assert m["wolse_count"] == 1


def test_no_rent_data_returns_none():
    """전세 데이터가 없으면 추정하지 않고 None 반환."""
    m = compute_rent_metrics(97000, [], ref_date="2026-12-03")
    assert m["jeonse_price"] is None
    assert m["jeonse_ratio"] is None
    assert m["gap"] is None
    assert m["gap_cash"] is None


if __name__ == "__main__":
    test_giheung_the_first_jeonse_ratio()
    print("PASS: test_giheung_the_first_jeonse_ratio")
    test_no_rent_data_returns_none()
    print("PASS: test_no_rent_data_returns_none")
    print("ALL 2 RENT TESTS PASSED")
