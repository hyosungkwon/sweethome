"""
1회성 거래 중복 정리 스크립트 (Phase 13-0 / A-1).

같은 거래 판정 키 = (단지, 계약일, 가격, 층, 전용면적 소수 2자리).
- 키가 같은 행이 여러 벌이면 **가장 오래된(id 최소) 행 1건만 남기고 나머지를 삭제**한다.
- 해제 신고(is_canceled=1)가 한 벌이라도 있으면 남는 행을 해제 상태로 병합한다(OR).
- 해제사유발생일·거래유형·동·지번·매수자 구분은 남는 행이 비어 있을 때만 채운다.

실행 예:
    # 삭제 없이 집계만 확인
    python backend/scripts/dedupe_transactions.py --db /tmp/sweethome_snapshot.db --dry-run

    # 실제 정리
    python backend/scripts/dedupe_transactions.py --db /tmp/sweethome_snapshot.db

스냅샷(frontend/public/data)까지 정리하려면 스냅샷을 hydrate한 DB에 이 스크립트를 돌린 뒤
`python backend/scripts/export_static.py --db <db> --out frontend/public/data`로 다시 내보낸다.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

BACKEND_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, Transaction, ensure_schema_migrations
from services.molit import area_key

DELETE_CHUNK = 900


def _fill_if_empty(keeper: Transaction, source: Transaction) -> bool:
    """남는 행의 비어 있는 메타 필드를 중복 행 값으로 보강한다."""
    changed = False
    for attr in ("deal_type", "apt_dong", "jibun", "buyer_gbn"):
        if not getattr(keeper, attr) and getattr(source, attr):
            setattr(keeper, attr, getattr(source, attr))
            changed = True
    if not keeper.cancel_day and source.cancel_day:
        keeper.cancel_day = source.cancel_day
        changed = True
    return changed


def dedupe_transactions(db, dry_run: bool = False) -> dict:
    rows: list[Transaction] = db.query(Transaction).order_by(Transaction.id).all()
    rows_before = len(rows)

    groups: dict[tuple, list[Transaction]] = defaultdict(list)
    for tx in rows:
        key = (tx.complex_id, tx.deal_date, tx.price, tx.floor, area_key(tx.area))
        groups[key].append(tx)

    canceled_before = sum(1 for tx in rows if tx.is_canceled)
    valid_before = rows_before - canceled_before

    delete_ids: list[int] = []
    merged_groups = 0
    flipped_to_canceled = 0
    merged_meta = 0

    for group in groups.values():
        if len(group) < 2:
            continue
        merged_groups += 1
        group.sort(key=lambda tx: tx.id)
        keeper = group[0]
        rest = group[1:]

        # 해제 신고가 한 벌이라도 있으면 해제 상태 우선(OR 병합)
        if any(tx.is_canceled for tx in rest) and not keeper.is_canceled:
            keeper.is_canceled = 1
            flipped_to_canceled += 1
        for tx in rest:
            if _fill_if_empty(keeper, tx):
                merged_meta += 1
        delete_ids.extend(tx.id for tx in rest)

    rows_after = rows_before - len(delete_ids)
    # 병합 후에는 그룹당 1행이며, 해제 신고가 있던 그룹은 해제 1행만 남는다.
    # (삭제 후에는 ORM 객체를 읽을 수 없으므로 삭제 전에 계산한다.)
    canceled_after = sum(
        1 for group in groups.values() if any(tx.is_canceled for tx in group)
    )

    if dry_run:
        db.rollback()
    else:
        for i in range(0, len(delete_ids), DELETE_CHUNK):
            chunk = delete_ids[i:i + DELETE_CHUNK]
            db.query(Transaction).filter(Transaction.id.in_(chunk)).delete(synchronize_session=False)
        db.commit()

    summary = {
        "dry_run": dry_run,
        "rows_before": rows_before,
        "unique_keys": len(groups),
        "duplicate_groups": merged_groups,
        "deleted": len(delete_ids),
        "merged_meta": merged_meta,
        "flipped_to_canceled": flipped_to_canceled,
        "valid_before": valid_before,
        "valid_after": rows_after - canceled_after,
        "canceled_before": canceled_before,
        "canceled_after": canceled_after,
        "rows_after": rows_after,
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="거래 중복 행 정리(1회성)")
    parser.add_argument("--db", type=Path, required=True, help="정리할 SQLite DB 경로")
    parser.add_argument("--dry-run", action="store_true", help="삭제 없이 집계만 출력")
    args = parser.parse_args()

    if not args.db.exists():
        print(f"DB 파일을 찾을 수 없습니다: {args.db}")
        return 1

    engine = create_engine(f"sqlite:///{args.db}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    db = sessionmaker(bind=engine)()
    try:
        s = dedupe_transactions(db, dry_run=args.dry_run)
    finally:
        db.close()
        engine.dispose()

    print(
        f"[DEDUPE{' DRY-RUN' if s['dry_run'] else ''}] 행 {s['rows_before']:,} → {s['rows_after']:,} "
        f"(고유 키 {s['unique_keys']:,} · 중복 그룹 {s['duplicate_groups']:,} · 삭제 {s['deleted']:,})"
    )
    print(
        f"[DEDUPE] 유효 {s['valid_before']:,} → {s['valid_after']:,} · "
        f"해제 {s['canceled_before']:,} → {s['canceled_after']:,} · "
        f"해제로 전환 {s['flipped_to_canceled']:,} · 메타 보강 {s['merged_meta']:,}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
