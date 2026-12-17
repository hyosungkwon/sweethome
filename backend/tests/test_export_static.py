"""정적 스냅샷 JSON 스키마 및 무결성 회귀 테스트 (Phase 12-4 / A-7).

Phase 13-0(A-1)에서 추가:
- 스냅샷 행 수 대비 고유 거래 수(중복률) 검사
- export → hydrate → save_transactions 왕복 시 중복 0건 검증
- 해제 신고가 면적 정밀도 차이를 넘어 기존 유효 행을 전환하는지 검증
"""
from __future__ import annotations

import glob
import json
import sys
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "data"
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, CollectLog, Complex, Region, Transaction, UnitType, ensure_schema_migrations
from scripts.dedupe_transactions import dedupe_transactions
from scripts.export_static import export_static
from scripts.update_snapshot import hydrate_db_from_snapshot
from services.molit import area_key, save_transactions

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
        "market_pulse.json",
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

    # v1.27.0 — 「서울 선행 · 기흥구 거래절벽 · 관망 신호」 스냅샷
    pulse = json.loads((DATA_DIR / "market_pulse.json").read_text(encoding="utf-8"))
    assert pulse["schema"] == 1
    assert set(pulse["signals"]) == {"seoul_leading", "giheung_cliff", "jeonse"}
    assert pulse["verdict"]["level"]
    assert len(pulse["summary_lines"]) == 3
    gp = pulse["signals"]["giheung_cliff"]
    assert gp["district_code"] == "41463"
    assert gp["deal_count_3m"] > 0 and gp["level"]
    # meta.json 요약은 07:00 파이프라인이 매기는 값 — 아직 없는 예전 스냅샷이면 건너뛴다
    if meta.get("market_pulse"):
        assert meta["market_pulse"]["level"]

    tx_files = sorted(glob.glob(str(DATA_DIR / "tx_*.json")))
    assert len(tx_files) >= 6, f"expected >= 6 tx files, got {len(tx_files)}"
    tx_keys: Counter = Counter()
    tx_total = 0
    for f in tx_files:
        for cid, rows in json.loads(Path(f).read_text(encoding="utf-8")).items():
            for r in rows:
                tx_total += 1
                tx_keys[(cid, r[2], r[3], r[4], area_key(r[5]))] += 1
    assert tx_total >= 65000, f"transaction count regression: {tx_total}"

    # 동일 거래 키가 행의 0.1%를 넘게 중복되면 중복 적재 버그가 재발한 것 (Phase 13-0 / A-1)
    duplicates = sum(n - 1 for n in tx_keys.values())
    assert duplicates <= tx_total * 0.001, f"duplicate transactions: {duplicates:,}/{tx_total:,}"

    preds = json.loads((DATA_DIR / "predictions.json").read_text(encoding="utf-8"))
    assert len(preds) >= 200, f"expected >= 200 predictions, got {len(preds)}"

    # Phase 13-1 (A-2): 100% 예측 커버리지, 1040 전 평형 포함, 옛 예측(stale) 0건, 구별 분할 ≤ 200KB
    pc = meta.get("prediction_coverage")
    assert pc and pc["pct"] == 100.0, f"prediction coverage must be 100%, got {pc}"
    complexes_data = json.loads((DATA_DIR / "complexes.json").read_text(encoding="utf-8"))
    c1040 = next((c for c in complexes_data if c["id"] == 1040), None)
    assert c1040 is not None
    for ut in c1040.get("unit_types") or []:
        assert f"1040:{ut['id']}" in preds, f"1040:{ut['id']} missing from predictions.json"
    pred_dates = {(v.get("created_at") or "")[:10] for v in preds.values() if v.get("created_at")}
    assert len(pred_dates) == 1, f"stale predictions detected across dates: {pred_dates}"

    pred_files = sorted(glob.glob(str(DATA_DIR / "pred_*.json")))
    assert len(pred_files) >= 6, f"expected >= 6 pred_<lawd>.json files, got {len(pred_files)}"
    for pf in pred_files:
        assert Path(pf).stat().st_size <= 200_000, f"{Path(pf).name} exceeds 200KB: {Path(pf).stat().st_size}"

    # Phase 13-1 (A-3): 단지별 실거래 분할 JSON 검증
    ctx_1040 = DATA_DIR / "complex_tx" / "1040.json"
    assert ctx_1040.exists(), "missing complex_tx/1040.json"
    assert ctx_1040.stat().st_size <= 50_000, f"complex_tx/1040.json too large: {ctx_1040.stat().st_size}"
    tx_giheung = json.loads((DATA_DIR / "tx_41463.json").read_text(encoding="utf-8"))
    assert json.loads(ctx_1040.read_text(encoding="utf-8")) == tx_giheung["1040"]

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
    # Phase 13-3 (B-4): 기흥역세권 6단지 통학 도보·출퇴근·출처 메타 검증
    assert profiles.get("_meta", {}).get("sources"), "complex_profiles.json missing source attribution"
    for cid_str in ("1040", "17", "33", "37", "96", "36"):
        p = profiles[cid_str]
        assert p.get("walk_min") is not None and p.get("school") and p.get("school_walk_min") is not None
        assert p.get("commute") and p.get("commute_basis")


