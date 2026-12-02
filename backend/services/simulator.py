REGION_RULES = {
    "41131": {"name": "성남시 수정구", "type": "조정",    "ltv_no_home": 70, "ltv_1home": 50, "is_tohe": False},
    "41133": {"name": "성남시 중원구", "type": "조정",    "ltv_no_home": 70, "ltv_1home": 50, "is_tohe": False},
    "41135": {"name": "성남시 분당구", "type": "투기과열", "ltv_no_home": 50, "ltv_1home": 30, "is_tohe": True},
    "41461": {"name": "용인시 수지구", "type": "조정",    "ltv_no_home": 70, "ltv_1home": 50, "is_tohe": False},
    "41463": {"name": "용인시 기흥구", "type": "일반",    "ltv_no_home": 70, "ltv_1home": 60, "is_tohe": False},
    "41465": {"name": "용인시 처인구", "type": "일반",    "ltv_no_home": 80, "ltv_1home": 70, "is_tohe": False},
}

_DEFAULT_RULE = {"name": "기타", "type": "일반", "ltv_no_home": 70, "ltv_1home": 60, "is_tohe": False}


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
