from __future__ import annotations
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session


REGION_LTV = {
    "41131": {"ltv_no_home": 70, "ltv_1home": 50},   # 수정구
    "41133": {"ltv_no_home": 70, "ltv_1home": 50},   # 중원구
    "41135": {"ltv_no_home": 50, "ltv_1home": 30},   # 분당구 (투기과열)
    "41461": {"ltv_no_home": 70, "ltv_1home": 50},   # 처인구
    "41463": {"ltv_no_home": 70, "ltv_1home": 60},   # 기흥구
    "41465": {"ltv_no_home": 80, "ltv_1home": 70},   # 수지구
}


def _calc_monthly_payment(loan: float, rate: float, years: int) -> float:
    if loan <= 0:
        return 0.0
    r = rate / 100 / 12
    n = years * 12
    if r == 0:
        return loan / n
    factor = (1 + r) ** n
    return loan * r * factor / (factor - 1)


def _calc_max_loan(monthly: float, rate: float, years: int) -> float:
    if monthly <= 0:
        return 0.0
    r = rate / 100 / 12
    n = years * 12
    if r == 0:
        return monthly * n
    factor = (1 + r) ** n
    return monthly * (factor - 1) / (r * factor)


def _get_affordability(
    current_price: int,
    dong_code: str,
    annual_income: int,
    cash: int,
    is_no_home: bool,
    existing_monthly: int,
    interest_rate: float,
    loan_period: int,
) -> str:
    region_code = (dong_code or '')[:5]
    rule = REGION_LTV.get(region_code, {"ltv_no_home": 70, "ltv_1home": 60})
    ltv_pct = rule["ltv_no_home"] if is_no_home else rule["ltv_1home"]
    ltv_limit = current_price * ltv_pct / 100

    monthly_income = annual_income / 12
    max_monthly_new = monthly_income * 0.4 - existing_monthly
    dsr_limit = _calc_max_loan(max_monthly_new, interest_rate, loan_period)

    max_loan = min(ltv_limit, max(0.0, dsr_limit))
    required_cash = current_price - max_loan
    monthly = _calc_monthly_payment(max_loan, interest_rate, loan_period)
    dsr = (monthly + existing_monthly) / monthly_income * 100
    user_cash = cash or 0

    if user_cash >= required_cash and dsr <= 40:
        return 'ok' if dsr <= 37 else 'tight'
    if user_cash >= required_cash * 0.92 and dsr <= 40:
        return 'tight'
    return 'no'


