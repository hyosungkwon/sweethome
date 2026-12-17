"""
GitHub Actions 및 로컬에서 정적 스냅샷(frontend/public/data/*.json)을 자동 갱신하는 스크립트.

동작 순서:
1. 대상 SQLite DB가 없으면 기존 frontend/public/data/*.json 스냅샷을 DB로 복원(hydrate)하여 과거 이력 보존
2. MOLIT_API_KEY가 설정되어 있으면:
   - 6개 구(성남 수정·중원·분당, 용인 처인·기흥·수지) 중 미수집 월(예: 용인 처인구 41461)을 최대 backfill_months만큼 자동 백필
   - 모든 구의 최근 recent_months(기본 2개월)를 재조회해 신규/지연 신고 실거래가 반영
3. 네이버·구글 RSS 부동산 뉴스 수집(collect_news)
3-1. 서울 핵심 6개 구 실거래 집계 → frontend/public/data/seoul_leading.json (v1.27.0 · market_pulse 서울 선행 신호)
4. 등록 매물(호가) 수집 → frontend/public/data/listings_index.json · list_<lawd>.json (작업 5)
   - 실거래 적재 **뒤**, export_static **앞**에 실행한다(중위가 계산에 실거래가 필요하다).
   - 네이버 매물 수집이 막히면 수동 파일 → available:false 순으로 폴백하며 절대 파이프라인을 실패시키지 않는다.
5. export_static()으로 frontend/public/data/*.json 재생성

실행 예:
    python scripts/update_snapshot.py
    python scripts/update_snapshot.py --db /tmp/sweethome_snapshot.db --backfill-months 36 --recent-months 2
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv
load_dotenv(BACKEND_DIR / ".env")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, CollectLog, Complex, News, Prediction, Region, Rent, Transaction, UnitType, ensure_schema_migrations
from scripts.export_static import export_static
from services.region_rules import DEFAULT_BACKFILL_MONTHS, DISTRICT_LIST, SEED_REGIONS
from services.region_seed import sync_regions

CALL_DELAY = 0.7
RETRY_WAIT = 20.0
MAX_RETRIES = 3


def gen_months(n: int) -> list[str]:
    """오늘 기준 과거 n개월 YYYYMM 리스트 (최신 → 오래된 순)."""
    today = date.today()
    out: list[str] = []
    y, m = today.year, today.month
    for _ in range(n):
        out.append(f"{y}{str(m).zfill(2)}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return out


def _parse_iso(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None


def hydrate_db_from_snapshot(db, snapshot_dir: Path) -> None:
    """기존 정적 JSON 스냅샷을 빈 SQLite DB로 복원한다."""
    print(f"[Hydrate] 기존 스냅샷({snapshot_dir}) → SQLite DB 복원 시작")

    # 1. Regions
    seen_codes: set[str] = set()
    regions_file = snapshot_dir / "regions.json"
    if regions_file.exists():
        for r in json.loads(regions_file.read_text(encoding="utf-8")):
            code = r.get("dong_code")
            if not code or code in seen_codes:
                continue
            if r.get("sigungu") == "처인구" and code.startswith("41465"):
                continue
            seen_codes.add(code)
            db.add(Region(
                sido=r["sido"],
                sigungu=r["sigungu"],
                dong=r["dong"],
                dong_code=code,
            ))
    db.commit()
    # 스냅샷 regions.json에 남아 있는 잘못된 시드(정자동=4113511000 등)·없는 동을
    # 표준 법정동 코드표 기준으로 정리하고 빠진 동을 채운다(멱등).
    result = sync_regions(db)
    print(
        f"[Hydrate] 법정동 동기화 — 정리 {result['removed']}건 · 추가 {result['added']}건"
        f" · 보정 {result['fixed']}건"
    )

    # 2. Complexes & UnitTypes
    complex_lawd: dict[int, str] = {}
    complexes_file = snapshot_dir / "complexes.json"
    if complexes_file.exists():
        c_list = json.loads(complexes_file.read_text(encoding="utf-8"))
        for c in c_list:
            db.add(Complex(
                id=c["id"],
                name=c["name"],
                dong_code=c.get("dong_code"),
                address=c.get("address"),
                total_units=c.get("total_units"),
                build_year=c.get("build_year"),
                builder=c.get("builder"),
            ))
            complex_lawd[c["id"]] = (c.get("dong_code") or "")[:5]
            for ut in c.get("unit_types") or []:
                db.add(UnitType(
                    id=ut["id"],
                    complex_id=c["id"],
                    area_type=ut.get("area_type"),
                    exclusive_area=ut.get("exclusive_area"),
                    floor_plan=ut.get("floor_plan"),
                ))
        db.commit()
        print(f"[Hydrate] 단지 {len(c_list):,}개 복원")

    # 3. Transactions (구별 tx_<lawd>.json)
    tx_total = 0
    seen_lawd_month_counts: dict[str, dict[str, int]] = {}
    for tx_file in sorted(snapshot_dir.glob("tx_*.json")):
        bucket = json.loads(tx_file.read_text(encoding="utf-8"))
        batch = []
        for cid_str, rows in bucket.items():
            cid = int(cid_str)
            lawd = complex_lawd.get(cid, tx_file.stem.replace("tx_", ""))
            m_counts = seen_lawd_month_counts.setdefault(lawd, {})
            for r in rows:
                # [id, unit_type_id, deal_date, price, floor, area, deal_type_code?, is_canceled?]
                deal_date = r[2]
                if deal_date and len(deal_date) >= 7:
                    ym = deal_date[:7].replace("-", "")
                    m_counts[ym] = m_counts.get(ym, 0) + 1
                deal_type_code = r[6] if len(r) > 6 else 0
                is_canceled = int(r[7]) if len(r) > 7 and r[7] is not None else 0
                deal_type = "직거래" if deal_type_code == 1 else ("중개거래" if deal_type_code == 2 else None)
                batch.append(Transaction(
                    id=r[0],
                    complex_id=cid,
                    unit_type_id=r[1],
                    deal_date=deal_date,
                    price=r[3],
                    floor=r[4],
                    area=r[5],
                    deal_type=deal_type,
                    is_canceled=is_canceled,
                ))
        if batch:
            db.bulk_save_objects(batch)
            db.commit()
            tx_total += len(batch)
    print(f"[Hydrate] 실거래 {tx_total:,}건 복원")

    # 4. CollectLogs 재구성 (거래가 존재하는 월 + 이전 수집에서 확인된 0건 월도 복원하여 불필요한 API 재조회 방지, A-4 #6)
    meta_file = snapshot_dir / "meta.json"
    last_dt = datetime.utcnow()
    meta_data = {}
    if meta_file.exists():
        meta_data = json.loads(meta_file.read_text(encoding="utf-8"))
        last_str = meta_data.get("last_collected_at")
        if last_str:
            try:
                last_dt = datetime.strptime(last_str, "%Y-%m-%d %H:%M")
            except Exception:
                pass
    log_batch = []
    seen_log_keys: set[tuple[str, str]] = set()
    for lawd, month_counts in seen_lawd_month_counts.items():
        for ym, cnt in sorted(month_counts.items()):
            seen_log_keys.add((lawd, ym))
            log_batch.append(CollectLog(
                dong_code=lawd,
                yyyymm=ym,
                count=cnt,
                status="ok",
                source="backfill",
                collected_at=last_dt,
            ))
    for d_info in (meta_data.get("backfill_status") or {}).get("districts") or []:
        lawd = d_info.get("lawd_cd")
        for ym in d_info.get("zero_tx_yms") or []:
            if lawd and ym and (lawd, ym) not in seen_log_keys:
                seen_log_keys.add((lawd, ym))
                log_batch.append(CollectLog(
                    dong_code=lawd,
                    yyyymm=ym,
                    count=0,
                    status="ok",
                    source="backfill",
                    collected_at=last_dt,
                ))
    if log_batch:
        db.bulk_save_objects(log_batch)
        db.commit()

    # 5. News
    news_file = snapshot_dir / "news.json"
    if news_file.exists():
        news_data = json.loads(news_file.read_text(encoding="utf-8"))
        items = news_data.get("items") or []
        for n in items:
            db.add(News(
                title=n["title"],
                url=n.get("url"),
                published_at=_parse_iso(n.get("published_at")),
                region=n.get("region"),
                sentiment=n.get("sentiment"),
                category=n.get("category"),
                impact_score=n.get("impact_score"),
                summary=n.get("summary"),
            ))
        db.commit()
        print(f"[Hydrate] 뉴스 {len(items):,}건 복원")

    # 6. Predictions
    pred_file = snapshot_dir / "predictions.json"
    if pred_file.exists():
        pred_map = json.loads(pred_file.read_text(encoding="utf-8"))
        for key, p in pred_map.items():
            try:
                cid_s, utid_s = key.split(":")
                cid = int(cid_s)
                utid = int(utid_s) or None
            except ValueError:
                continue
            db.add(Prediction(
                complex_id=cid,
                unit_type_id=utid,
                pred_3m=p.get("pred_3m"),
                pred_3m_low=p.get("pred_3m_low"),
                pred_3m_high=p.get("pred_3m_high"),
                pred_6m=p.get("pred_6m"),
                pred_6m_low=p.get("pred_6m_low"),
                pred_6m_high=p.get("pred_6m_high"),
                pred_12m=p.get("pred_12m"),
                pred_12m_low=p.get("pred_12m_low"),
                pred_12m_high=p.get("pred_12m_high"),
                pred_target=p.get("pred_target"),
                pred_target_date=p.get("pred_target_date"),
                confidence=p.get("confidence"),
                reason=p.get("reason"),
                created_at=_parse_iso(p.get("created_at")),
            ))
        db.commit()
        print(f"[Hydrate] 예측 {len(pred_map):,}건 복원")

    # 7. Rents (전월세 스냅샷 rent_<lawd>.json 존재 시 복원)
    rent_total = 0
    for rent_file in sorted(snapshot_dir.glob("rent_*.json")):
        bucket = json.loads(rent_file.read_text(encoding="utf-8"))
        batch = []
        for cid_str, rows in bucket.items():
            cid = int(cid_str)
            for r in rows:
                # [id, unit_type_id, deal_date, deposit, monthly_rent, floor, area]
                batch.append(Rent(
                    id=r[0],
                    complex_id=cid,
                    unit_type_id=r[1],
                    deal_date=r[2],
                    deposit=r[3],
                    monthly_rent=r[4] or 0,
                    floor=r[5],
                    area=r[6] if len(r) > 6 else None,
                    is_canceled=0,
                ))
        if batch:
            db.bulk_save_objects(batch)
            db.commit()
            rent_total += len(batch)
    if rent_total:
        print(f"[Hydrate] 전월세 {rent_total:,}건 복원")


async def fetch_with_retry(lawd_cd: str, yyyymm: str, max_pages: int = 10) -> tuple[list, dict | None, str | None]:
    from services.molit import fetch_raw
    fake_dong = lawd_cd + "00000"
    for attempt in range(MAX_RETRIES):
        try:
            items, debug = await fetch_raw(fake_dong, yyyymm, max_pages=max_pages)
            return items, debug, None
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "Too Many" in err_str or "rate" in err_str.lower():
                wait = RETRY_WAIT * (attempt + 1)
                print(f"  ⚠️ Rate Limit — {wait:.0f}초 대기 ({attempt + 1}/{MAX_RETRIES})")
                await asyncio.sleep(wait)
            elif attempt < MAX_RETRIES - 1:
                await asyncio.sleep(3.0)
            else:
                return [], None, err_str[:300]
    return [], None, "최대 재시도 초과"


def upsert_backfill_log(db, lawd_cd: str, yyyymm: str, count: int, status: str, error: str | None) -> None:
    existing = (
        db.query(CollectLog)
        .filter(
            CollectLog.dong_code == lawd_cd,
            CollectLog.yyyymm == yyyymm,
            CollectLog.source == "backfill",
        )
        .first()
    )
    now = datetime.utcnow()
    if existing:
        existing.count = max(existing.count or 0, count)
        existing.status = status
        existing.error_msg = error
        existing.collected_at = now
    else:
        db.add(CollectLog(
            dong_code=lawd_cd,
            yyyymm=yyyymm,
            count=count,
            status=status,
            source="backfill",
            error_msg=error,
            collected_at=now,
        ))
    db.commit()


async def run_molit_incremental(db, backfill_months: int, recent_months: int, max_pages: int = 10) -> int:
    api_key = (os.getenv("MOLIT_API_KEY") or "").strip()
    if not api_key:
        print("[MOLIT] MOLIT_API_KEY가 설정되지 않아 실거래 수집을 건너뜁니다.")
        return 0
    from services.molit import save_transactions

    all_months = gen_months(backfill_months)
    recent_set = set(all_months[:recent_months])

    existing_ok = {
        (r.dong_code, r.yyyymm)
        for r in db.query(CollectLog.dong_code, CollectLog.yyyymm)
        .filter(CollectLog.source == "backfill", CollectLog.status == "ok")
        .all()
    }

    tasks: list[tuple[str, str, str]] = []
    for lawd_cd, name in DISTRICT_LIST:
        for ym in all_months:
            if (lawd_cd, ym) not in existing_ok or ym in recent_set:
                tasks.append((lawd_cd, name, ym))

    print(f"[MOLIT] 증분/백필 수집 대상: {len(tasks)}건 (백필 {backfill_months}개월 · 최신 {recent_months}개월 재조회 · max_pages={max_pages})")
    total_saved = 0
    for idx, (lawd_cd, name, ym) in enumerate(tasks, 1):
        items, debug, err = await fetch_with_retry(lawd_cd, ym, max_pages=max_pages)
        if err:
            print(f"  [{idx}/{len(tasks)}] {name} {ym} ❌ {err[:80]}")
            upsert_backfill_log(db, lawd_cd, ym, 0, "error", err)
        else:
            saved = save_transactions(db, lawd_cd + "00000", items)
            total_saved += saved
            pages = (debug or {}).get("pages", 1)
            total_cnt = (debug or {}).get("total_count", len(items))
            print(f"  [{idx}/{len(tasks)}] {name} {ym} → total={total_cnt:,} / pages={pages} / merged={len(items):,} / 신규 {saved}건")
            upsert_backfill_log(db, lawd_cd, ym, max(saved, len(items)), "ok", None)
        await asyncio.sleep(CALL_DELAY)

    print(f"[MOLIT] 완료 — 총 신규 {total_saved:,}건")
    return total_saved


def run_listings_step(db_path: Path, out_dir: Path, source: str = "auto") -> dict:
    """등록 매물(호가) 수집 스텝 — 실패해도 예외를 밖으로 던지지 않는다(작업 5)."""
    def _summarize(line: str) -> None:
        """워크플로 실행 요약에도 한 줄 남긴다(조용한 실패 금지 — 작업 4-3)."""
        summary_path = os.getenv("GITHUB_STEP_SUMMARY")
        if not summary_path:
            return
        try:
            with open(summary_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    try:
        from scripts.collect_listings import run_collect

        result = run_collect(out_dir=out_dir, source=source, db_path=db_path)
        if result.get("available"):
            print(f"[Listings] 완료 — 단지별 매물 {result.get('counts')} · 기준일 {result.get('ref_date')} · source {result.get('source')}")
            _summarize(f"- 등록 매물(호가): 수집 완료 {result.get('counts')} (기준일 {result.get('ref_date')}, source {result.get('source')})")
        else:
            detail = result.get("failures") or result.get("skipped")
            print(f"[Listings] 매물 없음/수집 실패 — 기존 데이터 유지 여부와 무관하게 배포는 계속합니다. 사유: {detail}")
            _summarize(f"- 등록 매물(호가): **수집 실패/미지원** — 기존 데이터 유지, 웹은 '매물 정보 없음'. 사유: `{detail}`")
        return result
    except Exception as e:  # noqa: BLE001 — 매물은 부가 데이터이므로 어떤 오류도 배포를 막지 않는다
        print(f"[Listings] 경고: 매물 수집 실패 (계속 진행): {e}")
        _summarize(f"- 등록 매물(호가): 수집 예외 `{e}` — 배포는 계속")
        return {"available": False, "error": str(e)}


async def run_update(
    db_path: Path,
    out_dir: Path,
    backfill_months: int,
    recent_months: int,
    skip_molit: bool,
    skip_news: bool,
    max_pages: int = 10,
    predict_top: int = 0,
    use_prophet: bool = False,
    rent_months: int = 0,
    listings_source: str = "auto",
    skip_listings: bool = False,
    seoul_months: int = 6,
    skip_seoul: bool = False,
    seoul_max_districts: int = 2,
) -> None:
    existed = db_path.exists() and db_path.stat().st_size > 0
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    try:
        if not existed:
            hydrate_db_from_snapshot(db, out_dir)

        if not skip_molit:
            await run_molit_incremental(
                db,
                backfill_months=backfill_months,
                recent_months=recent_months,
                max_pages=max_pages,
            )

        if not skip_molit and rent_months > 0:
            try:
                from scripts.collect_rent import collect_rent_months
                await collect_rent_months(db, months=rent_months, max_pages=max_pages)
            except Exception as e:
                print(f"[RENT] 경고: 전월세 수집 실패 (계속 진행): {e}")

        if not skip_news:
            try:
                from services.news_collector import collect_news
                news_saved = await collect_news(db)
                print(f"[News] 완료 — 신규 {news_saved:,}건")
            except Exception as e:
                print(f"[News] 경고: 뉴스 수집 실패 (계속 진행): {e}")

        if predict_top >= 0:
            try:
                from services.predictor_light import run_light_prediction_batch
                run_light_prediction_batch(db, top_n=predict_top, use_prophet=use_prophet)
            except Exception as e:
                print(f"[PredictBatch] 경고: 예측 배치 실패 (계속 진행): {e}")
    finally:
        db.close()
        engine.dispose()

    # 서울 선행지표(강남3구·마용성) 집계 — market_pulse 의 「서울 선행」 신호가 읽는다.
    # 6개 구를 매일 받으면 국토부 API 응답이 늦어 07:00 잡이 40분 넘게 걸렸다 → 오래된 구부터 하루 2개씩 회전.
    # API 키가 없거나 실패하면 파일을 남기지 않아 뉴스 대체 신호로 폴백한다(배포 계속).
    if not skip_seoul:
        try:
            from scripts.collect_seoul_leading import collect_seoul_leading
            await collect_seoul_leading(out_dir, months=seoul_months, max_districts=seoul_max_districts)
        except Exception as e:  # noqa: BLE001 — 부가 지표이므로 배포를 막지 않는다
            print(f"[SeoulLeading] 경고: 서울 선행지표 수집 실패 (계속 진행): {e}")

    # 등록 매물(호가) 수집 — 실거래 적재 뒤, export 앞. 실패해도 배포는 계속된다.
    if not skip_listings:
        run_listings_step(db_path, out_dir, source=listings_source)

    export_static(db_path, out_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SweetHome 정적 스냅샷 증분 갱신 파이프라인")
    parser.add_argument("--db", type=Path, default=BACKEND_DIR / "database.db", help="작업용 SQLite DB 경로")
    parser.add_argument("--out", type=Path, default=BACKEND_DIR.parent / "frontend" / "public" / "data", help="스냅샷 JSON 경로")
    parser.add_argument("--backfill-months", type=int, default=DEFAULT_BACKFILL_MONTHS, help="미수집 구 자동 백필 개월 수 (기본 36 = 3년)")
    parser.add_argument("--recent-months", type=int, default=2, help="전 구 최근 재조회 개월 수")
    parser.add_argument("--max-pages", type=int, default=10, help="월별 API 최대 페이지 수 (기본 10)")
    parser.add_argument("--predict-top", type=int, default=0, help="경량 예측 생성 대상 수 (0=전체 자격 조합, -1=건너뜀)")
    parser.add_argument("--rent-months", type=int, default=0, help="전월세 실거래 수집 개월 수 (활용신청 후 12 권장, 0이면 건너뜀)")
    parser.add_argument("--use-prophet", action="store_true", help="로컬 전용: 경량 모델 대신 Prophet 사용")
    parser.add_argument("--skip-molit", action="store_true", help="실거래가 수집 건너뛰기")
    parser.add_argument("--skip-news", action="store_true", help="RSS 뉴스 수집 건너뛰기")
    parser.add_argument("--listings-source", choices=["auto", "naver", "hogangnono", "manual", "none"],
                        default="auto", help="등록 매물(호가) 수집원 (기본 auto: 수동 파일 → 네이버)")
    parser.add_argument("--skip-listings", action="store_true", help="등록 매물(호가) 수집 건너뛰기")
    parser.add_argument("--seoul-months", type=int, default=6, help="서울 선행지표 조회 개월 수 (기본 6, 0이면 건너뜀)")
    parser.add_argument("--seoul-max-districts", type=int, default=2, help="하루에 갱신할 서울 구 수 (기본 2, 수동 전체는 6)")
    args = parser.parse_args()

    asyncio.run(
        run_update(
            db_path=args.db,
            out_dir=args.out,
            backfill_months=args.backfill_months,
            recent_months=args.recent_months,
            skip_molit=args.skip_molit,
            skip_news=args.skip_news,
            max_pages=args.max_pages,
            predict_top=args.predict_top,
            use_prophet=args.use_prophet,
            rent_months=args.rent_months,
            listings_source=args.listings_source,
            skip_listings=args.skip_listings,
            seoul_months=args.seoul_months,
            skip_seoul=args.seoul_months <= 0,
            seoul_max_districts=args.seoul_max_districts,
        )
    )
