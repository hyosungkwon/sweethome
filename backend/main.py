from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from sqlalchemy import text
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from database import engine, SessionLocal
from models import Base, Region
from routers import regions, prices, watchlist, simulator, news as news_router, predictions as pred_router, recommend as rec_router, test_api, admin as admin_router, district_compare as district_router, compare as compare_router
from services.molit import collect_all_dongs

load_dotenv()

app = FastAPI(title="SweetHome API", version="1.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(regions.router, prefix="/api")
app.include_router(prices.router, prefix="/api")
app.include_router(watchlist.router, prefix="/api")
app.include_router(simulator.router, prefix="/api")
app.include_router(news_router.router, prefix="/api")
app.include_router(pred_router.router, prefix="/api")
app.include_router(rec_router.router, prefix="/api")
app.include_router(test_api.router, prefix="/api")
app.include_router(admin_router.router, prefix="/api")
app.include_router(district_router.router, prefix="/api")
app.include_router(compare_router.router, prefix="/api")

scheduler = AsyncIOScheduler(timezone="Asia/Seoul")


SEED_REGIONS = [
    # 성남시 분당구
    ("경기도", "분당구", "구미동",     "4113510200"),
    ("경기도", "분당구", "금곡동",     "4113510300"),
    ("경기도", "분당구", "대장동",     "4113510400"),
    ("경기도", "분당구", "동원동",     "4113510500"),
    ("경기도", "분당구", "분당동",     "4113510600"),
    ("경기도", "분당구", "서현동",     "4113510700"),
    ("경기도", "분당구", "수내동",     "4113510800"),
    ("경기도", "분당구", "야탑동",     "4113510900"),
    ("경기도", "분당구", "정자동",     "4113511000"),
    ("경기도", "분당구", "판교동",     "4113511100"),
    ("경기도", "분당구", "백현동",     "4113511200"),
    ("경기도", "분당구", "삼평동",     "4113511300"),
    ("경기도", "분당구", "운중동",     "4113511400"),
    ("경기도", "분당구", "하산운동",   "4113511500"),
    ("경기도", "분당구", "궁내동",     "4113511600"),
    ("경기도", "분당구", "석운동",     "4113511700"),
    ("경기도", "분당구", "이매동",     "4113511800"),
    # 성남시 수정구
    ("경기도", "수정구", "고등동",     "4113110100"),
    ("경기도", "수정구", "금토동",     "4113110200"),
    ("경기도", "수정구", "단대동",     "4113110300"),
    ("경기도", "수정구", "복정동",     "4113110400"),
    ("경기도", "수정구", "산성동",     "4113110500"),
    ("경기도", "수정구", "상적동",     "4113110600"),
    ("경기도", "수정구", "설상동",     "4113110700"),
    ("경기도", "수정구", "수진동",     "4113110800"),
    ("경기도", "수정구", "심곡동",     "4113110900"),
    ("경기도", "수정구", "양지동",     "4113111000"),
    ("경기도", "수정구", "오야동",     "4113111100"),
    ("경기도", "수정구", "은행동",     "4113111200"),
    ("경기도", "수정구", "태평동",     "4113111300"),
    ("경기도", "수정구", "창곡동",     "4113111400"),
    ("경기도", "수정구", "시흥동",     "4113111500"),
    # 성남시 중원구
    ("경기도", "중원구", "갈현동",     "4113310100"),
    ("경기도", "중원구", "금광동",     "4113310200"),
    ("경기도", "중원구", "도촌동",     "4113310300"),
    ("경기도", "중원구", "상대원동",   "4113310400"),
    ("경기도", "중원구", "성남동",     "4113310500"),
    ("경기도", "중원구", "여수동",     "4113310600"),
    ("경기도", "중원구", "은행동",     "4113310700"),
    ("경기도", "중원구", "하대원동",   "4113310800"),
    ("경기도", "중원구", "중앙동",     "4113310900"),
    # 용인시 수지구
    ("경기도", "수지구", "고기동",     "4146510100"),
    ("경기도", "수지구", "동천동",     "4146510200"),
    ("경기도", "수지구", "상현동",     "4146510300"),
    ("경기도", "수지구", "성복동",     "4146510400"),
    ("경기도", "수지구", "신봉동",     "4146510500"),
    ("경기도", "수지구", "죽전동",     "4146510600"),
    ("경기도", "수지구", "풍덕천동",   "4146510700"),
    ("경기도", "수지구", "하지석동",   "4146510800"),
    # 용인시 기흥구
    ("경기도", "기흥구", "공세동",     "4146310100"),
    ("경기도", "기흥구", "구갈동",     "4146310200"),
    ("경기도", "기흥구", "기흥동",     "4146310300"),
    ("경기도", "기흥구", "농서동",     "4146310400"),
    ("경기도", "기흥구", "동백동",     "4146310500"),
    ("경기도", "기흥구", "마북동",     "4146310600"),
    ("경기도", "기흥구", "보라동",     "4146310700"),
    ("경기도", "기흥구", "상갈동",     "4146310800"),
    ("경기도", "기흥구", "서천동",     "4146310900"),
    ("경기도", "기흥구", "신갈동",     "4146311000"),
    ("경기도", "기흥구", "언남동",     "4146311100"),
    ("경기도", "기흥구", "영덕동",     "4146311200"),
    ("경기도", "기흥구", "지곡동",     "4146311300"),
    ("경기도", "기흥구", "청덕동",     "4146311400"),
    ("경기도", "기흥구", "하갈동",     "4146311500"),
    ("경기도", "기흥구", "흥덕동",     "4146311600"),
    # 용인시 처인구 (LAWD_CD: 41461)
    ("경기도", "처인구", "김량장동",   "4146110100"),
    ("경기도", "처인구", "남동",       "4146110200"),
    ("경기도", "처인구", "역북동",     "4146110300"),
    ("경기도", "처인구", "삼가동",     "4146110400"),
    ("경기도", "처인구", "유방동",     "4146110500"),
    ("경기도", "처인구", "고림동",     "4146110600"),
    ("경기도", "처인구", "마평동",     "4146110700"),
    ("경기도", "처인구", "포곡읍",     "4146125000"),
    ("경기도", "처인구", "모현읍",     "4146125300"),
    ("경기도", "처인구", "이동읍",     "4146125600"),
    ("경기도", "처인구", "남사읍",     "4146125900"),
    ("경기도", "처인구", "원삼면",     "4146131000"),
    ("경기도", "처인구", "백암면",     "4146132000"),
    ("경기도", "처인구", "양지면",     "4146133000"),
]


async def _daily_job():
    await collect_all_dongs()
    try:
        from services.telegram import check_and_notify_all
        await check_and_notify_all()
    except Exception as e:
        print(f"[Alert] 알림 체크 오류: {e}")


async def _prediction_batch():
    from database import SessionLocal
    from services.predictor import predict, save_prediction
    from sqlalchemy import func as sqlfunc

    db = SessionLocal()
    try:
        from models import Watchlist, UnitType, Transaction

        # 즐겨찾기 단지 우선
        wl_pairs = {
            (w.complex_id, w.unit_type_id)
            for w in db.query(Watchlist).filter(Watchlist.is_active == 1).all()
            if w.unit_type_id
        }

        # 거래 12건 이상인 모든 unit_type 추가
        eligible = (
            db.query(Transaction.complex_id, Transaction.unit_type_id)
            .filter(Transaction.unit_type_id.isnot(None))
            .group_by(Transaction.complex_id, Transaction.unit_type_id)
            .having(sqlfunc.count() >= 12)
            .all()
        )
        all_pairs = wl_pairs | {(r.complex_id, r.unit_type_id) for r in eligible}
        print(f"[Pred Batch] {len(all_pairs)}개 단지-평형 예측 시작")

        for cid, utid in all_pairs:
            try:
                result = predict(db, cid, utid)
                save_prediction(db, cid, utid, result)
            except Exception as e:
                print(f"[Pred Batch] {cid}/{utid} 오류: {e}")
        print("[Pred Batch] 완료")
    finally:
        db.close()


async def _news_job():
    from database import SessionLocal
    from services.news_collector import collect_news
    db = SessionLocal()
    try:
        count = await collect_news(db)
        print(f"[News Batch] 완료: {count}건")
        if count > 0:
            from models import News as NewsModel
            from sqlalchemy import desc
            from services.telegram import send_news_alert
            cutoff = datetime.utcnow() - timedelta(hours=24)
            high_impact = (
                db.query(NewsModel)
                .filter(NewsModel.impact_score >= 7, NewsModel.published_at >= cutoff)
                .order_by(desc(NewsModel.impact_score))
                .limit(5)
                .all()
            )
            for item in high_impact:
                await send_news_alert(item)
    finally:
        db.close()


async def _weekly_report():
    from database import SessionLocal
    from services.scorer import compute_score
    from services.telegram import send_telegram
    from models import Watchlist, Complex, UnitType, Transaction, News

    db = SessionLocal()
    try:
        items = db.query(Watchlist).filter(Watchlist.is_active == 1).all()
        scored = []
        for item in items:
            complex_obj = db.query(Complex).filter(Complex.id == item.complex_id).first()
            if not complex_obj:
                continue
            unit_label = ''
            if item.unit_type_id:
                ut = db.query(UnitType).filter(UnitType.id == item.unit_type_id).first()
                unit_label = f" {ut.area_type}" if ut else ''
            q = db.query(Transaction).filter(Transaction.complex_id == item.complex_id)
            if item.unit_type_id:
                q = q.filter(Transaction.unit_type_id == item.unit_type_id)
            latest = q.order_by(Transaction.deal_date.desc(), Transaction.id.desc()).first()
            score = compute_score(db, item.complex_id, item.unit_type_id)
            scored.append({
                'name': complex_obj.name + unit_label,
                'score': score['total'],
                'prediction_pct': score['prediction_pct'],
                'current_price': latest.price if latest else None,
                'target_price': item.target_price,
            })

        if not scored:
            return

        scored.sort(key=lambda x: x['score'], reverse=True)
        top3 = scored[:3]
        target_near = [
            s for s in scored
            if s['current_price'] and s['target_price']
            and s['current_price'] > s['target_price']
            and (s['current_price'] - s['target_price']) / s['target_price'] <= 0.05
        ]
        cutoff = datetime.utcnow() - timedelta(days=7)
        top_news = (
            db.query(News)
            .filter(News.sentiment == '호재', News.impact_score >= 7, News.published_at >= cutoff)
            .order_by(News.impact_score.desc())
            .limit(3)
            .all()
        )

        lines = ['📊 <b>주간 부동산 리포트</b>', '━━━━━━━━━━━━━━━']
        if top3:
            lines.append('\n🏆 <b>관심 단지 TOP 3</b>')
            for i, s in enumerate(top3):
                pct_str = ''
                if s['prediction_pct'] is not None:
                    sign = '+' if s['prediction_pct'] >= 0 else ''
                    pct_str = f" | 예측: {sign}{s['prediction_pct']:.1f}%"
                lines.append(f"{i+1}위. {s['name']}\n     점수: {s['score']:.0f}점{pct_str}")
        if target_near:
            lines.append('\n🎯 <b>목표가 근접 알림</b>')
            for s in target_near[:3]:
                diff = s['current_price'] - s['target_price']
                diff_str = (f"{diff // 10000}억 {diff % 10000:,}만" if diff >= 10000 else f"{diff:,}만")
                lines.append(f"• {s['name']}: 목표가까지 -{diff_str}원")
        if top_news:
            lines.append('\n📰 <b>이번주 주요 호재</b>')
            for n in top_news:
                region_str = f" ({n.region})" if n.region else ''
                lines.append(f"• {n.title}{region_str}")

        await send_telegram('\n'.join(lines))
    except Exception as e:
        print(f"[Weekly Report] 오류: {e}")
    finally:
        db.close()


@app.on_event("startup")
async def startup():
    Base.metadata.create_all(bind=engine)
    _run_migrations()
    _seed_regions()
    scheduler.add_job(
        _daily_job,
        CronTrigger(hour=6, minute=0),
        id="daily_collect",
        replace_existing=True,
    )
    scheduler.add_job(
        _news_job,
        CronTrigger(hour=7, minute=0),
        id="daily_news",
        replace_existing=True,
    )
    scheduler.add_job(
        _prediction_batch,
        CronTrigger(day_of_week="sun", hour=2, minute=0),
        id="weekly_prediction",
        replace_existing=True,
    )
    scheduler.add_job(
        _weekly_report,
        CronTrigger(day_of_week="mon", hour=8, minute=0),
        id="weekly_report",
        replace_existing=True,
    )
    scheduler.start()
    print("[Scheduler] 06:00 실거래 수집 / 07:00 뉴스 수집 / 일요일 02:00 예측 배치 / 월요일 08:00 주간 리포트 등록 완료")


@app.on_event("shutdown")
def shutdown():
    scheduler.shutdown(wait=False)


def _run_migrations():
    """기존 DB에 새 컬럼이 없는 경우 추가 (멱등)."""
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
    ]
    with engine.connect() as conn:
        for sql in migrations:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception:
                pass  # 이미 존재하면 무시


def _seed_regions():
    db = SessionLocal()
    try:
        # 과거 잘못 시드된 처인구 코드(4146510900~4146512100) 자동 정리
        bad_cheoin = (
            db.query(Region)
            .filter(Region.sigungu == "처인구", Region.dong_code.like("41465%"))
            .all()
        )
        if bad_cheoin:
            for r in bad_cheoin:
                db.delete(r)
            db.commit()
            print(f"[Seed] 잘못된 처인구 코드 {len(bad_cheoin)}건 정리 완료")

        existing_codes = {code for (code,) in db.query(Region.dong_code).all()}
        added = 0
        for sido, sigungu, dong, dong_code in SEED_REGIONS:
            if dong_code not in existing_codes:
                db.add(Region(sido=sido, sigungu=sigungu, dong=dong, dong_code=dong_code))
                added += 1
        if added:
            db.commit()
            print(f"[Seed] {added}개 법정동 데이터 삽입 완료")
    finally:
        db.close()


@app.get("/")
def root():
    return {"status": "ok", "version": "1.3.0", "message": "SweetHome API v1.3.0 가동 중"}
