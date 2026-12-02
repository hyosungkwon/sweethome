"""대출 시뮬레이션 및 예산 역산 단일 정본 모듈.

프론트엔드 정적 모드 동일 구현: frontend/src/constants/regionRules.js
(calcMonthlyPayment, calcMaxLoanFromMonthly, loanCap, simulateLoan, calcBudgetForRule)
규제 변경 시 양쪽을 1:1로 동기화하고 backend/tests/test_simulator.py로 검증합니다.
"""
from __future__ import annotations

from services.region_rules import REGION_RULES, DEFAULT_RULE as _DEFAULT_RULE

# 수도권 스트레스 DSR 가산 금리 (%p) — 금융위 가계부채 관리방안(2025-10-15 / 2026-06-30)
STRESS_DSR_ADD_RATE: float = 3.0


def loan_cap(price: int) -> int:
    """수도권 시가 구간별 주담대 한도 캡 (만원 단위).

    출처: 금융위 가계부채 점검회의(2025-10-15 / 2026-06-30)
    - 시가 15억 이하: 6억 (60,000만원)
    - 시가 15억 초과 ~ 25억 이하: 4억 (40,000만원)
    - 시가 25억 초과: 2억 (20,000만원)
    """
    if price <= 150000:
        return 60000
    if price <= 250000:
        return 40000
    return 20000


def calc_monthly_payment(loan_manwon: float, annual_rate: float, years: int) -> float:
    """원리금균등상환 월납입금 (만원 단위)."""
    if loan_manwon <= 0:
        return 0.0
    r = annual_rate / 100 / 12
    n = years * 12
    if r == 0:
        return loan_manwon / n
    factor = (1 + r) ** n
    return loan_manwon * r * factor / (factor - 1)


def calc_max_loan_from_payment(monthly_payment: float, annual_rate: float, years: int) -> int:
    """월납입 한도로 역산한 최대 대출 가능액 (만원 단위)."""
    if monthly_payment <= 0:
        return 0
    r = annual_rate / 100 / 12
    n = years * 12
    if r == 0:
        return int(monthly_payment * n)
    factor = (1 + r) ** n
    return int(monthly_payment * (factor - 1) / (r * factor))


def simulate(
    property_price: int,
    cash: int,
    annual_income: int,
    existing_monthly: int,
    is_no_home: bool,
    interest_rate: float,
    loan_period: int,
    region_code: str,
) -> dict:
    code = (region_code or "")[:5]
    rule = REGION_RULES.get(code, _DEFAULT_RULE)

    ltv_pct = rule["ltv_no_home"] if is_no_home else rule["ltv_1home"]
    ltv_limit = int(property_price * ltv_pct / 100)
    cap_limit = loan_cap(property_price)

    stress_rate = round(interest_rate + STRESS_DSR_ADD_RATE, 2)
    monthly_income = annual_income / 12 if annual_income > 0 else 0.0
    max_monthly_new = max(0.0, monthly_income * 0.4 - existing_monthly)
    dsr_limit = calc_max_loan_from_payment(max_monthly_new, stress_rate, loan_period)

    max_loan = min(ltv_limit, dsr_limit, cap_limit)
    required_cash = property_price - max_loan

    # 실제 월 납입금 (적용 금리 기준) vs 심사 월 납입금 (스트레스 금리 기준)
    monthly_payment = calc_monthly_payment(max_loan, interest_rate, loan_period)
    total_monthly = monthly_payment + existing_monthly
    dsr = round(total_monthly / monthly_income * 100, 1) if monthly_income > 0 else 0.0

    stress_monthly_payment = calc_monthly_payment(max_loan, stress_rate, loan_period)
    stress_total_monthly = stress_monthly_payment + existing_monthly
    stress_dsr = round(stress_total_monthly / monthly_income * 100, 1) if monthly_income > 0 else 0.0

    cash_shortfall = max(0, required_cash - cash)

    if ltv_limit <= dsr_limit and ltv_limit <= cap_limit:
        binding_factor = "LTV"
    elif cap_limit <= dsr_limit:
        binding_factor = "LIMIT"
    else:
        binding_factor = "DSR"

    return {
        "region_code": code,
        "region_name": rule["name"],
        "region_type": rule["type"],
        "regulation_type": rule["regulation_type"],
        "is_tohe": bool(rule.get("is_tohe", False)),
        "effective_from": rule.get("effective_from"),
        "source": rule.get("source"),
        "verified": bool(rule.get("verified", False)),
        "ltv_pct": ltv_pct,
        "ltv_limit": ltv_limit,
        "dsr_limit": dsr_limit,
        "loan_cap": cap_limit,
        "max_loan": max_loan,
        "required_cash": int(required_cash),
        "monthly_payment": round(monthly_payment, 1),
        "total_monthly": round(total_monthly, 1),
        "dsr": dsr,
        "stress_rate": stress_rate,
        "stress_monthly_payment": round(stress_monthly_payment, 1),
        "stress_dsr": stress_dsr,
        "is_feasible": cash >= required_cash and stress_dsr <= 40.0,
        "cash_shortfall": int(cash_shortfall),
        "binding_factor": binding_factor,
    }