DEALS = [
    ("2026-06-12", 90000, 41, 84.9231),
    ("2026-07-03", 91000, 22, 84.7384),
    ("2026-08-19", 88500, 7, 74.8123),
]


def _new_db(path: Path):
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    return engine, sessionmaker(bind=engine)()


def _seed(db, deals=DEALS):
    db.add(Region(sido="경기도", sigungu="용인시 기흥구", dong="구갈동", dong_code="4146310200"))
    c = Complex(
        name="테스트푸르지오",
        dong_code="4146310200",
        address="경기도 용인시 기흥구 구갈동",
        build_year=2020,
        total_units=999,
    )
    db.add(c)
    db.flush()
    ut = UnitType(complex_id=c.id, area_type="84", exclusive_area=deals[0][3])
    db.add(ut)
    db.flush()
    for date, price, floor, area in deals:
        db.add(Transaction(
            complex_id=c.id, unit_type_id=ut.id, price=price, floor=floor,
            deal_date=date, area=area, deal_type="중개거래", is_canceled=0,
        ))
    db.commit()


def _raw_items(deals=DEALS, areas=None, canceled=False):
    items = []
    for i, (date, price, floor, area) in enumerate(deals):
        area_str = areas[i] if areas else f"{area}"
        item = {
            "aptNm": "테스트푸르지오",
            "dealAmount": f"{price:,}",
            "excluUseAr": area_str,
            "dealYear": date[:4],
            "dealMonth": date[5:7],
            "dealDay": date[8:],
            "floor": str(floor),
            "sggCd": "41463",
            "umdCd": "10200",
            "dealingGbn": "중개거래",
        }
        if canceled:
            item["cdealType"] = "O"
            item["cdealDay"] = "26.11.25"
        items.append(item)
    return items


def test_export_hydrate_resave_roundtrip_no_duplicates(tmp_path):
    """export(면적 4자리) → hydrate → 동일 응답 재저장 시 행 수 불변(중복 0건)."""
    out_dir = tmp_path / "data"
    out_dir.mkdir()
    db_path = tmp_path / "src.db"
    engine, db = _new_db(db_path)
    try:
        _seed(db)
    finally:
        db.close()
        engine.dispose()

    export_static(db_path, out_dir)

    bucket = json.loads((out_dir / "tx_41463.json").read_text(encoding="utf-8"))
    areas = {r[5] for rows in bucket.values() for r in rows}
    assert 84.9231 in areas, f"면적 정밀도 손실: {sorted(areas)}"

    engine2, db2 = _new_db(tmp_path / "roundtrip.db")
    try:
        hydrate_db_from_snapshot(db2, out_dir)
        before = db2.query(Transaction).count()
        assert before == len(DEALS)
        saved = save_transactions(db2, "4146310200", _raw_items())
        assert saved == 0, f"재수집이 중복 INSERT됨: {saved}건"
        assert db2.query(Transaction).count() == before
    finally:
        db2.close()
        engine2.dispose()


def test_legacy_2dp_snapshot_recoll_no_duplicate(tmp_path):
    """과거 스냅샷(면적 2자리)을 복원한 DB에 API 원값(4자리)을 재저장해도 중복 0건.

    84.9231→84.92 같은 일반 반올림과, 133.295→133.29(파이썬 round의 반내림 경계) 둘 다 확인한다.
    """
    cases = [("84.92", "84.9231"), ("133.29", "133.295")]
    for i, (stored_area, api_area) in enumerate(cases):
        deals = [("2026-06-12", 90000, 41, float(stored_area))]
        db_path = tmp_path / f"src{i}.db"
        engine, db = _new_db(db_path)
        try:
            _seed(db, deals=deals)
        finally:
            db.close()
            engine.dispose()

        out_dir = tmp_path / f"data{i}"
        out_dir.mkdir()
        export_static(db_path, out_dir)

        engine2, db2 = _new_db(tmp_path / f"legacy{i}.db")
        try:
            hydrate_db_from_snapshot(db2, out_dir)
            assert db2.query(Transaction).count() == 1
            saved = save_transactions(db2, "4146310200", _raw_items(deals=deals, areas=[api_area]))
            assert saved == 0, f"2자리 면적({stored_area}) 스냅샷에서 중복 INSERT됨: {saved}건"
            assert db2.query(Transaction).count() == 1
        finally:
            db2.close()
            engine2.dispose()


