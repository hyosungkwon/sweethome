"""종합 투자 점수 엔진(100점 체계) 단위 테스트 (Phase 12-4 / A-7)."""
from __future__ import annotations

import os
import sys
from datetime import datetime

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, Complex, News, Prediction, Region, Transaction, UnitType
from services.scorer import compute_score


def test_scorer_100pt_and_canceled_exclusion():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    try:
        db.add(Region(sido="경기도", sigungu="기흥구", dong="구갈동", dong_code="4146310200"))
        c = Complex(id=1, name="테스트단지", dong_code="4146310200", build_year=2018)
        db.add(c)
        ut = UnitType(id=1, complex_id=1, area_type="84", exclusive_area=84.9)
        db.add(ut)
        db.flush()

        # 전고점 120,000, 현재가 96,000 (-20% -> C항목 25점), 해제된 150,000 건은 제외되어야 함
        db.add(Transaction(complex_id=1, unit_type_id=1, price=150000, floor=20, deal_date="2026-10-01", area=84.9, is_canceled=1))
        db.add(Transaction(complex_id=1, unit_type_id=1, price=120000, floor=15, deal_date="2026-09-01", area=84.9, is_canceled=0))
        db.add(Transaction(complex_id=1, unit_type_id=1, price=96000, floor=10, deal_date="2026-11-20", area=84.9, is_canceled=0))

        # 예측 +15% 이상 -> A항목 35점
        db.add(Prediction(complex_id=1, unit_type_id=1, pred_12m=112000, confidence="높음"))

        # 호재 뉴스 net >= 50 -> B항목 20점
        for i in range(13):
            db.add(News(title=f"기흥 호재 {i}", region="용인시 기흥구", sentiment="호재", impact_score=4.0, published_at=datetime.utcnow()))
        db.commit()

        # 기흥구 LTV 40%: 96,000 -> max_loan 38,400, required_cash 57,600
        # cash 60,000, income 20,000 -> ok -> D항목 20점 => 총점 100점!
        res_ok = compute_score(db, 1, 1, annual_income=20000, cash=60000, is_no_home=True, interest_rate=5.1, loan_period=30)
        assert res_ok["prediction_score"] == 35.0
        assert res_ok["news_score"] == 20.0
        assert res_ok["peak_score"] == 25.0
        assert res_ok["budget_score"] == 20.0
        assert res_ok["total"] == 100.0
        assert res_ok["verdict"] == "매수 적극 검토"

        # cash 45,000 (< 57,600 * 0.92 = 52,992) -> no -> D항목 0점 => 총점 80점
        res_no = compute_score(db, 1, 1, annual_income=20000, cash=45000, is_no_home=True, interest_rate=5.1, loan_period=30)
        assert res_no["affordability"] == "no"
        assert res_no["budget_score"] == 0.0
        assert res_no["total"] == 80.0
    finally:
        db.close()


if __name__ == "__main__":
    test_scorer_100pt_and_canceled_exclusion()
    print("PASS: test_scorer_100pt_and_canceled_exclusion")
    print("ALL 1 SCORER TESTS PASSED")
