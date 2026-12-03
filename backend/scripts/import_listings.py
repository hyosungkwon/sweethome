"""수동 매물 파일 ``listings_manual.json`` → ``listings_index.json`` / ``list_<lawd>.json`` (작업 5 폴백).

NAS n8n·로컬 브라우저·사람이 정리한 매물 목록을 그대로 올리면 웹·텔레그램이 정상 동작하도록
``collect_listings.py`` 의 정규화·병합·의견 생성 경로를 그대로 재사용한다(중복 구현 금지).

입력 파일 예시 — ``docs/listings-source.md`` 참고.

    python backend/scripts/import_listings.py                    # 기본 후보 경로 자동 탐색
    python backend/scripts/import_listings.py --file listings_manual.json
    python backend/scripts/import_listings.py --file data/nas_listings.json --dry-run
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.collect_listings import (  # noqa: E402
    DEFAULT_CONFIG,
    DEFAULT_OUT,
    MANUAL_FILE_CANDIDATES,
    run_collect,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="listing_manual.json 수동 매물 가져오기 — 작업 5 폴백")
    parser.add_argument("--file", type=Path, default=None, help="수동 매물 JSON 경로(기본: 저장소 루트 listings_manual.json)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="frontend/public/data 경로")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="단지 매핑 설정 JSON")
    parser.add_argument("--db", type=Path, default=None, help="실거래 중위가 계산용 SQLite DB(선택)")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 요약만 출력")
    args = parser.parse_args(argv)

    path = args.file
    if path is None:
        path = next((p for p in MANUAL_FILE_CANDIDATES if Path(p).exists()), None)
    if path is None:
        print("[Import] listings_manual.json 을 찾지 못했습니다 — 저장소 루트에 두거나 --file 로 지정하세요.")
        return 0

    result = run_collect(
        out_dir=args.out,
        config_path=args.config,
        source="manual",
        manual_path=Path(path),
        db_path=args.db,
        dry_run=args.dry_run,
    )
    print(f"[Import] 입력: {path} / 단지별 매물 수: {result.get('counts')}")
    if not result["available"]:
        print(f"[Import] 반영된 매물 없음 — 사유: {result.get('failures') or result.get('skipped')}")
    else:
        print(f"[Import] 완료 → {result.get('written')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
