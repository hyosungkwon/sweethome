"""기흥구(등 지정 구) 84㎡ 확장 후보 단지 선정 스크립트 (작업 9-5).

원칙:
- SQLite DB(`backend/database.db`)가 있으면 DB 완료 거래에서 집계하고,
  로컬 DB가 없으면 정적 스냅샷(`frontend/public/data/tx_<lawd>.json` + `complexes.json`)에서
  동일한 조건으로 집계해 어디서든 재현 가능하게 동작한다.
- 해제 신고(`is_canceled=1`) 및 직거래(`deal_type='직거래'` / compact 코드 `1`)는 제외한다.
- 기존 watch 6단지(`1040, 17, 33, 37, 96, 36`)는 기본 제외한다.
- 이 스크립트는 **후보 선정만** 수행하며, 네이버 단지번호(`naver_complex_no`)를
  이름으로 자동 매칭하지 않는다(매핑은 검증 후 `config/listing_sources.json`에 수동 기록).

실행 예:
    python backend/scripts/select_expansion_complexes.py \
        --lawd 41463 --min-area 82 --max-area 87 --months 12 --limit 20 \
        --out config/listing_expansion_candidates.json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.listing_analysis import area_in_range, shift_months  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = BACKEND_DIR / "database.db"
DEFAULT_DATA_DIR = REPO_ROOT / "frontend" / "public" / "data"
DEFAULT_CONFIG = REPO_ROOT / "config" / "listing_sources.json"
DEFAULT_OUT = REPO_ROOT / "config" / "listing_expansion_candidates.json"

# 기흥역세권 기존 6단지 (watch: true)
DEFAULT_EXCLUDE_IDS: tuple[int, ...] = (1040, 17, 33, 37, 96, 36)


def _load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_watch_exclude_ids(config_path: Path | None) -> set[int]:
    """config/listing_sources.json의 watch=true 단지를 기본 제외 목록으로 읽는다."""
    excluded = set(DEFAULT_EXCLUDE_IDS)
    if not config_path or not config_path.exists():
        return excluded
    cfg = _load_json(config_path)
    if not isinstance(cfg, dict):
        return excluded
    for cid_str, meta in (cfg.get("sources") or {}).items():
        if isinstance(meta, dict) and meta.get("watch") is True:
            try:
                excluded.add(int(cid_str))
            except (TypeError, ValueError):
                pass
    return excluded


def _select_from_sqlite(
    db_path: Path,
    *,
    lawd: str,
    min_area: float,
    max_area: float,
    months: int,
    exclude_ids: set[int],
    ref_date: str | None = None,
) -> tuple[list[dict], str]:
    """SQLite DB 완료 거래(해제·직거래 제외)에서 단지별 84㎡ 거래량을 집계한다."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        if not ref_date:
            row = con.execute(
                "SELECT MAX(t.deal_date) FROM transactions t "
                "JOIN complexes c ON c.id = t.complex_id "
                "WHERE c.dong_code LIKE ?",
                (f"{lawd}%",),
            ).fetchone()
            ref_date = str(row[0])[:10] if row and row[0] else ""
        if not ref_date:
            return [], ""

        cutoff = shift_months(ref_date, months)
        cur = con.execute(
            "SELECT c.id, c.name, c.dong_code, c.address, c.build_year, t.area "
            "FROM transactions t "
            "JOIN complexes c ON c.id = t.complex_id "
            "WHERE c.dong_code LIKE ? "
            "  AND t.deal_date >= ? "
            "  AND t.deal_date <= ? "
            "  AND COALESCE(t.is_canceled, 0) = 0 "
            "  AND COALESCE(t.deal_type, '') != '직거래' "
            "  AND t.area >= ? AND t.area <= ?",
            (f"{lawd}%", cutoff, ref_date, float(min_area), float(max_area)),
        )
        counts: Counter[int] = Counter()
        meta_by_id: dict[int, dict] = {}
        areas_by_id: dict[int, Counter[float]] = {}
        for cid, name, dong_code, address, build_year, area in cur.fetchall():
            cid_int = int(cid)
            if cid_int in exclude_ids:
                continue
            if not area_in_range(area, min_area, max_area):
                continue
            counts[cid_int] += 1
            if cid_int not in meta_by_id:
                meta_by_id[cid_int] = {
                    "complex_id": cid_int,
                    "complex_name": str(name or "").strip(),
                    "dong_code": str(dong_code or ""),
                    "address": str(address or "").strip() or None,
                    "build_year": int(build_year) if build_year else None,
                }
            areas_by_id.setdefault(cid_int, Counter())[round(float(area), 2)] += 1

        rows = []
        for cid_int, tx_cnt in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            info = meta_by_id[cid_int]
            top_area = areas_by_id[cid_int].most_common(1)[0][0] if areas_by_id.get(cid_int) else None
            rows.append({
                "complex_id": cid_int,
                "complex_name": info["complex_name"],
                "tx_count_12m": int(tx_cnt),
                "address": info["address"],
                "build_year": info["build_year"],
                "unit_area_hint": top_area,
            })
        return rows, ref_date
    finally:
        con.close()


