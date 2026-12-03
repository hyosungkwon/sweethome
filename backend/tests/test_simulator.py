"""규제 상수·대출 한도 캡·스트레스 DSR 회귀 테스트 (Phase 12-2 / A-3).

실행: python backend/tests/test_simulator.py  또는  pytest backend/tests/test_simulator.py
"""
from __future__ import annotations

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.region_rules import REGION_RULES
from services.simulator import (
    calc_acquisition_tax,
    calc_brokerage_fee,
    calc_total_cost_compare,
    calculate_budget,
    loan_cap,
    simulate,
)


def test_giheung_970m_no_home():
    """케이스 1: 기흥 9.7억 무주택 -> LTV 40%, 대출 38,800, 필요현금 58,200, DSR 미구속."""
    r = simulate(
        property_price=97000,
        cash=45000,
        annual_income=20000,
        existing_monthly=0,
        is_no_home=True,
        interest_rate=5.1,
        loan_period=30,
        region_code="41463",
    )
    assert r["ltv_pct"] == 40
    assert r["max_loan"] == 38800
    assert r["required_cash"] == 58200
    assert r["binding_factor"] == "LTV"
    assert r["is_tohe"] is True
    assert r["effective_from"] == "2026-07-01"
    assert r["dsr_limit"] > r["ltv_limit"]
    assert r["stress_rate"] == 8.1
    assert r["is_feasible"] is False
    assert r["cash_shortfall"] == 13200


def test_giheung_970m_1home():
    """케이스 2: 기흥 9.7억 1주택 -> LTV 0%, 대출 0, 필요현금 97,000."""
    r = simulate(
        property_price=97000,
        cash=45000,
        annual_income=20000,
        existing_monthly=0,
        is_no_home=False,
        interest_rate=5.1,
        loan_period=30,
        region_code="41463",
    )
    assert r["ltv_pct"] == 0
    assert r["max_loan"] == 0
    assert r["required_cash"] == 97000
    assert r["binding_factor"] == "LTV"


def test_bundang_1500m_cap():
    """케이스 3: 분당 15억 무주택 -> 대출 <= 60,000 (한도 캡 6억)."""
    r = simulate(
        property_price=150000,
        cash=90000,
        annual_income=20000,
        existing_monthly=0,
        is_no_home=True,
        interest_rate=5.1,
        loan_period=30,
        region_code="41135",
    )
    assert r["loan_cap"] == 60000
    assert r["max_loan"] <= 60000


def test_bundang_2000m_cap():
    """케이스 4: 분당 20억 무주택 -> 대출 <= 40,000 (한도 캡 4억, LIMIT 구속)."""
    r = simulate(
        property_price=200000,
        cash=160000,
        annual_income=20000,
        existing_monthly=0,
        is_no_home=True,
        interest_rate=5.1,
        loan_period=30,
        region_code="41135",
    )
    assert r["loan_cap"] == 40000
    assert r["max_loan"] == 40000
    assert r["binding_factor"] == "LIMIT"


def test_cheoin_500m_no_home():
    """케이스 5: 처인 5억 무주택 -> 비규제 일반 LTV 70%, 대출 35,000."""
    r = simulate(
        property_price=50000,
        cash=20000,
        annual_income=10000,
        existing_monthly=0,
        is_no_home=True,
        interest_rate=5.1,
        loan_period=30,
        region_code="41461",
    )
    assert REGION_RULES["41461"]["type"] == "일반"
    assert r["ltv_pct"] == 70
    assert r["max_loan"] == 35000
    assert r["required_cash"] == 15000


def test_giheung_budget_450m_cash():
    """예산계산기 검증: 현금 4.5억, 연소득 2억, 기흥구 LTV 40% -> 최대 매수가 7억대(72,463만원)."""
    b = calculate_budget(
        cash=45000,
        annual_income=20000,
        existing_monthly=0,
        is_no_home=True,
        interest_rate=5.1,
        loan_period=30,
        region_code="41463",
        include_closing_cost=True,
    )
    max_p = b["scenarios"]["maximum"]["max_price"]
    assert 72000 <= max_p <= 73000, f"unexpected max_price={max_p}"
    assert b["scenarios"]["maximum"]["ltv_pct"] == 40
    assert b["scenarios"]["maximum"]["binding_factor"] == "LTV"


def test_loan_cap_tiers():
    assert loan_cap(150000) == 60000
    assert loan_cap(150001) == 40000
    assert loan_cap(250000) == 40000
    assert loan_cap(250001) == 20000


def test_acquisition_tax_three_tiers():
    """Phase 13-2(B-1): 지방세법 취득세 3구간(6억 이하 / 6~9억 / 9억 초과) 검증."""
    # 1) 6억 이하 (84㎡): 1.0% + 0.1% = 1.1%
    t1 = calc_acquisition_tax(60000, area=84.9, is_no_home=True, is_regulated=True)
    assert t1["base_rate"] == 1.0
    assert t1["total_rate"] == 1.1
    assert t1["total_tax"] == 660.0

    # 2) 6~9억 (7.5억, 84㎡): (7.5*2/3 - 3) = 2.0% + 교육 0.2% = 2.2%
    t2 = calc_acquisition_tax(75000, area=84.9, is_no_home=True, is_regulated=True)
    assert t2["base_rate"] == 2.0
    assert t2["total_rate"] == 2.2
    assert t2["total_tax"] == 1650.0

    # 3) 9억 초과 (9.7억): 3.0% + 교육 0.3% + 농특 0.2% = 3.5% -> 3,395만원
    t3 = calc_acquisition_tax(97000, area=84.92, is_no_home=True, is_regulated=True)
    assert t3["total_rate"] == 3.5
    assert t3["total_tax"] == 3395.0


def test_giheung_970m_total_cost_compare():
    """Phase 13-2(B-1): 기흥 1040 9.7억 무주택·4.5억·5.1%·30년 통합 비교 정밀 검증."""
    b = calc_brokerage_fee(97000, include_vat=True)
    assert b["rate"] == 0.5
    assert b["total_fee"] == 533.5

    res = calc_total_cost_compare(
        candidates=[
            {"complex_id": 1040, "unit_type_id": 2401, "name": "기흥역더퍼스트푸르지오", "area": 84.92, "price": 97000, "floor": 8, "region_code": "41463"},
        ],
        cash=45000,
        annual_income=20000,
        existing_monthly=0,
        is_no_home=True,
        interest_rate=5.1,
        loan_period=30,
        repayment_type="equal_payment",
    )
    it = res["items"][0]
    assert it["sim"]["max_loan"] == 38800
    assert it["sim"]["required_cash"] == 58200
    assert it["acquisition_tax"]["total_tax"] == 3395.0
    assert it["brokerage_fee"]["total_fee"] == 533.5
    assert it["monthly_payment"] == 210.7
    assert it["first_month_interest"] == 164.9


if __name__ == "__main__":
    tests = [
        test_giheung_970m_no_home,
        test_giheung_970m_1home,
        test_bundang_1500m_cap,
        test_bundang_2000m_cap,
        test_cheoin_500m_no_home,
        test_giheung_budget_450m_cash,
        test_loan_cap_tiers,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print(f"ALL {len(tests)} TESTS PASSED")