def test_canceled_report_converts_existing_row_across_area_precision(tmp_path):
    """해제 신고가 면적 2자리/4자리 차이를 넘어 기존 유효 행을 해제로 전환(중복 INSERT 없음)."""
    deals = [("2026-06-12", 90000, 41, 84.92)]
    engine, db = _new_db(tmp_path / "cancel.db")
    try:
        _seed(db, deals=deals)
        saved = save_transactions(
            db, "4146310200", _raw_items(deals=deals, areas=["84.9231"], canceled=True)
        )
        assert saved == 0
        rows = db.query(Transaction).all()
        assert len(rows) == 1, f"해제 신고가 별도 행으로 적재됨: {len(rows)}행"
        assert rows[0].is_canceled == 1
        assert rows[0].cancel_day == "26.11.25"
    finally:
        db.close()
        engine.dispose()


def test_valid_and_canceled_in_same_response_prefers_canceled(tmp_path):
    """해제된 거래를 API가 정상 행과 해제 행으로 함께 내려도 유효 거래로 살아나지 않는다."""
    deals = [("2026-06-12", 90000, 41, 84.9231)]
    engine, db = _new_db(tmp_path / "resurrect.db")
    try:
        _seed(db, deals=deals)
        # 1차: 해제 신고만 도착 → 기존 유효 행이 해제로 전환(1행)
        assert save_transactions(db, "4146310200", _raw_items(deals=deals, canceled=True)) == 0
        assert db.query(Transaction).count() == 1

        # 2차: 다음 재수집 응답에 정상·해제가 같은 키로 함께 도착 → 유효 행이 되살아나면 안 된다
        batch = _raw_items(deals=deals) + _raw_items(deals=deals, canceled=True)
        assert save_transactions(db, "4146310200", batch) == 0
        rows = db.query(Transaction).all()
        assert len(rows) == 1, f"해제 거래가 유효 행으로 되살아남: {len(rows)}행"
        assert rows[0].is_canceled == 1
    finally:
        db.close()
        engine.dispose()


def test_dedupe_transactions_merges_duplicates(tmp_path):
    """중복 3벌(유효 2 + 해제 1) → 1벌로 정리, 해제 상태는 OR 병합."""
    engine, db = _new_db(tmp_path / "dup.db")
    try:
        _seed(db, deals=[("2026-06-12", 90000, 41, 84.9231)])
        cid, utid = db.query(Transaction.complex_id, Transaction.unit_type_id).first()
        for area, canceled in ((84.92, 0), (84.9231, 0), (84.9231, 1)):
            db.add(Transaction(
                complex_id=cid, unit_type_id=utid, price=90000, floor=41,
                deal_date="2026-06-12", area=area, deal_type="중개거래", is_canceled=canceled,
            ))
        db.commit()
        assert db.query(Transaction).count() == 4

        summary = dedupe_transactions(db)
        assert summary["deleted"] == 3
        rows = db.query(Transaction).all()
        assert len(rows) == 1
        assert rows[0].is_canceled == 1
    finally:
        db.close()
        engine.dispose()