def _select_from_snapshot(
    data_dir: Path,
    *,
    lawd: str,
    min_area: float,
    max_area: float,
    months: int,
    exclude_ids: set[int],
    ref_date: str | None = None,
) -> tuple[list[dict], str]:
    """정적 스냅샷(tx_<lawd>.json + complexes.json)에서 동일 규칙으로 거래량을 집계한다."""
    tx_map = _load_json(data_dir / f"tx_{lawd}.json") or {}
    complexes_list = _load_json(data_dir / "complexes.json") or []
    meta_json = _load_json(data_dir / "meta.json") or {}

    complex_by_id: dict[int, dict] = {}
    for c in complexes_list:
        if isinstance(c, dict) and c.get("id") is not None:
            complex_by_id[int(c["id"])] = c

    if not ref_date:
        latest = meta_json.get("data_latest_deal_date")
        if latest and len(str(latest)) >= 10:
            ref_date = str(latest)[:10]
        else:
            max_d = ""
            for rows in tx_map.values():
                for row in rows:
                    if isinstance(row, list) and len(row) >= 3 and str(row[2]) > max_d:
                        max_d = str(row[2])[:10]
            ref_date = max_d
    if not ref_date:
        return [], ""

    cutoff = shift_months(ref_date, months)
    counts: Counter[int] = Counter()
    areas_by_id: dict[int, Counter[float]] = {}

    for cid_str, tx_rows in tx_map.items():
        try:
            cid_int = int(cid_str)
        except (TypeError, ValueError):
            continue
        if cid_int in exclude_ids:
            continue
        if not isinstance(tx_rows, list):
            continue
        for row in tx_rows:
            if not isinstance(row, list) or len(row) < 6:
                continue
            deal_date = str(row[2] or "")[:10]
            if not deal_date or deal_date < cutoff or deal_date > ref_date:
                continue
            # compact row: [id, unit_type_id, deal_date, price, floor, area, dt_code, is_canceled]
            dt_code = int(row[6]) if len(row) > 6 and row[6] is not None else 0
            is_canceled = int(row[7]) if len(row) > 7 and row[7] is not None else 0
            if is_canceled == 1 or dt_code == 1:  # 해제 또는 직거래 제외
                continue
            area = row[5]
            if not area_in_range(area, min_area, max_area):
                continue
            counts[cid_int] += 1
            areas_by_id.setdefault(cid_int, Counter())[round(float(area), 2)] += 1

    rows = []
    for cid_int, tx_cnt in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        cinfo = complex_by_id.get(cid_int) or {}
        top_area = areas_by_id[cid_int].most_common(1)[0][0] if areas_by_id.get(cid_int) else None
        rows.append({
            "complex_id": cid_int,
            "complex_name": str(cinfo.get("name") or f"단지 {cid_int}").strip(),
            "tx_count_12m": int(tx_cnt),
            "address": cinfo.get("address") or None,
            "build_year": cinfo.get("build_year"),
            "unit_area_hint": top_area,
        })
    return rows, ref_date