def _budget_for_rule(
    cash: int,
    annual_income: int,
    existing_monthly: int,
    is_no_home: bool,
    interest_rate: float,
    loan_period: int,
    rule: dict,
    dsr_cap: float = 0.40,
    include_closing_cost: bool = True,
) -> dict:
    """특정 지역 규칙 + 스트레스 DSR + 시가별 대출한도 캡 기준 최대 매수 가능 주택 가격 역산 (만원)."""
    ltv_pct = rule["ltv_no_home"] if is_no_home else rule["ltv_1home"]
    ltv_ratio = ltv_pct / 100.0

    # 부대비용(취득세·중개보수 등 약 3.5%) 반영 시 실질 가용 현금 계산
    effective_cash = int(cash / 1.035) if include_closing_cost and cash > 0 else max(0, cash)

    stress_rate = round(interest_rate + STRESS_DSR_ADD_RATE, 2)
    monthly_income = annual_income / 12.0 if annual_income > 0 else 0.0
    max_monthly_new = max(0.0, monthly_income * dsr_cap - existing_monthly)
    dsr_max_loan = calc_max_loan_from_payment(max_monthly_new, stress_rate, loan_period)

    if ltv_ratio <= 0.0:
        max_price = effective_cash
        binding_factor = "LTV"
    else:
        # LTV 제약: 자기자본 >= (1 - LTV) * 매매가  →  매매가 <= effective_cash / (1 - LTV)
        ltv_max_price = int(effective_cash / (1.0 - ltv_ratio)) if ltv_ratio < 1.0 else effective_cash
        dsr_max_price = effective_cash + dsr_max_loan

        # 시가 구간별 대출한도 캡(15억 이하 6억, 15~25억 4억, 25억 초과 2억) 반영
        candidates: list[tuple[int, str]] = []

        def _pick_binding(p_ltv: int, p_dsr: int, p_cap: int, tier_ceil: int | None) -> tuple[int, str]:
            best = min(p_ltv, p_dsr, p_cap)
            if tier_ceil is not None and best > tier_ceil:
                return tier_ceil, "LIMIT"
            if p_ltv <= p_dsr and p_ltv <= p_cap:
                return best, "LTV"
            if p_cap <= p_dsr:
                return best, "LIMIT"
            return best, "DSR"

        # Tier 1: price <= 150,000 (cap 60,000)
        p1, b1 = _pick_binding(ltv_max_price, dsr_max_price, effective_cash + 60000, 150000)
        candidates.append((p1, b1))

        # Tier 2: 150,000 < price <= 250,000 (cap 40,000)
        raw2 = min(ltv_max_price, dsr_max_price, effective_cash + 40000)
        if raw2 > 150000:
            p2, b2 = _pick_binding(ltv_max_price, dsr_max_price, effective_cash + 40000, 250000)
            candidates.append((p2, b2))

        # Tier 3: price > 250,000 (cap 20,000)
        raw3 = min(ltv_max_price, dsr_max_price, effective_cash + 20000)
        if raw3 > 250000:
            p3, b3 = _pick_binding(ltv_max_price, dsr_max_price, effective_cash + 20000, None)
            candidates.append((p3, b3))

        max_price, binding_factor = max(candidates, key=lambda x: x[0])

    max_loan = max(0, max_price - effective_cash)
    cap_at_price = loan_cap(max_price)
    closing_cost = int(max_price * 0.035) if include_closing_cost else 0

    monthly_payment = calc_monthly_payment(max_loan, interest_rate, loan_period)
    total_monthly = monthly_payment + existing_monthly
    dsr = round(total_monthly / monthly_income * 100, 1) if monthly_income > 0 else 0.0

    stress_monthly_payment = calc_monthly_payment(max_loan, stress_rate, loan_period)
    stress_dsr = round((stress_monthly_payment + existing_monthly) / monthly_income * 100, 1) if monthly_income > 0 else 0.0

    return {
        "max_price": int(max_price),
        "max_loan": int(max_loan),
        "loan_cap": int(cap_at_price),
        "effective_cash": int(effective_cash),
        "closing_cost": int(closing_cost),
        "ltv_pct": ltv_pct,
        "dsr_max_loan": int(dsr_max_loan),
        "monthly_payment": round(monthly_payment, 1),
        "total_monthly": round(total_monthly, 1),
        "dsr": dsr,
        "stress_rate": stress_rate,
        "stress_dsr": stress_dsr,
        "binding_factor": binding_factor,
        "effective_from": rule.get("effective_from"),
        "verified": bool(rule.get("verified", False)),
    }


