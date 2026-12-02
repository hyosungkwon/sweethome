from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from datetime import datetime, timedelta
from database import get_db
from models import News, Complex, Region
from schemas import NewsOut

router = APIRouter()


@router.get("/news", response_model=List[NewsOut])
def get_news(
    region: Optional[str] = Query(None),
    sentiment: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(News)
    if region and region != "전체":
        q = q.filter(News.region.contains(region))
    if sentiment and sentiment != "전체":
        q = q.filter(News.sentiment == sentiment)
    items = (
        q.order_by(desc(News.published_at), desc(News.impact_score))
        .limit(limit)
        .all()
    )
    return [NewsOut.model_validate(n) for n in items]


@router.get("/news/region-summary")
def get_region_summary(db: Session = Depends(get_db)):
    cutoff = datetime.utcnow() - timedelta(days=7)
    rows = (
        db.query(News.region, News.sentiment, func.count(News.id).label("cnt"))
        .filter(News.published_at >= cutoff, News.region.isnot(None))
        .group_by(News.region, News.sentiment)
        .all()
    )

    summary: dict[str, dict] = {}
    for region, sentiment, cnt in rows:
        if region not in summary:
            summary[region] = {"region": region, "positive": 0, "negative": 0, "neutral": 0}
        if sentiment == "호재":
            summary[region]["positive"] += cnt
        elif sentiment == "악재":
            summary[region]["negative"] += cnt
        else:
            summary[region]["neutral"] += cnt

    return sorted(summary.values(), key=lambda x: x["positive"] + x["negative"], reverse=True)


@router.get("/news/complex/{complex_id}", response_model=List[NewsOut])
def get_news_by_complex(complex_id: int, limit: int = 5, db: Session = Depends(get_db)):
    complex_obj = db.query(Complex).filter(Complex.id == complex_id).first()
    if not complex_obj:
        return []
    region_obj = db.query(Region).filter(Region.dong_code == complex_obj.dong_code).first()
    if not region_obj:
        return []

    sigungu = region_obj.sigungu  # 분당구, 수지구, ...
    items = (
        db.query(News)
        .filter(News.region.contains(sigungu))
        .order_by(desc(News.published_at))
        .limit(limit)
        .all()
    )
    return [NewsOut.model_validate(n) for n in items]


@router.post("/news/collect")
async def trigger_collect(db: Session = Depends(get_db)):
    """수동 뉴스 수집 트리거."""
    from services.news_collector import collect_news
    count = await collect_news(db)
    return {"collected": count, "message": f"뉴스 {count}건 신규 수집"}