def compute_score(
    db: Session,
    complex_id: int,
    unit_type_id: Optional[int],
    *,
    annual_income: Optional[int] = None,
    cash: Optional[int] = None,
    is_no_home: bool = True,
    existing_monthly: int = 0,
    interest_rate: float = 3.5,
    loan_period: int = 30,
) -> dict:
    from models import Complex, Transaction, News, Prediction, Region

    # Current price & all-time peak (모든 거래 기준)
    q = db.query(Transaction).filter(Transaction.complex_id == complex_id)
    if unit_type_id:
        q = q.filter(Transaction.unit_type_id == unit_type_id)
    all_txs = q.all()

    if not all_txs:
        return _empty("거래 데이터 없음")

    prices_list = [t.price for t in all_txs]
    latest_tx = max(all_txs, key=lambda t: (t.deal_date or '', t.id))
    current_price = latest_tx.price
    max_price = max(prices_list)

    complex_obj = db.query(Complex).filter(Complex.id == complex_id).first()
    dong_code = complex_obj.dong_code if complex_obj else ''
    region_obj = db.query(Region).filter(Region.dong_code == dong_code).first()
    sigungu = region_obj.sigungu if region_obj else None

    # A. 가격 예측 점수 (30점)
    pred_score = 0.0
    pred_pct = None
    confidence = None

    pred = None
    if unit_type_id:
        pred = (
            db.query(Prediction)
            .filter(Prediction.complex_id == complex_id, Prediction.unit_type_id == unit_type_id)
            .first()
        )

    if pred and pred.pred_12m and pred.confidence not in ('불가', None) and current_price:
        confidence = pred.confidence
        pred_pct = (pred.pred_12m - current_price) / current_price * 100
        if pred_pct >= 15:
            pred_score = 30.0
        elif pred_pct >= 10:
            pred_score = 24.0
        elif pred_pct >= 5:
            pred_score = 18.0
        elif pred_pct >= 0:
            pred_score = 10.0

    # B. 호재 뉴스 점수 (20점)
    news_s = 0.0
    if sigungu:
        cutoff = datetime.utcnow() - timedelta(days=30)
        news_items = (
            db.query(News)
            .filter(News.region.contains(sigungu), News.published_at >= cutoff)
            .all()
        )
        net = sum(
            float(n.impact_score or 0) if n.sentiment == '호재'
            else (-float(n.impact_score or 0) if n.sentiment == '악재' else 0.0)
            for n in news_items
        )
        # net 최대 예상치 50 → 20점으로 정규화
        news_s = max(0.0, min(20.0, net / 50.0 * 20.0))

    # C. 전고점 대비 현재가 점수 (20점)
    peak_s = 0.0
    from_peak_pct = None
    if max_price and current_price:
        from_peak_pct = (current_price - max_price) / max_price * 100
        if from_peak_pct <= -20:
            peak_s = 20.0
        elif from_peak_pct <= -10:
            peak_s = 14.0
        elif from_peak_pct <= -5:
            peak_s = 8.0
        elif from_peak_pct <= 0:
            peak_s = 4.0

    # D. 예산 적합도 (15점)
    budget_s = 0.0
    afford = None
    if annual_income and annual_income > 0:
        afford = _get_affordability(
            current_price, dong_code,
            annual_income, cash or 0, is_no_home,
            existing_monthly, interest_rate, loan_period,
        )
        budget_s = 15.0 if afford == 'ok' else 8.0 if afford == 'tight' else 0.0

    # E. 신뢰도 보정
    conf_factor = 0.8 if confidence == '낮음' else 1.0
    total = round((pred_score + news_s + peak_s + budget_s) * conf_factor, 1)

    positives: list[str] = []
    negatives: list[str] = []

    if pred_pct is not None:
        if pred_pct >= 10:
            positives.append(f"12개월 예측 상승률 +{pred_pct:.1f}%로 높음")
        elif pred_pct >= 5:
            positives.append(f"12개월 예측 상승률 +{pred_pct:.1f}%")
        elif pred_pct < 0:
            negatives.append(f"12개월 예측 하락 ({pred_pct:.1f}%)")
        else:
            negatives.append(f"12개월 예측 소폭 상승 ({pred_pct:.1f}%)")
    elif unit_type_id and not pred:
        negatives.append("예측 미실행 — 단지 상세에서 예측 실행 필요")

    if from_peak_pct is not None:
        if from_peak_pct <= -15:
            positives.append(f"전고점 대비 {from_peak_pct:.1f}% 저평가 구간")
        elif from_peak_pct <= -5:
            positives.append(f"전고점 대비 {from_peak_pct:.1f}% 하락 구간")
        elif from_peak_pct > 0:
            negatives.append(f"전고점 초과 ({from_peak_pct:+.1f}%) — 고점 매수 주의")

    if news_s >= 12:
        positives.append("최근 30일 지역 호재 뉴스 다수")
    elif news_s >= 5:
        positives.append("최근 30일 지역 호재 뉴스 우세")
    elif sigungu:
        negatives.append("최근 30일 지역 악재 뉴스 우세 또는 데이터 없음")

    if afford == 'ok':
        positives.append("재무 프로필 기준 여유 있게 매수 가능")
    elif afford == 'tight':
        negatives.append("재무 프로필 기준 빠듯하게 매수 가능 (리스크 주의)")
    elif afford == 'no':
        negatives.append("현재 재무 프로필로 매수 불가")

    if confidence == '낮음':
        negatives.append("예측 신뢰도 낮음 — 점수 20% 하향 적용")
    elif confidence == '보통':
        negatives.append("예측 신뢰도 보통 수준")

    verdict = "매수 적극 검토" if total >= 80 else "조건부 검토" if total >= 60 else "관망 권장"

    return {
        "total": total,
        "prediction_score": pred_score,
        "news_score": round(news_s, 1),
        "peak_score": peak_s,
        "budget_score": budget_s,
        "confidence_factor": conf_factor,
        "prediction_pct": round(pred_pct, 1) if pred_pct is not None else None,
        "from_peak_pct": round(from_peak_pct, 1) if from_peak_pct is not None else None,
        "affordability": afford,
        "positives": positives,
        "negatives": negatives,
        "verdict": verdict,
    }


def _empty(reason: str) -> dict:
    return {
        "total": 0.0,
        "prediction_score": 0.0, "news_score": 0.0, "peak_score": 0.0, "budget_score": 0.0,
        "confidence_factor": 1.0,
        "prediction_pct": None, "from_peak_pct": None, "affordability": None,
        "positives": [], "negatives": [reason], "verdict": "관망 권장",
    }
