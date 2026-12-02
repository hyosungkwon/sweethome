from services.region_rules import REGION_RULES, DEFAULT_RULE as _DEFAULT_RULE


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
    rule = REGION_RULES.get(region_code, _DEFAULT_RULE)

    ltv_pct = rule["ltv_no_home"] if is_no_home else rule["ltv_1home"]
    ltv_limit = int(property_price * ltv_pct / 100)

    monthly_income = annual_income / 12
    max_monthly_new = monthly_income * 0.4 - existing_monthly
    dsr_limit = calc_max_loan_from_payment(max(0, max_monthly_new), interest_rate, loan_period)

    max_loan = min(ltv_limit, dsr_limit)
    required_cash = property_price - max_loan
    monthly_payment = calc_monthly_payment(max_loan, interest_rate, loan_period)
    total_monthly = monthly_payment + existing_monthly
    dsr = round(total_monthly / monthly_income * 100, 1) if monthly_income > 0 else 0.0

    cash_shortfall = max(0, required_cash - cash)

    return {
        "region_name": rule["name"],
        "region_type": rule["type"],
        "ltv_pct": ltv_pct,
        "ltv_limit": ltv_limit,
        "dsr_limit": dsr_limit,
        "max_loan": max_loan,
        "required_cash": int(required_cash),
        "monthly_payment": round(monthly_payment, 1),
        "total_monthly": round(total_monthly, 1),
        "dsr": dsr,
        "is_feasible": cash >= required_cash and dsr <= 40,
        "cash_shortfall": int(cash_shortfall),
        "binding_factor": "LTV" if ltv_limit <= dsr_limit else "DSR",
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
    """특정 지역 규칙과 DSR 상한 기준 최대 매수 가능 주택 가격 역산 (만원)."""
    ltv_pct = rule["ltv_no_home"] if is_no_home else rule["ltv_1home"]
    ltv_ratio = ltv_pct / 100.0

    # 부대비용(취득세·중개보수 등 약 3.5%) 반영 시 실질 가용 현금 계산
    effective_cash = int(cash / 1.035) if include_closing_cost and cash > 0 else max(0, cash)

    monthly_income = annual_income / 12.0 if annual_income > 0 else 0.0
    max_monthly_new = max(0.0, monthly_income * dsr_cap - existing_monthly)
    dsr_max_loan = calc_max_loan_from_payment(max_monthly_new, interest_rate, loan_period)

    # LTV 제약: 자기자본 >= (1 - LTV) * 매매가  →  매매가 <= cash / (1 - LTV)
    ltv_max_price = int(effective_cash / (1.0 - ltv_ratio)) if ltv_ratio < 1.0 else effective_cash
    dsr_max_price = effective_cash + dsr_max_loan

    if ltv_max_price <= dsr_max_price:
        max_price = ltv_max_price
        binding_factor = "LTV"
    else:
        max_price = dsr_max_price
        binding_factor = "DSR"

    max_loan = max(0, max_price - effective_cash)
    closing_cost = int(max_price * 0.035) if include_closing_cost else 0
    monthly_payment = calc_monthly_payment(max_loan, interest_rate, loan_period)
    total_monthly = monthly_payment + existing_monthly
    dsr = round(total_monthly / monthly_income * 100, 1) if monthly_income > 0 else 0.0

    return {
        "max_price": int(max_price),
        "max_loan": int(max_loan),
        "effective_cash": int(effective_cash),
        "closing_cost": int(closing_cost),
        "ltv_pct": ltv_pct,
        "dsr_max_loan": int(dsr_max_loan),
        "monthly_payment": round(monthly_payment, 1),
        "total_monthly": round(total_monthly, 1),
        "dsr": dsr,
        "binding_factor": binding_factor,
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
        "scenarios": {
            "safe": safe,
            "moderate": moderate,
            "maximum": maximum,
        },
        "by_region": by_region,
    }
