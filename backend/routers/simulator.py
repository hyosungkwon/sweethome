from fastapi import APIRouter
from pydantic import BaseModel
from services.simulator import REGION_RULES, simulate as _simulate, calculate_budget as _calculate_budget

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


@router.get("/simulator/regions")
def get_regions():
    return [
        {"code": code, "name": info["name"], "type": info["type"]}
        for code, info in REGION_RULES.items()
    ]
