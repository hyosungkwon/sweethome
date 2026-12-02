from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class Region(Base):
    __tablename__ = "regions"

    id = Column(Integer, primary_key=True, index=True)
    sido = Column(String(50), nullable=False)
    sigungu = Column(String(50), nullable=False)
    dong = Column(String(50), nullable=False)
    dong_code = Column(String(10), unique=True, nullable=False, index=True)


class Complex(Base):
    __tablename__ = "complexes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    dong_code = Column(String(10), ForeignKey("regions.dong_code"), nullable=False)
    address = Column(String(200))
    total_units = Column(Integer)
    build_year = Column(Integer)
    builder = Column(String(100))

    unit_types = relationship("UnitType", back_populates="complex")
    transactions = relationship("Transaction", back_populates="complex")
    watchlist = relationship("Watchlist", back_populates="complex")
    predictions = relationship("Prediction", back_populates="complex")


class UnitType(Base):
    __tablename__ = "unit_types"

    id = Column(Integer, primary_key=True, index=True)
    complex_id = Column(Integer, ForeignKey("complexes.id"), nullable=False)
    area_type = Column(String(20))  # 59/84/110
    exclusive_area = Column(Float)
    floor_plan = Column(String(50))

    complex = relationship("Complex", back_populates="unit_types")
    transactions = relationship("Transaction", back_populates="unit_type")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    complex_id = Column(Integer, ForeignKey("complexes.id"), nullable=False)
    unit_type_id = Column(Integer, ForeignKey("unit_types.id"), nullable=True)
    price = Column(Integer, nullable=False)  # 만원 단위
    floor = Column(Integer)
    deal_date = Column(String(10))  # YYYY-MM-DD
    area = Column(Float)

    complex = relationship("Complex", back_populates="transactions")
    unit_type = relationship("UnitType", back_populates="transactions")


class Watchlist(Base):
    __tablename__ = "watchlist"

    id = Column(Integer, primary_key=True, index=True)
    complex_id = Column(Integer, ForeignKey("complexes.id"), nullable=False)
    unit_type_id = Column(Integer, ForeignKey("unit_types.id"), nullable=True)
    target_price = Column(Integer)
    alert_types = Column(Text, default='[]')   # JSON: ["BELOW_TARGET", ...]
    is_active = Column(Integer, default=1)     # 1=active, 0=inactive (SQLite bool)
    created_at = Column(DateTime, server_default=func.now())

    complex = relationship("Complex", back_populates="watchlist")
    alert_logs = relationship("AlertLog", back_populates="watchlist", cascade="all, delete-orphan")


class AlertLog(Base):
    __tablename__ = "alert_logs"

    id = Column(Integer, primary_key=True, index=True)
    watchlist_id = Column(Integer, ForeignKey("watchlist.id"), nullable=False)
    alert_type = Column(String(30), nullable=False)
    price = Column(Integer)
    sent_at = Column(DateTime, server_default=func.now())
    message = Column(Text)

    watchlist = relationship("Watchlist", back_populates="alert_logs")


class News(Base):
    __tablename__ = "news"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(300), nullable=False)
    url = Column(String(500))
    published_at = Column(DateTime)
    region = Column(String(50))
    sentiment = Column(String(10))  # positive / negative / neutral
    category = Column(String(50))
    impact_score = Column(Float)
    summary = Column(Text)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    complex_id = Column(Integer, ForeignKey("complexes.id"), nullable=False)
    unit_type_id = Column(Integer, ForeignKey("unit_types.id"), nullable=True)
    pred_3m  = Column(Integer)
    pred_3m_low  = Column(Integer)
    pred_3m_high = Column(Integer)
    pred_6m  = Column(Integer)
    pred_6m_low  = Column(Integer)
    pred_6m_high = Column(Integer)
    pred_12m = Column(Integer)
    pred_12m_low  = Column(Integer)
    pred_12m_high = Column(Integer)
    pred_target      = Column(Integer)      # 2027-03 예측가
    pred_target_date = Column(String(10))   # "2027-03-01"
    confidence = Column(String(10))         # 높음/보통/낮음/불가
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    complex = relationship("Complex", back_populates="predictions")


class CollectLog(Base):
    __tablename__ = "collect_logs"

    id = Column(Integer, primary_key=True, index=True)
    dong_code = Column(String(10), nullable=False, index=True)
    collected_at = Column(DateTime, server_default=func.now())
    count = Column(Integer, default=0)
    status = Column(String(10), default="ok")   # ok / error
    error_msg = Column(Text, nullable=True)
    yyyymm = Column(String(6), nullable=True)   # 수집 대상 월 (YYYYMM)
    source = Column(String(20), nullable=True)  # batch / backfill / manual
