from __future__ import annotations
from collections import defaultdict
from datetime import date, datetime
from sqlalchemy.orm import Session
from models import Complex, Transaction, News, Prediction, Region

# Python 3.14에서 subprocess 텍스트 모드 기본 인코딩이 UTF-8로 변경됐다.
# cmdstanpy는 초기화 시 `where.exe tbb.dll`을 포함한 여러 subprocess를
# universal_newlines=True로 실행하는데, 한국어 Windows(CP949) 출력과
# 충돌해 UnicodeDecodeError가 발생한다.
# → `_load_stan_backend`가 예외를 삼켜 stan_backend가 설정되지 않고
#   AttributeError('Prophet' has no attribute 'stan_backend')로 이어진다.
# errors='replace'를 주입해 디코딩 실패를 크래시 없이 처리한다.
import subprocess as _sp, os as _os, tempfile as _tempfile

_orig_popen = _sp.Popen.__init__

def _popen_utf8_safe(self, *args, **kwargs):
    if (kwargs.get('universal_newlines') or kwargs.get('text')) \
            and 'encoding' not in kwargs and 'errors' not in kwargs:
        kwargs['errors'] = 'replace'
    _orig_popen(self, *args, **kwargs)

_sp.Popen.__init__ = _popen_utf8_safe

# cmdstan CSV 헤더에 TEMP 경로가 기록되므로 한글 없는 경로로도 우회
_safe_tmp = r'C:\Temp\sweethome'
_os.makedirs(_safe_tmp, exist_ok=True)
_os.environ['TEMP'] = _safe_tmp
_os.environ['TMP']  = _safe_tmp
_tempfile.tempdir   = _safe_tmp


def _add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    return d.replace(year=d.year + m // 12, month=m % 12 + 1, day=1)


def _get_monthly_df(db: Session, complex_id: int, unit_type_id: int):
    """실거래 + 뉴스 점수를 월별로 집계해 pandas DataFrame 반환. 데이터 부족 시 None."""
    import pandas as pd

    txs = (
        db.query(Transaction)
        .filter(
            Transaction.complex_id == complex_id,
            Transaction.unit_type_id == unit_type_id,
            Transaction.deal_date.isnot(None),
        )
        .all()
    )

    if len(txs) < 12:
        return None, len(txs)

    monthly_prices: dict[str, list[int]] = defaultdict(list)
    for tx in txs:
        ym = tx.deal_date[:7]
        monthly_prices[ym].append(tx.price)

    rows = []
    for ym in sorted(monthly_prices):
        prices = monthly_prices[ym]
        rows.append({
            "ds": pd.Timestamp(ym + "-01"),
            "y": float(sum(prices) / len(prices)),
            "monthly_deal_count": float(len(prices)),
        })

    df = pd.DataFrame(rows)

    # 뉴스 점수 (단지 소속 구 기준)
    dong_code = db.query(Complex.dong_code).filter(Complex.id == complex_id).scalar()
    region_obj = db.query(Region).filter(Region.dong_code == dong_code).first()
    df["news_score"] = 0.0

    if region_obj:
        news_items = (
            db.query(News)
            .filter(News.region.contains(region_obj.sigungu), News.published_at.isnot(None))
            .all()
        )
        news_monthly: dict[str, float] = defaultdict(float)
        for n in news_items:
            ym = n.published_at.strftime("%Y-%m")
            sc = float(n.impact_score or 0)
            news_monthly[ym] += sc if n.sentiment == "호재" else (-sc if n.sentiment == "악재" else 0)

        for i, row in df.iterrows():
            ym = row["ds"].strftime("%Y-%m")
            df.at[i, "news_score"] = news_monthly.get(ym, 0.0)

    return df, len(txs)


def predict(db: Session, complex_id: int, unit_type_id: int, target_date: str | None = None) -> dict:
    import pandas as pd

    df, tx_count = _get_monthly_df(db, complex_id, unit_type_id)

    if df is None:
        return {"confidence": "불가", "reason": f"데이터 부족 ({tx_count}건, 최소 12건 필요)"}

    n = len(df)
    confidence = "높음" if n >= 49 else "보통" if n >= 25 else "낮음"

    try:
        from prophet import Prophet

        model = Prophet(
            yearly_seasonality=True,
            weekly_seasonality=False,
            daily_seasonality=False,
            changepoint_prior_scale=0.1,
            interval_width=0.8,
        )
        model.add_regressor("monthly_deal_count")
        model.add_regressor("news_score")
        model.fit(df)

        future = model.make_future_dataframe(periods=18, freq="MS")
        future["monthly_deal_count"] = df["monthly_deal_count"].mean()
        future["news_score"] = 0.0
        forecast = model.predict(future)

        today = date.today()

        def _at(months: int) -> dict:
            target_ts = pd.Timestamp(_add_months(today, months))
            row = forecast[forecast["ds"] >= target_ts].iloc[0]
            return {
                "mid":  max(0, int(row["yhat"])),
                "low":  max(0, int(row["yhat_lower"])),
                "high": max(0, int(row["yhat_upper"])),
                "date": row["ds"].strftime("%Y-%m-%d"),
            }

        p3, p6, p12 = _at(3), _at(6), _at(12)

        tgt_ts = pd.Timestamp(target_date) if target_date else pd.Timestamp(_add_months(today, 12))
        row_tgt = forecast[forecast["ds"] >= tgt_ts]
        pred_target      = max(0, int(row_tgt.iloc[0]["yhat"])) if not row_tgt.empty else p12["mid"]
        pred_target_date = row_tgt.iloc[0]["ds"].strftime("%Y-%m-%d") if not row_tgt.empty else p12["date"]

        return {
            "confidence": confidence, "reason": None,
            "pred_3m":    p3["mid"],  "pred_3m_low":   p3["low"],  "pred_3m_high":   p3["high"],
            "pred_6m":    p6["mid"],  "pred_6m_low":   p6["low"],  "pred_6m_high":   p6["high"],
            "pred_12m":   p12["mid"], "pred_12m_low":  p12["low"], "pred_12m_high":  p12["high"],
            "pred_target": pred_target, "pred_target_date": pred_target_date,
        }

    except Exception as e:
        return {"confidence": "불가", "reason": f"예측 오류: {str(e)[:200]}"}


def save_prediction(db: Session, complex_id: int, unit_type_id: int, result: dict) -> Prediction:
    existing = (
        db.query(Prediction)
        .filter(Prediction.complex_id == complex_id, Prediction.unit_type_id == unit_type_id)
        .first()
    )

    fields = {k: result.get(k) for k in (
        "confidence", "reason",
        "pred_3m", "pred_3m_low", "pred_3m_high",
        "pred_6m", "pred_6m_low", "pred_6m_high",
        "pred_12m", "pred_12m_low", "pred_12m_high",
        "pred_target", "pred_target_date",
    )}
    fields["complex_id"]   = complex_id
    fields["unit_type_id"] = unit_type_id

    if existing:
        for k, v in fields.items():
            setattr(existing, k, v)
        pred = existing
    else:
        pred = Prediction(**fields)
        db.add(pred)

    db.commit()
    return pred
