"""정적 스냅샷 JSON 스키마 및 무결성 회귀 테스트 (Phase 12-4 / A-7)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "data"


def test_snapshot_files_and_schema():
    required_files = [
        "meta.json",
        "regions.json",
        "complexes.json",
        "latest.json",
        "search_index.json",
        "predictions.json",
        "districts.json",
        "news.json",
        "bargains.json",
        "alerts.json",
        "complex_profiles.json",
    ]
    for name in required_files:
        p = DATA_DIR / name
        assert p.exists(), f"missing snapshot file: {p}"

    meta = json.loads((DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    for key in ("exported_at", "data_latest_deal_date", "data_stale_days", "total_complexes", "total_transactions", "region_rules", "backfill_status"):
        assert key in meta, f"meta.json missing key: {key}"
    assert meta["region_rules"]["41463"]["ltv_no_home"] == 40
    assert meta["region_rules"]["41463"]["ltv_1home"] == 0
    assert meta["region_rules"]["41463"]["is_tohe"] is True

    tx_files = sorted(glob.glob(str(DATA_DIR / "tx_*.json")))
    assert len(tx_files) >= 6, f"expected >= 6 tx files, got {len(tx_files)}"
    tx_total = sum(
        len(v)
        for f in tx_files
        for v in json.loads(Path(f).read_text(encoding="utf-8")).values()
    )
    assert tx_total >= 95000, f"transaction count regression: {tx_total}"

    preds = json.loads((DATA_DIR / "predictions.json").read_text(encoding="utf-8"))
    assert len(preds) >= 200, f"expected >= 200 predictions, got {len(preds)}"

    latest = json.loads((DATA_DIR / "latest.json").read_text(encoding="utf-8"))
    assert len(latest) >= 1000
    assert (DATA_DIR / "latest.json").stat().st_size < 300_000

    search_idx = json.loads((DATA_DIR / "search_index.json").read_text(encoding="utf-8"))
    assert len(search_idx) == meta["total_complexes"]

    districts = json.loads((DATA_DIR / "districts.json").read_text(encoding="utf-8"))
    vm = districts.get("volume_matrix")
    assert vm and len(vm["months"]) == 36 and len(vm["rows"]) == 6

    profiles = json.loads((DATA_DIR / "complex_profiles.json").read_text(encoding="utf-8"))
    curated = [k for k in profiles if not k.startswith("_")]
    assert len(curated) >= 6


if __name__ == "__main__":
    test_snapshot_files_and_schema()
    print("PASS: test_snapshot_files_and_schema")
    print("ALL 1 SNAPSHOT TESTS PASSED")
