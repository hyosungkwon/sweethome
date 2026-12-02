from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Prediction, Complex

router = APIRouter()


def _pred_to_dict(pred: Prediction) -> dict:
    return {
        "id":              pred.id,
        "confidence":      pred.confidence,
        "reason":          pred.reason,
        "pred_3m":         pred.pred_3m,
        "pred_3m_low":     pred.pred_3m_low,
        "pred_3m_high":    pred.pred_3m_high,
        "pred_6m":         pred.pred_6m,
        "pred_6m_low":     pred.pred_6m_low,
        "pred_6m_high":    pred.pred_6m_high,
        "pred_12m":        pred.pred_12m,
        "pred_12m_low":    pred.pred_12m_low,
        "pred_12m_high":   pred.pred_12m_high,
        "pred_target":     pred.pred_target,
        "pred_target_date":pred.pred_target_date,
        "created_at":      pred.created_at.isoformat() if pred.created_at else None,
    }


@router.get("/prediction/{complex_id}/{unit_type_id}")
def get_prediction(complex_id: int, unit_type_id: int, db: Session = Depends(get_db)):
    pred = (
        db.query(Prediction)
        .filter(Prediction.complex_id == complex_id, Prediction.unit_type_id == unit_type_id)
        .first()
    )
    if not pred:
        return {"confidence": "미실행", "reason": "아직 예측이 실행되지 않았습니다."}
    return _pred_to_dict(pred)


@router.post("/prediction/run/{complex_id}/{unit_type_id}")
async def run_prediction(complex_id: int, unit_type_id: int, db: Session = Depends(get_db)):
    if not db.query(Complex).filter(Complex.id == complex_id).first():
        raise HTTPException(status_code=404, detail="단지를 찾을 수 없습니다.")

    from services.predictor import predict, save_prediction
    result = predict(db, complex_id, unit_type_id)
    save_prediction(db, complex_id, unit_type_id, result)

    return {
        "confidence": result.get("confidence"),
        "reason":     result.get("reason"),
        "pred_12m":   result.get("pred_12m"),
        "message":    f"예측 완료 (신뢰도: {result.get('confidence')})",
    }
