"""경량 시계열 가격 예측 모델 (CI / 스냅샷 배치용, 외부 바이너리 불필요).

알고리즘:
1. 유효 거래(해제 건 제외)를 월(YYYY-MM)별로 묶어 월별 중위 거래가 산출
2. 최소 12건 이상 & 3개 월 이상일 때 선형회귀 추세(OLS) + 12개월 계절지수(shrinkage 적용) 계산
3. 잔차 표준편차 기반 80% 신뢰구간 (z = 1.28 * std * sqrt(1 + h/12))
4. 신뢰도 등급(36개월 수집 기준):
   - 높음: 30개월 이상
   - 보통: 18~29개월
   - 낮음: 12~17개월 (또는 12건 이상 12개월 미만)
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime
from statistics import median
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from models import Prediction, Transaction

PRED_MIN_TX_COUNT = 12
PRED_CONF_HIGH_MONTHS = 30
PRED_CONF_MID_MONTHS = 18


def _add_months_first_day(d: date, months: int) -> date:
    m = d.month - 1 + months
    return d.replace(year=d.year + m // 12, month=m % 12 + 1, day=1)


def confidence_for_months(n_months: int) -> str:
    if n_months >= PRED_CONF_HIGH_MONTHS:
        return "높음"
    if n_months >= PRED_CONF_MID_MONTHS:
        return "보통"
    return "낮음"


def predict_light(
    db: Session,
    complex_id: int,
    unit_type_id: int,
    ref_today: date | None = None,
) -> dict:
    """월별 중위가 선형회귀 + 계절지수 기반 3/6/12개월 가격 예측."""
    txs = (
        db.query(Transaction.deal_date, Transaction.price)
        .filter(
            Transaction.complex_id == complex_id,
            Transaction.unit_type_id == unit_type_id,
            Transaction.deal_date.isnot(None),
            or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None)),
        )
        .all()
    )

    if len(txs) < PRED_MIN_TX_COUNT:
        return {
            "confidence": "불가",
            "reason": f"데이터 부족 ({len(txs)}건, 최소 {PRED_MIN_TX_COUNT}건 필요)",
        }

    monthly_prices: dict[str, list[int]] = defaultdict(list)
    for deal_date, price in txs:
        if deal_date and len(deal_date) >= 7 and price and price > 0:
            monthly_prices[deal_date[:7]].append(price)

    months = sorted(monthly_prices.keys())
    n = len(months)
    if n < 3:
        return {
            "confidence": "불가",
            "reason": f"월별 시계열 부족 ({n}개월, 최소 3개월 필요)",
        }

    ys = [float(median(monthly_prices[ym])) for ym in months]
    cal_months = [int(ym[5:7]) for ym in months]

    # 1) OLS 선형추세
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    slope = (num / den) if den else 0.0
    intercept = my - slope * mx

    # 과도한 급기울기 완화 (월 ±3.5% 상한)
    max_monthly_slope = my * 0.035
    if abs(slope) > max_monthly_slope:
        slope = math.copysign(max_monthly_slope, slope)
        intercept = my - slope * mx

    trend = [intercept + slope * i for i in xs]

    # 2) 12개월 계절지수 (추세 대비 상대 편차, 표본 적을수록 0으로 수축)
    cal_devs: dict[int, list[float]] = defaultdict(list)
    for i, m_num in enumerate(cal_months):
        if trend[i] > 0:
            cal_devs[m_num].append((ys[i] - trend[i]) / trend[i])

    seasonal_idx: dict[int, float] = {}
    for m_num in range(1, 13):
        devs = cal_devs.get(m_num)
        if not devs:
            seasonal_idx[m_num] = 0.0
        else:
            raw_avg = sum(devs) / len(devs)
            # shrinkage: 1개 표본 25%, 2개 40%, 3개 50% (최대 ±4% 클램프)
            weight = len(devs) / (len(devs) + 3.0)
            seasonal_idx[m_num] = max(-0.04, min(0.04, raw_avg * weight))

    # 3) 잔차 표준편차 → 80% 신뢰구간
    residuals = [
        ys[i] - trend[i] * (1.0 + seasonal_idx[cal_months[i]])
        for i in range(n)
    ]
    dof = max(1, n - 2)
    std = math.sqrt(sum(r * r for r in residuals) / dof)
    if std <= 0:
        std = my * 0.04

    today = ref_today or date.today()
    last_cal_month = cal_months[-1]

    def _at(horizon_months: int) -> dict:
        target_cal = ((last_cal_month - 1 + horizon_months) % 12) + 1
        base_val = intercept + slope * (n - 1 + horizon_months)
        # 장기 예측 시 추세 발산 방지 (하한 30% of mean)
        mid = max(int(my * 0.3), int(round(base_val * (1.0 + seasonal_idx[target_cal]))))
        band = int(round(std * math.sqrt(1.0 + horizon_months / 12.0) * 1.28))
        return {
            "mid": mid,
            "low": max(0, mid - band),
            "high": mid + band,
            "date": _add_months_first_day(today, horizon_months).strftime("%Y-%m-%d"),
        }

    p3 = _at(3)
    p6 = _at(6)
    p12 = _at(12)
    confidence = confidence_for_months(n)

    return {
        "confidence": confidence,
        "reason": f"월별 중위가 선형추세+계절지수 모델 ({len(txs)}건 · {n}개월 기준)",
        "pred_3m": p3["mid"],
        "pred_3m_low": p3["low"],
        "pred_3m_high": p3["high"],
        "pred_6m": p6["mid"],
        "pred_6m_low": p6["low"],
        "pred_6m_high": p6["high"],
        "pred_12m": p12["mid"],
        "pred_12m_low": p12["low"],
        "pred_12m_high": p12["high"],
        "pred_target": p12["mid"],
        "pred_target_date": p12["date"],
    }


def upsert_prediction(db: Session, complex_id: int, unit_type_id: int, result: dict) -> Prediction:
    existing = (
        db.query(Prediction)
        .filter(Prediction.complex_id == complex_id, Prediction.unit_type_id == unit_type_id)
        .first()
    )
    now = datetime.utcnow()
    fields = {
        k: result.get(k)
        for k in (
            "confidence", "reason",
            "pred_3m", "pred_3m_low", "pred_3m_high",
            "pred_6m", "pred_6m_low", "pred_6m_high",
            "pred_12m", "pred_12m_low", "pred_12m_high",
            "pred_target", "pred_target_date",
        )
    }
    fields["complex_id"] = complex_id
    fields["unit_type_id"] = unit_type_id
    fields["created_at"] = now

    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        return existing
    pred = Prediction(**fields)
    db.add(pred)
    return pred


def _load_watch_target_complex_ids() -> set[int]:
    """루트 watch_targets.json에 등록된 관심 단지 ID 목록 로드."""
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "watch_targets.json"
    if not path.exists():
        return set()
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
        return {int(x["complex_id"]) for x in items if x.get("complex_id")}
    except Exception:
        return set()


def run_light_prediction_batch(
    db: Session,
    top_n: int = 0,
    use_prophet: bool = False,
    priority_complex_ids: tuple[int, ...] = (1040, 17, 33, 37, 96, 36),
    extra_priority_ids: tuple[int, ...] | set[int] | None = None,
) -> int:
    """자격 조합(유효 거래 12건+ · 3개월+)에 대해 일괄 예측을 생성·갱신하고 옛 예측을 정리한다.

    - top_n == 0 (기본): 전체 자격 조합 100% 생성
    - top_n > 0: 우선 단지(기흥역세권 6단지 + watch_targets.json + extra_priority_ids)를
      상한과 무관하게 먼저 모두 포함하고, 나머지를 거래량 순으로 top_n개까지 추가
    - top_n < 0: 실행 건너뜀
    """
    if top_n < 0:
        return 0

    eligible_rows = (
        db.query(
            Transaction.complex_id,
            Transaction.unit_type_id,
            func.count().label("cnt"),
            func.count(func.distinct(func.substr(Transaction.deal_date, 1, 7))).label("n_months"),
        )
        .filter(
            Transaction.unit_type_id.isnot(None),
            Transaction.deal_date.isnot(None),
            or_(Transaction.is_canceled == 0, Transaction.is_canceled.is_(None)),
        )
        .group_by(Transaction.complex_id, Transaction.unit_type_id)
        .having(
            func.count() >= PRED_MIN_TX_COUNT,
            func.count(func.distinct(func.substr(Transaction.deal_date, 1, 7))) >= 3,
        )
        .order_by(func.count().desc())
        .all()
    )

    selected: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()

    # 1) 우선 포함 (상한 top_n과 분리하여 100% 보장)
    priority_set = set(priority_complex_ids) | _load_watch_target_complex_ids()
    if extra_priority_ids:
        priority_set |= {int(x) for x in extra_priority_ids}

    for cid, utid, _, _ in eligible_rows:
        if cid in priority_set and (cid, utid) not in seen:
            selected.append((cid, utid))
            seen.add((cid, utid))

    # 2) 나머지 자격 조합 (top_n == 0이면 전체, top_n > 0이면 추가 상한 적용)
    extra_added = 0
    for cid, utid, _, _ in eligible_rows:
        if (cid, utid) in seen:
            continue
        if top_n > 0 and extra_added >= top_n:
            break
        selected.append((cid, utid))
        seen.add((cid, utid))
        extra_added += 1

    generated_keys: set[tuple[int, int]] = set()
    created = 0
    for cid, utid in selected:
        if use_prophet:
            from services.predictor import predict as prophet_predict
            res = prophet_predict(db, cid, utid)
            if res.get("confidence") == "불가":
                res = predict_light(db, cid, utid)
        else:
            res = predict_light(db, cid, utid)

        if res.get("confidence") != "불가":
            upsert_prediction(db, cid, utid, res)
            generated_keys.add((cid, utid))
            created += 1

    # 3) 옛 예측(이번 배치 대상 외) 및 '불가' 예측 정리 (A-2 #6: stale 누적 0건 보장)
    stale_ids = [
        p.id
        for p in db.query(Prediction.id, Prediction.complex_id, Prediction.unit_type_id, Prediction.confidence).all()
        if p.confidence == "불가" or (p.complex_id, p.unit_type_id) not in generated_keys
    ]
    if stale_ids:
        for i in range(0, len(stale_ids), 500):
            db.query(Prediction).filter(Prediction.id.in_(stale_ids[i:i + 500])).delete(synchronize_session=False)

    db.commit()
    print(
        f"[PredictBatch] 완료 — 자격 {len(eligible_rows)}건 중 대상 {len(selected)}건 → "
        f"{created}건 생성/갱신, 옛 예측 {len(stale_ids)}건 정리 (use_prophet={use_prophet})"
    )
    return created
