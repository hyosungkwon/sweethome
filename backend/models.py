from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


def ensure_schema_migrations(engine) -> None:
    """기존 SQLite DB에 신규 컬럼이 없으면 멱등하게 추가한다."""
    migrations = [
        "ALTER TABLE watchlist ADD COLUMN alert_types TEXT DEFAULT '[]'",
        "ALTER TABLE watchlist ADD COLUMN is_active INTEGER DEFAULT 1",
        "ALTER TABLE predictions ADD COLUMN pred_3m_low INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_3m_high INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_6m_low INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_6m_high INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_12m_low INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_12m_high INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_target INTEGER",
        "ALTER TABLE predictions ADD COLUMN pred_target_date TEXT",
        "ALTER TABLE predictions ADD COLUMN confidence TEXT",
        "ALTER TABLE predictions ADD COLUMN reason TEXT",
        "ALTER TABLE collect_logs ADD COLUMN yyyymm TEXT",
        "ALTER TABLE collect_logs ADD COLUMN source TEXT",
        "ALTER TABLE transactions ADD COLUMN deal_type VARCHAR(20)",
        "ALTER TABLE transactions ADD COLUMN is_canceled INTEGER DEFAULT 0",
        "ALTER TABLE transactions ADD COLUMN cancel_day VARCHAR(20)",
        "ALTER TABLE transactions ADD COLUMN apt_dong VARCHAR(30)",
        "ALTER TABLE transactions ADD COLUMN jibun VARCHAR(30)",
        "ALTER TABLE transactions ADD COLUMN buyer_gbn VARCHAR(20)",
    ]
    with engine.connect() as conn:
        for sql in migrations:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception:
                pass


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
    deal_type = Column(String(20), nullable=True)     # 중개거래 / 직거래
    is_canceled = Column(Integer, default=0, nullable=True)  # 1=해제, 0=정상
    cancel_day = Column(String(20), nullable=True)    # 해제사유발생일
    apt_dong = Column(String(30), nullable=True)      # 아파트 동
    jibun = Column(String(30), nullable=True)         # 지번
    buyer_gbn = Column(String(20), nullable=True)     # 매수자 구분

    complex = relationship("Complex", back_populates="transactions")
    unit_type = relationship("UnitType", back_populates="transactions")


class Rent(Base):
    """국토부 아파트 전월세 실거래 (B-1 전세가율·갭 분석용)."""
    __tablename__ = "rents"

    id = Column(Integer, primary_key=True, index=True)
    complex_id = Column(Integer, ForeignKey("complexes.id"), nullable=False, index=True)
    unit_type_id = Column(Integer, ForeignKey("unit_types.id"), nullable=True, index=True)
    deposit = Column(Integer, nullable=False)        # 보증금 (만원)
    monthly_rent = Column(Integer, default=0)        # 월세 (만원, 0=전세)
    deal_date = Column(String(10), index=True)       # YYYY-MM-DD
    floor = Column(Integer)
    area = Column(Float)
    contract_type = Column(String(20), nullable=True)  # 신규 / 갱신
    is_canceled = Column(Integer, default=0, nullable=True)

    complex = relationship("Complex")
    unit_type = relationship("UnitType")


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