def calculate_budget(
    cash: int,
    annual_income: int,
    existing_monthly: int,
    is_no_home: bool,
    interest_rate: float,
    loan_period: int,
    region_code: str = "41135",
    include_closing_cost: bool = True,
) -> dict:
    """선택 지역 3단계(안정/적정/최대) 예산 시나리오 + 6개 구 비교 결과 반환."""
    rule = REGION_RULES.get(region_code, _DEFAULT_RULE)

    safe = _budget_for_rule(
        cash, annual_income, existing_monthly, is_no_home,
        interest_rate, loan_period, rule, dsr_cap=0.30,
        include_closing_cost=include_closing_cost,
    )
    moderate = _budget_for_rule(
        cash, annual_income, existing_monthly, is_no_home,
        interest_rate, loan_period, rule, dsr_cap=0.35,
        include_closing_cost=include_closing_cost,
    )
    maximum = _budget_for_rule(
        cash, annual_income, existing_monthly, is_no_home,
        interest_rate, loan_period, rule, dsr_cap=0.40,
        include_closing_cost=include_closing_cost,
    )

    by_region = []
    for code, r in REGION_RULES.items():
        res = _budget_for_rule(
            cash, annual_income, existing_monthly, is_no_home,
            interest_rate, loan_period, r, dsr_cap=0.40,
            include_closing_cost=include_closing_cost,
        )
        by_region.append({
            "region_code": code,
            "region_name": r["name"],
            "regulation_type": r["regulation_type"],
            **res,
        })

    return {
        "region_code": region_code,
        "region_name": rule["name"],
        "regulation_type": rule["regulation_type"],
        "effective_from": rule.get("effective_from"),
        "source": rule.get("source"),
        "verified": bool(rule.get("verified", False)),
        "scenarios": {
            "safe": safe,
            "moderate": moderate,
            "maximum": maximum,
        },
        "by_region": by_region,
    }
