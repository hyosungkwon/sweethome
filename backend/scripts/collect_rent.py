"""국토부 아파트 전월세 실거래 수집 스크립트 (B-1 / 12-3-A).

실행 예:
    python backend/scripts/collect_rent.py --months 12
    python backend/scripts/collect_rent.py --months 12 --districts 41463,41465,41135
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv
load_dotenv(BACKEND_DIR / ".env")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, ensure_schema_migrations
from services.molit_rent import fetch_rent_raw, save_rents
from services.region_rules import DISTRICT_LIST

CALL_DELAY = 0.7


def gen_months(n: int) -> list[str]:
    today = date.today()
    out = []
    y, m = today.year, today.month
    for _ in range(n):
        out.append(f"{y}{str(m).zfill(2)}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return out


async def collect_rent_months(
    db,
    months: int = 12,
    district_codes: list[str] | None = None,
    max_pages: int = 10,
) -> int:
    api_key = (os.getenv("MOLIT_API_KEY") or "").strip()
    if not api_key:
        print("[RENT] MOLIT_API_KEY가 설정되지 않아 전월세 수집을 건너뜁니다.")
        return 0

    targets = [
        (code, name)
        for code, name in DISTRICT_LIST
        if not district_codes or code in district_codes
    ]
    yms = gen_months(months)
    total_saved = 0
    print(f"[RENT] 전월세 수집 시작: {len(targets)}개 구 × {len(yms)}개월")

    for lawd_cd, name in targets:
        for ym in yms:
            try:
                items, debug = await fetch_rent_raw(lawd_cd + "00000", ym, max_pages=max_pages)
                saved = save_rents(db, lawd_cd + "00000", items)
                total_saved += saved
                print(
                    f"  [RENT] {name} {ym} → total={debug['total_count']:,} / "
                    f"pages={debug['pages']} / 신규 {saved}건"
                )
            except Exception as e:
                err_str = str(e)
                print(f"  [RENT] {name} {ym} ⚠️ {err_str[:120]}")
                if any(tok in err_str for tok in ("403", "SERVICE_ACCESS_DENIED", "APPLICATION_ERROR", "30")):
                    print("[RENT] 공공데이터포털 '국토교통부_아파트 전월세 실거래가 자료' 활용신청이 필요합니다. 수집을 중단합니다.")
                    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
                    if summary_path:
                        try:
                            with open(summary_path, "a", encoding="utf-8") as fh:
                                fh.write("- 전월세 실거래(A-5): **403 Forbidden (활용신청 필요)** — 전월세 수집만 중단, 매매 스냅샷·배포 정상 유지\n")
                        except OSError:
                            pass
                    return total_saved
            await asyncio.sleep(CALL_DELAY)

    print(f"[RENT] 완료 — 총 신규 {total_saved:,}건")
    return total_saved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SweetHome 아파트 전월세 실거래 수집기")
    parser.add_argument("--db", type=Path, default=BACKEND_DIR / "database.db")
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--districts", type=str, default="", help="쉼표 구분 LAWD_CD (비우면 전 6개 구)")
    parser.add_argument("--max-pages", type=int, default=10)
    args = parser.parse_args()

    engine = create_engine(f"sqlite:///{args.db}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    db = sessionmaker(bind=engine)()
    try:
        codes = [c.strip() for c in args.districts.split(",") if c.strip()] or None
        asyncio.run(collect_rent_months(db, months=args.months, district_codes=codes, max_pages=args.max_pages))
    finally:
        db.close()
        engine.dispose()