def select_expansion_complexes(
    *,
    lawd: str = "41463",
    min_area: float = 82.0,
    max_area: float = 87.0,
    months: int = 12,
    limit: int = 20,
    db_path: Path | None = DEFAULT_DB,
    data_dir: Path = DEFAULT_DATA_DIR,
    exclude_ids: set[int] | None = None,
    ref_date: str | None = None,
) -> list[dict]:
    """지정 구의 완료 거래(해제·직거래 제외) 84㎡ 거래량 상위 후보 단지를 선정한다."""
    excluded = set(DEFAULT_EXCLUDE_IDS) if exclude_ids is None else set(exclude_ids)

    rows: list[dict] = []
    if db_path and Path(db_path).exists():
        try:
            rows, _ = _select_from_sqlite(
                Path(db_path),
                lawd=lawd,
                min_area=min_area,
                max_area=max_area,
                months=months,
                exclude_ids=excluded,
                ref_date=ref_date,
            )
        except sqlite3.Error:
            rows = []

    if not rows:
        rows, _ = _select_from_snapshot(
            Path(data_dir),
            lawd=lawd,
            min_area=min_area,
            max_area=max_area,
            months=months,
            exclude_ids=excluded,
            ref_date=ref_date,
        )

    selected = rows[: max(0, int(limit))]
    result: list[dict] = []
    for idx, item in enumerate(selected, start=1):
        result.append({
            "complex_id": item["complex_id"],
            "complex_name": item["complex_name"],
            "tx_count_12m": item["tx_count_12m"],
            "rank": idx,
            "address": item.get("address"),
            "build_year": item.get("build_year"),
            "unit_area_hint": item.get("unit_area_hint"),
        })
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="기흥구 등 지정 구의 84㎡ 거래량 상위 확장 후보 단지 선정 (작업 9-5)"
    )
    parser.add_argument("--lawd", type=str, default="41463", help="구 법정동 5자리 코드 (기본: 41463 용인 기흥구)")
    parser.add_argument("--min-area", type=float, default=82.0, help="전용면적 하한 ㎡ (기본: 82)")
    parser.add_argument("--max-area", type=float, default=87.0, help="전용면적 상한 ㎡ (기본: 87)")
    parser.add_argument("--months", type=int, default=12, help="집계 기간 개월 수 (기본: 12)")
    parser.add_argument("--limit", type=int, default=20, help="선정 단지 수 상한 (기본: 20)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite DB 경로 (없으면 스냅샷 폴백)")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="정적 스냅샷 디렉터리")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="기존 watch 단지 제외 기준 설정 파일")
    parser.add_argument("--exclude", type=str, default="", help="추가 제외 complex_id 쉼표 구분")
    parser.add_argument("--ref-date", type=str, default=None, help="기준일 YYYY-MM-DD (기본: 최신 거래일)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="후보 목록 JSON 출력 경로")
    args = parser.parse_args(argv)

    exclude_ids = resolve_watch_exclude_ids(args.config)
    if args.exclude:
        for tok in args.exclude.split(","):
            tok = tok.strip()
            if tok:
                exclude_ids.add(int(tok))

    candidates = select_expansion_complexes(
        lawd=args.lawd,
        min_area=args.min_area,
        max_area=args.max_area,
        months=args.months,
        limit=args.limit,
        db_path=args.db,
        data_dir=args.data_dir,
        exclude_ids=exclude_ids,
        ref_date=args.ref_date,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(candidates, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[SelectExpansion] lawd={args.lawd} {args.min_area}~{args.max_area}㎡ 최근 {args.months}개월 상위 {len(candidates)}개 후보 저장 → {args.out}")
    for c in candidates:
        print(
            f"  #{c['rank']:2d} id={c['complex_id']:4d} | {c['complex_name']} "
            f"({c.get('address') or '?'} · {c.get('build_year') or '?'}년) "
            f"| 12m={c['tx_count_12m']}건 | {c.get('unit_area_hint')}㎡"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
