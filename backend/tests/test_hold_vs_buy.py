"""매수 vs 보유(월세/전세) 손익분기 계산기 단위 테스트 (B-7 / 12-3-B)."""
from __future__ import annotations

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.simulator import calc_hold_vs_buy


def test_user_case_2026_11_30():
    """수용 기준: 9.7억·자기자본 4.5억·대출 5.2억·5.1%·예금 3.5%·월세 170만·보증금 1억 -> 2년 손익분기 10억 670만(세전) ±50만."""
    res = calc_hold_vs_buy(
        property_price=97000,
        cash=45000,
        loan_rate=5.1,
        deposit_rate=3.5,
        monthly_rent=170,
        rent_deposit=10000,
        years=2,
        acq_tax_rate=3.8,
    )
    p = res["primary"]
    assert p["loan_amount"] == 52000
    assert p["idle_cash"] == 35000
    # 취득·중개비용 제외 순이자 기준 손익분기(세전): 100,674만원 (10억 670만 ±50만 이내)
    assert abs(p["breakeven_pretax_ex_acq"] - 100670) <= 50, f"got {p['breakeven_pretax_ex_acq']}"
    # 취득·중개비용 3.8% 포함 실질 손익분기(세전): 104,360만원
    assert p["breakeven_pretax"] > p["breakeven_pretax_ex_acq"]
    assert len(res["sensitivity"]) >= 3


if __name__ == "__main__":
    test_user_case_2026_11_30()
    print("PASS: test_user_case_2026_11_30")
    print("ALL 1 HOLD-VS-BUY TESTS PASSED")