def test_a4_backfill_zero_tx_roundtrip_and_molit_enabled(tmp_path, monkeypatch):
    """Phase 13-0(A-4): zero_tx_yms 왕복 복원, 당월 제외(months_expected=35), molit_enabled 최근 수집 반영."""
    from datetime import date, datetime, timedelta

    monkeypatch.delenv("MOLIT_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    out_dir = tmp_path / "data"
    out_dir.mkdir()
    db_path = tmp_path / "src.db"
    engine, db = _new_db(db_path)
    try:
        _seed(db)
        today = date.today()
        prev_y, prev_m = (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)
        prev_ym = f"{prev_y}{str(prev_m).zfill(2)}"
        db.add(CollectLog(
            dong_code="41463",
            yyyymm=prev_ym,
            count=0,
            status="ok",
            source="backfill",
            collected_at=datetime.utcnow() - timedelta(hours=2),
        ))
        db.commit()
    finally:
        db.close()
        engine.dispose()

    export_static(db_path, out_dir)
    meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["data_source"] == "local"
    assert meta["molit_enabled"] is True, "최근 3일 이내 수집 기록이 있으면 키 미설정이라도 true여야 함"
    bs = meta["backfill_status"]
    giheung = next(d for d in bs["districts"] if d["lawd_cd"] == "41463")
    assert giheung["months_expected"] == 35, f"당월 제외 직전 35개월 기준: {giheung['months_expected']}"
    assert giheung["current_month_pending"] is True
    assert prev_ym in giheung["zero_tx_yms"]
    assert giheung["zero_tx_months"] >= 1

    # hydrate 복원 시 zero_tx_yms도 CollectLog(count=0)로 복원되는지 확인
    engine2, db2 = _new_db(tmp_path / "hydrated.db")
    try:
        hydrate_db_from_snapshot(db2, out_dir)
        zero_logs = (
            db2.query(CollectLog)
            .filter(CollectLog.dong_code == "41463", CollectLog.yyyymm == prev_ym, CollectLog.count == 0)
            .all()
        )
        assert len(zero_logs) == 1, f"zero_tx_yms hydrate 실패: {len(zero_logs)}"
    finally:
        db2.close()
        engine2.dispose()


def test_a2_prediction_batch_priority_and_stale_cleanup(tmp_path):
    """Phase 13-1(A-2): 우선 단지 상한 분리 보장 및 옛 예측(stale) 자동 삭제 검증."""
    from datetime import datetime, timedelta
    from models import Prediction
    from services.predictor_light import run_light_prediction_batch

    engine, db = _new_db(tmp_path / "pred_batch.db")
    try:
        db.add(Region(sido="경기도", sigungu="용인시 기흥구", dong="구갈동", dong_code="4146310200"))
        c1 = Complex(id=1040, name="기흥역더퍼스트푸르지오", dong_code="4146310200")
        c2 = Complex(id=2001, name="일반단지A", dong_code="4146310200")
        c3 = Complex(id=2002, name="일반단지B", dong_code="4146310200")
        db.add_all([c1, c2, c3])
        db.flush()
        ut1 = UnitType(complex_id=1040, area_type="84", exclusive_area=84.92)
        ut2 = UnitType(complex_id=2001, area_type="84", exclusive_area=84.50)
        ut3 = UnitType(complex_id=2002, area_type="84", exclusive_area=84.50)
        db.add_all([ut1, ut2, ut3])
        db.flush()

        # c1(우선단지) 12건, c2 20건, c3 18건 (모두 6개월 분산)
        for cid, utid, count in ((1040, ut1.id, 12), (2001, ut2.id, 20), (2002, ut3.id, 18)):
            for i in range(count):
                m = (i % 6) + 1
                d = (i % 20) + 1
                db.add(Transaction(
                    complex_id=cid, unit_type_id=utid, price=90000 + i * 100,
                    floor=10, deal_date=f"2026-{m:02d}-{d:02d}", area=84.92,
                    deal_type="중개거래", is_canceled=0,
                ))
        # 옛 예측(stale) 1건 삽입
        db.add(Prediction(
            complex_id=9999, unit_type_id=9999, pred_12m=80000, confidence="보통",
            created_at=datetime.utcnow() - timedelta(days=30),
        ))
        db.commit()

        # top_n=1 이어도 우선단지 1040은 반드시 포함 + 일반 1개(c2) 추가 + stale(9999) 삭제
        created = run_light_prediction_batch(db, top_n=1, priority_complex_ids=(1040,))
        assert created == 2
        keys = {(p.complex_id, p.unit_type_id) for p in db.query(Prediction).all()}
        assert (1040, ut1.id) in keys, "우선 단지 1040 누락"
        assert (2001, ut2.id) in keys
        assert (9999, 9999) not in keys, "옛 예측(stale) 삭제 실패"

        # top_n=0 → 전체 자격 조합 100% 생성
        created_all = run_light_prediction_batch(db, top_n=0, priority_complex_ids=(1040,))
        assert created_all == 3
        assert db.query(Prediction).count() == 3
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    test_snapshot_files_and_schema()
    print("PASS: test_snapshot_files_and_schema")
    print("ALL 1 SNAPSHOT TESTS PASSED (round-trip tests need pytest tmp_path)")
