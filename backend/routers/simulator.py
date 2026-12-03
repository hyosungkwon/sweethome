from fastapi import APIRouter
from pydantic import BaseModel
from services.simulator import (
    REGION_RULES,
    simulate as _simulate,
    calculate_budget as _calculate_budget,
    calc_hold_vs_buy as _calc_hold_vs_buy,
    calc_total_cost_compare as _calc_total_cost_compare,
)

router = APIRouter()


class SimulateRequest(BaseModel):
    property_price: int       # 만원
    cash: int                 # 만원
    annual_income: int        # 만원
    existing_monthly: int = 0 # 만원
    is_no_home: bool = True
    interest_rate: float = 3.5
    loan_period: int = 30
    region_code: str = "41135"


class BudgetRequest(BaseModel):
    cash: int
    annual_income: int
    existing_monthly: int = 0
    is_no_home: bool = True
    interest_rate: float = 3.5
    loan_period: int = 30
    region_code: str = "41135"
    include_closing_cost: bool = True


@router.post("/simulator/calculate")
def calculate(body: SimulateRequest):
    return _simulate(
        property_price=body.property_price,
        cash=body.cash,
        annual_income=body.annual_income,
        existing_monthly=body.existing_monthly,
        is_no_home=body.is_no_home,
        interest_rate=body.interest_rate,
        loan_period=body.loan_period,
        region_code=body.region_code,
    )


@router.post("/simulator/budget")
def budget(body: BudgetRequest):
    return _calculate_budget(
        cash=body.cash,
        annual_income=body.annual_income,
        existing_monthly=body.existing_monthly,
        is_no_home=body.is_no_home,
        interest_rate=body.interest_rate,
        loan_period=body.loan_period,
        region_code=body.region_code,
        include_closing_cost=body.include_closing_cost,
    )


class HoldVsBuyRequest(BaseModel):
    property_price: int = 97000
    cash: int = 45000
    loan_rate: float = 5.1
    deposit_rate: float = 3.5
    monthly_rent: int = 170
    rent_deposit: int = 10000
    years: int = 2
    acq_tax_rate: float = 3.8
    expected_appreciation_pct: float = 0.0


@router.post("/simulator/hold-vs-buy")
def hold_vs_buy(body: HoldVsBuyRequest):
    return _calc_hold_vs_buy(
        property_price=body.property_price,
        cash=body.cash,
        loan_rate=body.loan_rate,
        deposit_rate=body.deposit_rate,
        monthly_rent=body.monthly_rent,
        rent_deposit=body.rent_deposit,
        years=body.years,
        acq_tax_rate=body.acq_tax_rate,
        expected_appreciation_pct=body.expected_appreciation_pct,
    )


class CompareCostCandidate(BaseModel):
    complex_id: int | None = None
    unit_type_id: int | None = None
    name: str = "후보 단지"
    unit_label: str = ""
    floor: int | None = None
    area: float = 84.9
    price: int = 97000
    region_code: str = "41463"
    pred_12m: int | None = None


class CompareCostRequest(BaseModel):
    candidates: list[CompareCostCandidate]
    cash: int = 45000
    annual_income: int = 20000
    existing_monthly: int = 0
    is_no_home: bool = True
    interest_rate: float = 5.1
    loan_period: int = 30
    repayment_type: str = "equal_payment"
    reg_cost: int = 120
    moving_cost: int = 100
    monthly_rent: int = 170
    rent_deposit: int = 10000
    deposit_rate: float = 3.5
    hold_years: int = 2
    expected_appreciation_pct: float = 0.0


@router.post("/simulator/compare-cost")
def compare_cost(body: CompareCostRequest):
    return _calc_total_cost_compare(
        candidates=[c.model_dump() for c in body.candidates],
        cash=body.cash,
        annual_income=body.annual_income,
        existing_monthly=body.existing_monthly,
        is_no_home=body.is_no_home,
        interest_rate=body.interest_rate,
        loan_period=body.loan_period,
        repayment_type=body.repayment_type,
        reg_cost=body.reg_cost,
        moving_cost=body.moving_cost,
        monthly_rent=body.monthly_rent,
        rent_deposit=body.rent_deposit,
        deposit_rate=body.deposit_rate,
        hold_years=body.hold_years,
        expected_appreciation_pct=body.expected_appreciation_pct,
    )


@router.get("/simulator/regions")
def get_regions():
    return [
        {"code": code, "name": info["name"], "type": info["type"]}
        for code, info in REGION_RULES.items()
    ]
