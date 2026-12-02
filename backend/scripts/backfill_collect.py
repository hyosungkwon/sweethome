"""
6개구 36개월(3년) 실거래가 백필 수집 스크립트
실행: python scripts/backfill_collect.py [--months 36]

- 이미 수집된 (lawd_cd, yyyymm) 조합은 자동 스킵
- 429(Rate Limit) 발생 시 자동 대기 후 재시도
- Ctrl+C로 중단해도 다음 실행 시 이어서 진행
"""
import sys
import os
import asyncio
import argparse
import time
from datetime import date
from pathlib import Path

# backend 루트를 sys.path에 추가
BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from dotenv import load_dotenv
load_dotenv()

from database import SessionLocal, engine
from models import Base, CollectLog, Region, Transaction, UnitType, ensure_schema_migrations
from services.molit import DEFAULT_MAX_PAGES, fetch_raw, save_transactions
from services.region_rules import DEFAULT_BACKFILL_MONTHS, DISTRICT_LIST as DISTRICTS

CALL_DELAY   = 0.7   # 기본 호출 간격 (초)
RETRY_WAIT   = 30.0  # 429 발생 시 대기 (초)
MAX_RETRIES  = 3


def gen_months(n: int) -> list[str]:
    """오늘 기준 과거 n개월 YYYYMM 리스트 (최신 → 오래된 순)."""
    today = date.today()
    result = []
    y, m = today.year, today.month
    for _ in range(n):
        result.append(f"{y}{str(m).zfill(2)}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return result


def already_collected(db, lawd_cd: str, yyyymm: str) -> bool:
    return (
        db.query(CollectLog)
        .filter(
            CollectLog.dong_code == lawd_cd,
            CollectLog.yyyymm == yyyymm,
            CollectLog.source == "backfill",
            CollectLog.status == "ok",
        )
        .first()
    ) is not None


def log_result(db, lawd_cd: str, yyyymm: str, count: int, status: str, error: str | None):
    db.add(CollectLog(
        dong_code=lawd_cd,
        yyyymm=yyyymm,
        count=count,
        status=status,
        source="backfill",
        error_msg=error,
    ))
    db.commit()


async def fetch_with_retry(lawd_cd: str, yyyymm: str, max_pages: int = DEFAULT_MAX_PAGES) -> tuple[list, dict | None, str | None]:
    """API 호출 + 재시도. (items, debug, error_msg) 반환."""
    fake_dong = lawd_cd + "00000"

    for attempt in range(MAX_RETRIES):
        try:
            items, debug = await fetch_raw(fake_dong, yyyymm, max_pages=max_pages)
            return items, debug, None
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "Too Many" in err_str or "rate" in err_str.lower():
                wait = RETRY_WAIT * (attempt + 1)
                print(f"  ⚠️  Rate Limit - {wait:.0f}초 대기 후 재시도 ({attempt+1}/{MAX_RETRIES})")
                await asyncio.sleep(wait)
            elif attempt < MAX_RETRIES - 1:
                await asyncio.sleep(3.0)
                print(f"  재시도 ({attempt+2}/{MAX_RETRIES}): {err_str[:80]}")
            else:
                return [], None, err_str[:300]
    return [], None, "최대 재시도 초과"


async def run_backfill(months: int, max_pages: int = DEFAULT_MAX_PAGES):
    ensure_schema_migrations(engine)
    all_months = gen_months(months)
    total_calls = len(DISTRICTS) * len(all_months)

    db = SessionLocal()
    try:
        # 스킵할 항목 미리 계산
        skip_count = sum(
            1 for lawd_cd, _ in DISTRICTS for yyyymm in all_months
            if already_collected(db, lawd_cd, yyyymm)
        )
        todo = total_calls - skip_count

        print(f"\n{'='*55}")
        print(f"  SweetHome 데이터 백필 수집")
        print(f"  대상: {len(DISTRICTS)}개 구 × {months}개월 = {total_calls}회 API 호출")
        print(f"  이미 완료: {skip_count}회  |  남은 수집: {todo}회")
        est_sec = todo * (CALL_DELAY + 0.5)
        print(f"  예상 소요시간: {est_sec/60:.1f}분 ({est_sec:.0f}초)")
        print(f"{'='*55}\n")

        if todo == 0:
            print("✅ 모든 데이터가 이미 수집됐습니다.")
            return

        done = 0
        total_saved = 0
        call_no = 0

        for lawd_cd, dist_name in DISTRICTS:
            for yyyymm in all_months:
                call_no += 1

                if already_collected(db, lawd_cd, yyyymm):
                    continue

                done += 1
                print(f"[{done:3d}/{todo}] {dist_name} {yyyymm[:4]}-{yyyymm[4:]} 수집 중...", end="", flush=True)

                t0 = time.time()
                items, debug, err = await fetch_with_retry(lawd_cd, yyyymm, max_pages=max_pages)
                elapsed = time.time() - t0

                if err:
                    print(f"  ❌ 오류: {err[:60]}")
                    log_result(db, lawd_cd, yyyymm, 0, "error", err)
                else:
                    saved = save_transactions(db, lawd_cd + "00000", items)
                    total_saved += saved
                    pages = (debug or {}).get("pages", 1)
                    total_cnt = (debug or {}).get("total_count", len(items))
                    print(f"  total={total_cnt:,}/pages={pages}/merged={len(items):,} → 신규 {saved:4d}건 ({elapsed:.1f}s)")
                    log_result(db, lawd_cd, yyyymm, saved, "ok", None)

                # 진행률 바
                pct = done / todo
                bar = "█" * int(pct * 30) + "░" * (30 - int(pct * 30))
                print(f"  [{bar}] {pct*100:.1f}%  누적 {total_saved:,}건", flush=True)

                await asyncio.sleep(CALL_DELAY)

        print(f"\n{'='*55}")
        print(f"✅ 백필 완료!  총 {total_saved:,}건 신규 저장")
        print(f"{'='*55}\n")

        # 거래 12건 이상 unit_type 목록 출력
        await print_eligible_predictions(db)

    finally:
        db.close()


async def print_eligible_predictions(db):
    """거래 12건 이상으로 Prophet 예측 가능해진 단지 목록 출력."""
    from sqlalchemy import func
    from models import Complex, UnitType

    eligible = (
        db.query(
            Transaction.complex_id,
            Transaction.unit_type_id,
            func.count().label("cnt"),
        )
        .filter(Transaction.unit_type_id.isnot(None))
        .group_by(Transaction.complex_id, Transaction.unit_type_id)
        .having(func.count() >= 12)
        .all()
    )

    print(f"\n📊 Prophet 예측 가능 단지 ({len(eligible)}개 complex-평형 조합, 거래 12건+):")
    print(f"{'단지명':<30} {'평형':<8} {'거래수':>6}")
    print("-" * 48)
    shown = 0
    for cid, utid, cnt in sorted(eligible, key=lambda x: -x[2])[:30]:
        c = db.query(Complex).filter(Complex.id == cid).first()
        ut = db.query(UnitType).filter(UnitType.id == utid).first()
        name = c.name[:28] if c else "?"
        label = ut.area_type if ut else "?"
        print(f"  {name:<30} {label:<8} {cnt:>6}건")
        shown += 1
    if len(eligible) > 30:
        print(f"  ... 외 {len(eligible)-30}개")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SweetHome 데이터 백필 수집")
    parser.add_argument("--months", type=int, default=DEFAULT_BACKFILL_MONTHS, help="수집할 개월 수 (기본 36 = 3년)")
    parser.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES, help="월별 최대 페이지 수 (기본 10)")
    args = parser.parse_args()

    asyncio.run(run_backfill(args.months, max_pages=args.max_pages))
