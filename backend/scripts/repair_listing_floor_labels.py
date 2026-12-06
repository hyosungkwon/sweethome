"""이미 저장된 매물 스냅샷의 층수 오표기를 한 번 정정하는 복구 스크립트 (2026-12-07).

배경
- 네이버가 `해당층/총층`을 `저/37층`·`중(13~24층) / 37층`·`고/38층`처럼 **층 구간**으로 표기한 매물을
  v1.21.1까지 뒤 숫자(총층)를 `floor`로 읽어 `102동 37층`처럼 표시했다.
- v1.21.2에서 파서를 고쳤지만, 이미 저장된 `list_<lawd>.json`·`alerts.json`에는 잘못된 `floor`가 남아 있다.
  다음 PC 수집(07:05) 전에도 화면이 정상이 되도록, 각 매물의 네이버 페이지에서 확인한 구간을
  매핑 파일로 받아 `floor=null` + `floor_label`로 정정하고 문장(`summary_opinion`)을 다시 만든다.

매핑 파일 형식 (docs/floor-label-repairs-2026-12-07.json)
    {"items": {"<listing_id>": {"floor_label": "저층", "total_floor": 37}}}

실행 예
    python backend/scripts/repair_listing_floor_labels.py --dry-run
    python backend/scripts/repair_listing_floor_labels.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.collect_listings import (  # noqa: E402
    DEFAULT_CONFIG,
    DEFAULT_OUT,
    _load_json,
    _write_json,
    load_tx_rows,
    resolve_ref_date,
)
from services.listing_analysis import (  # noqa: E402
    build_summary_opinion,
    nearest_floor_tx,
)

DEFAULT_MAP = BACKEND_DIR.parent / "docs" / "floor-label-repairs-2026-12-07.json"


def repair(out_dir: Path, map_path: Path, *, dry_run: bool = False) -> dict:
    out_dir = Path(out_dir)
    mapping = (_load_json(map_path) or {}).get("items") or {}
    cfg = _load_json(DEFAULT_CONFIG) or {}
    lo = float(cfg.get("area_min", 82.0))
    hi = float(cfg.get("area_max", 87.0))
    ref_date = resolve_ref_date(out_dir)

    changed: list[str] = []
    opinions: dict[str, str | None] = {}

    for path in sorted(out_dir.glob("list_*.json")):
        data = _load_json(path)
        if not isinstance(data, dict):
            continue
        touched = False
        for cid, block in (data.get("complexes") or {}).items():
            tx_rows = load_tx_rows(int(cid), db_path=None, out_dir=out_dir)
            for item in block.get("listings") or []:
                lid = str(item.get("listing_id") or "")
                rep = mapping.get(lid)
                if not rep:
                    continue
                item["floor"] = None
                item["floor_label"] = rep.get("floor_label")
                item["total_floor"] = rep.get("total_floor")
                if item.get("summary_opinion") is not None:
                    item["summary_opinion"] = build_summary_opinion(
                        dong=item.get("dong"),
                        floor=None,
                        floor_label=item.get("floor_label"),
                        asking_price=int(item["asking_price"]),
                        prev_asking_price=item.get("prev_asking_price"),
                        status=item.get("status") or "유지",
                        last_seen=item.get("last_seen"),
                        tx_median=block.get("tx_median_3m"),
                        next_floor_tx=nearest_floor_tx(tx_rows, None, ref_date, lo, hi),
                    )
                opinions[lid] = item.get("summary_opinion")
                changed.append(lid)
                touched = True
        if touched and not dry_run:
            _write_json(path, data)

    alerts_path = out_dir / "alerts.json"
    alerts = _load_json(alerts_path)
    alert_fixed = 0
    if isinstance(alerts, dict):
        for it in alerts.get("items") or []:
            lid = str(it.get("listing_id") or "")
            rep = mapping.get(lid)
            if not rep:
                continue
            it["floor"] = None
            it["floor_label"] = rep.get("floor_label")
            it["total_floor"] = rep.get("total_floor")
            if lid in opinions:
                it["opinion"] = opinions[lid]
            alert_fixed += 1
        if alert_fixed and not dry_run:
            _write_json(alerts_path, alerts)

    unused = sorted(set(mapping) - set(changed))
    return {
        "mapped": len(mapping),
        "listings_fixed": len(changed),
        "alerts_fixed": alert_fixed,
        "not_found": unused,
        "dry_run": dry_run,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="저장된 매물 층수 구간 표기 정정(일회성)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="frontend/public/data 경로")
    parser.add_argument("--map", type=Path, default=DEFAULT_MAP, help="매물별 층 구간 매핑 JSON")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 출력")
    args = parser.parse_args(argv)

    result = repair(args.out, args.map, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
