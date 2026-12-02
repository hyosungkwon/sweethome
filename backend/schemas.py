from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class RegionOut(BaseModel):
    id: int
    sido: str
    sigungu: str
    dong: str
    dong_code: str

    class Config:
        from_attributes = True


class TransactionOut(BaseModel):
    id: int
    price: int
    floor: Optional[int]
    deal_date: Optional[str]
    area: Optional[float]
    deal_type: Optional[str] = None
    is_canceled: Optional[int] = 0

    class Config:
        from_attributes = True


class UnitTypeOut(BaseModel):
    id: int
    area_type: Optional[str]
    exclusive_area: Optional[float]
    floor_plan: Optional[str]

    class Config:
        from_attributes = True


class ComplexSummary(BaseModel):
    id: int
    name: str
    dong_code: str
    address: Optional[str]
    total_units: Optional[int]
    build_year: Optional[int]
    builder: Optional[str]
    recent_price: Optional[int]
    recent_date: Optional[str]
    unit_type_count: int

    class Config:
        from_attributes = True


class ComplexDetail(BaseModel):
    id: int
    name: str
    dong_code: str
    address: Optional[str]
    total_units: Optional[int]
    build_year: Optional[int]
    builder: Optional[str]
    unit_types: List[UnitTypeOut]
    recent_transactions: List[TransactionOut]

    class Config:
        from_attributes = True


class CollectResult(BaseModel):
    dong_code: str
    collected: int
    message: str


class PricePoint(BaseModel):
    deal_date: Optional[str]
    price: int
    floor: Optional[int]
    area: Optional[float]
    deal_type: Optional[str] = None


class PriceSummary(BaseModel):
    recent_price: Optional[int]
    max_price: Optional[int]
    min_price: Optional[int]
    avg_price: Optional[int]
    deal_count: int
    from_peak: Optional[float]   # 전고점 대비 % (음수=하락)
    last_deal_date: Optional[str]
    canceled_count: int = 0
    direct_count: int = 0
    period_start: Optional[str] = None
    period_end: Optional[str] = None


class CollectStatus(BaseModel):
    last_collected_at: Optional[str]
    last_dong_code: Optional[str]
    data_latest_deal_date: Optional[str] = None
    data_stale_days: Optional[int] = None


# ─── Watchlist ────────────────────────────────────────────────────────────────

ALERT_TYPES = ["BELOW_TARGET", "PRICE_DROP_5", "NEW_LOW_52W", "VOLUME_SPIKE"]


class WatchlistCreate(BaseModel):
    complex_id: int
    unit_type_id: Optional[int] = None
    target_price: Optional[int] = None
    alert_types: List[str] = []


class WatchlistUpdate(BaseModel):
    target_price: Optional[int] = None
    alert_types: Optional[List[str]] = None
    is_active: Optional[bool] = None


class WatchlistItemOut(BaseModel):
    id: int
    complex_id: int
    unit_type_id: Optional[int]
    target_price: Optional[int]
    alert_types: List[str]
    is_active: bool
    created_at: Optional[str]
    complex_name: str
    complex_address: Optional[str]
    dong_code: Optional[str]
    unit_type_label: Optional[str]
    exclusive_area: Optional[float]
    current_price: Optional[int]
    current_date: Optional[str]
    achievement_rate: Optional[float]   # 0~100 (100+ = 달성)


# ─── AlertLog ─────────────────────────────────────────────────────────────────

class AlertLogOut(BaseModel):
    id: int
    watchlist_id: int
    alert_type: str
    price: Optional[int]
    sent_at: str
    message: Optional[str]
    complex_name: Optional[str]
    unit_type_label: Optional[str]


# ─── Prediction ───────────────────────────────────────────────────────────────

class PredictionOut(BaseModel):
    id: Optional[int] = None
    confidence: Optional[str] = None
    reason: Optional[str] = None
    pred_3m: Optional[int] = None
    pred_3m_low: Optional[int] = None
    pred_3m_high: Optional[int] = None
    pred_6m: Optional[int] = None
    pred_6m_low: Optional[int] = None
    pred_6m_high: Optional[int] = None
    pred_12m: Optional[int] = None
    pred_12m_low: Optional[int] = None
    pred_12m_high: Optional[int] = None
    pred_target: Optional[int] = None
    pred_target_date: Optional[str] = None
    created_at: Optional[str] = None


# ─── News ─────────────────────────────────────────────────────────────────────

class NewsOut(BaseModel):
    id: int
    title: str
    url: Optional[str] = None
    published_at: Optional[datetime] = None
    region: Optional[str] = None
    sentiment: Optional[str] = None
    category: Optional[str] = None
    impact_score: Optional[float] = None
    summary: Optional[str] = None

    class Config:
        from_attributes = True
