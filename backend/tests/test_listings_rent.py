"""전월세 호가 동시 수집·정규화·전세가율(호가)·텔레그램 요약 단위 테스트 (작업 9-7).

GEMINI_NEXT_TASKS.md 9-7 14개 필수 테스트 + 텔레그램 요약·파일 분할 검증.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import scripts.collect_listings as cl  # noqa: E402
from scripts.collect_listings import (  # noqa: E402
    LIST_FILE_MAX_BYTES,
    compute_asking_jeonse_metrics,
    fallback_listing_id,
    normalize_record,
    parse_naver_articles,
    run_collect,
)
from scripts.notify_alerts import build_consolidated_message  # noqa: E402

TODAY = datetime(2026, 12, 10, 7, 5)

TX_ROWS = [
    [1, 2401, "2026-11-20", 97000, 23, 84.92, 2, 0],
    [2, 2401, "2026-10-06", 102800, 23, 84.92, 2, 0],
    [3, 2401, "2026-09-08", 102700, 8, 84.92, 2, 0],
    [4, 2401, "2026-09-03", 94800, 7, 84.92, 2, 0],
]


def _make_out(tmp_path: Path, cids=(1040,)) -> Path:
    out = tmp_path / "data"
    (out / "complex_tx").mkdir(parents=True, exist_ok=True)
    for cid in cids:
        (out / "complex_tx" / f"{cid}.json").write_text(json.dumps(TX_ROWS), encoding="utf-8")
    (out / "meta.json").write_text(
        json.dumps({"data_latest_deal_date": "2026-12-08", "total_rents": 0}),
        encoding="utf-8",
    )
    return out


def _make_config(tmp_path: Path, sources: dict, policy: dict | None = None) -> Path:
    cfg = {
        "schema_version": 2,
        "unit_area_label": "84",
        "area_min": 82.0,
        "area_max": 87.0,
        "trade_types": {
            "sale": {"naver": "A1", "label": "매매", "default_pages": 2},
            "jeonse": {"naver": "B1", "label": "전세", "default_pages": 1},
            "monthly": {"naver": "B2", "label": "월세", "default_pages": 1},
        },
        "request_policy": {
            "max_pages_per_complex": 3,
            "max_requests_total": 160,
            "max_seconds_total": 900,
            "delay_seconds": 0.0,
            "consecutive_block_abort": 3,
            **(policy or {}),
        },
        "sources": sources,
    }
    p = tmp_path / "listing_sources.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    return p


def _manual_multi(tmp_path: Path, complexes_map: dict, collected_at: str = "2026-12-10 07:03") -> Path:
    p = tmp_path / "listings_manual.json"
    p.write_text(
        json.dumps({"source": "manual", "collected_at": collected_at, "complexes": complexes_map}, ensure_ascii=False),
        encoding="utf-8",
    )
    return p


# ── 1. 전세 파싱 ──────────────────────────────────────────────────────────────
def test_parse_jeonse_deposit():
    payload = {
        "articleList": [
            {
                "articleNo": "2400001001",
                "tradeTypeCode": "B1",
                "buildingName": "102동",
                "floorInfo": "8/37",
                "area2": 84.92,
                "dealOrWarrantPrc": "6억 8,000",
                "articleConfirmYmd": "20261207",
                "sameAddrCnt": 4,
            }
        ]
    }
    recs = parse_naver_articles(
        payload, complex_id=1040, complex_name="기흥역더퍼스트푸르지오", lo=82.0, hi=87.0, trade_type="jeonse"
    )
    assert len(recs) == 1
    r = recs[0]
    assert r["deposit"] == 68000
    assert r["monthly_rent"] == 0
    assert r["trade_type"] == "jeonse"
    assert "asking_price" not in r


# ── 2. 월세 파싱 ──────────────────────────────────────────────────────────────
def test_parse_monthly_deposit_and_rent():
    payload = {
        "articleList": [
            {
                "articleNo": "2400002001",
                "tradeTypeCode": "B2",
                "buildingName": "103동",
                "floorInfo": "12/37",
                "area2": 84.92,
                "dealOrWarrantPrc": "1억",
                "rentPrc": "110",
                "articleConfirmYmd": "20261208",
            }
        ]
    }
    recs = parse_naver_articles(
        payload, complex_id=1040, complex_name="기흥역더퍼스트푸르지오", lo=82.0, hi=87.0, trade_type="monthly"
    )
    assert len(recs) == 1
    r = recs[0]
    assert r["deposit"] == 10000
    assert r["monthly_rent"] == 110
    assert r["trade_type"] == "monthly"
    assert "asking_price" not in r


# ── 3. 기존 매매 레코드 필드 불변 ──────────────────────────────────────────────
def test_sale_record_unchanged():
    raw = {
        "articleNo": "2666162458",
        "buildingName": "102동",
        "floorInfo": "8/37",
        "area2": 84.92,
        "dealOrWarrantPrc": "9억 7,000",
        "articleConfirmYmd": "20261205",
        "sameAddrCnt": 9,
    }
    rec = normalize_record(raw, complex_id=1040, complex_name="기흥역더퍼스트푸르지오", source="naver")
    assert rec == {
        "listing_id": "2666162458",
        "complex_id": 1040,
        "complex_name": "기흥역더퍼스트푸르지오",
        "dong": "102",
        "floor": 8,
        "floor_label": "8층",
        "total_floor": 37,
        "area": 84.92,
        "area_label": "85",
        "asking_price": 97000,
        "confirmed_date": "2026-12-05",
        "realtor_count": 9,
        "source": "naver",
    }


# ── 4. fallback listing_id에 trade_type 포함 ──────────────────────────────────
def test_fallback_id_includes_trade_type():
    id_sale = fallback_listing_id(1040, "102", 8, 84.92, 70000, "8층", trade_type="sale")
    id_jeonse = fallback_listing_id(1040, "102", 8, 84.92, 70000, "8층", trade_type="jeonse")
    id_monthly = fallback_listing_id(1040, "102", 8, 84.92, 70000, "8층", trade_type="monthly", monthly_rent=50)
    assert id_sale != id_jeonse
    assert id_jeonse != id_monthly
    assert id_sale != id_monthly


# ── 5. 1회차 prev_deposit=null · 2회차 숫자 채워짐 ─────────────────────────────
def test_prev_deposit_second_run(tmp_path):
    out = _make_out(tmp_path)
    cfg = _make_config(
        tmp_path,
        {"1040": {"complex_name": "기흥역더퍼스트푸르지오", "lawd_cd": "41463", "watch": True, "enabled": True}},
    )
    day1 = {
        "1040": {
            "sale": [
                {"listing_id": "S1", "dong": "101", "floor": 10, "area": 84.92, "asking_price": 105000},
                {"listing_id": "S2", "dong": "102", "floor": 11, "area": 84.92, "asking_price": 105000},
                {"listing_id": "S3", "dong": "103", "floor": 12, "area": 84.92, "asking_price": 105000},
            ],
            "jeonse": [
                {"listing_id": "J1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 70000},
                {"listing_id": "J2", "dong": "103", "floor": 9, "area": 84.92, "deposit": 72000},
                {"listing_id": "J3", "dong": "104", "floor": 10, "area": 84.92, "deposit": 74000},
            ],
        }
    }
    run_collect(out_dir=out, config_path=cfg, source="manual", manual_path=_manual_multi(tmp_path, day1), now=TODAY)
    rent1 = json.loads((out / "list_41463_rent.json").read_text(encoding="utf-8"))
    j1_day1 = {x["listing_id"]: x for x in rent1["complexes"]["1040"]["jeonse"]["listings"]}
    assert j1_day1["J1"]["prev_deposit"] is None
    assert j1_day1["J1"]["change_pct"] is None
    assert j1_day1["J1"]["status"] == "신규"

    day2 = {
        "1040": {
            "sale": day1["1040"]["sale"],
            "jeonse": [
                {"listing_id": "J1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 68000},
                {"listing_id": "J2", "dong": "103", "floor": 9, "area": 84.92, "deposit": 72000},
                {"listing_id": "J3", "dong": "104", "floor": 10, "area": 84.92, "deposit": 74000},
            ],
        }
    }
    run_collect(
        out_dir=out,
        config_path=cfg,
        source="manual",
        manual_path=_manual_multi(tmp_path, day2, collected_at="2026-12-11 07:03"),
        now=TODAY + timedelta(days=1),
    )
    rent2 = json.loads((out / "list_41463_rent.json").read_text(encoding="utf-8"))
    j1_day2 = {x["listing_id"]: x for x in rent2["complexes"]["1040"]["jeonse"]["listings"]}
    assert j1_day2["J1"]["prev_deposit"] == 70000
    assert j1_day2["J1"]["change_amount"] == -2000
    assert j1_day2["J1"]["change_pct"] == -2.9
    assert j1_day2["J1"]["days_on_market"] == 1


# ── 6. 3% 이상 보증금 인하 → 하락 + cut_count 증가 ────────────────────────────
def test_status_cut_on_3pct(tmp_path):
    out = _make_out(tmp_path)
    cfg = _make_config(
        tmp_path,
        {"1040": {"complex_name": "기흥역더퍼스트푸르지오", "lawd_cd": "41463", "watch": True, "enabled": True}},
    )
    day1 = {
        "1040": {
            "jeonse": [
                {"listing_id": "J1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 70000},
                {"listing_id": "J2", "dong": "103", "floor": 9, "area": 84.92, "deposit": 72000},
                {"listing_id": "J3", "dong": "104", "floor": 10, "area": 84.92, "deposit": 74000},
            ]
        }
    }
    day2 = {
        "1040": {
            "jeonse": [
                {"listing_id": "J1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 67000},  # -4.3%
                {"listing_id": "J2", "dong": "103", "floor": 9, "area": 84.92, "deposit": 72000},
                {"listing_id": "J3", "dong": "104", "floor": 10, "area": 84.92, "deposit": 74000},
            ]
        }
    }
    run_collect(out_dir=out, config_path=cfg, source="manual", manual_path=_manual_multi(tmp_path, day1), now=TODAY)
    run_collect(
        out_dir=out,
        config_path=cfg,
        source="manual",
        manual_path=_manual_multi(tmp_path, day2),
        now=TODAY + timedelta(days=1),
    )
    rent2 = json.loads((out / "list_41463_rent.json").read_text(encoding="utf-8"))
    j_items = {x["listing_id"]: x for x in rent2["complexes"]["1040"]["jeonse"]["listings"]}
    assert j_items["J1"]["status"] == "하락"
    assert j_items["J1"]["change_pct"] <= -3.0

    idx = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert idx["complexes"]["1040"]["rent"]["jeonse"]["cut_count"] == 1


# ── 7. 보증금 동일·월세 110→100 인하 추적 ────────────────────────────────────
def test_monthly_rent_cut_tracked(tmp_path):
    out = _make_out(tmp_path)
    cfg = _make_config(
        tmp_path,
        {"1040": {"complex_name": "기흥역더퍼스트푸르지오", "lawd_cd": "41463", "watch": True, "enabled": True}},
    )
    day1 = {
        "1040": {
            "monthly": [
                {"listing_id": "M1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 10000, "monthly_rent": 110},
            ]
        }
    }
    day2 = {
        "1040": {
            "monthly": [
                {"listing_id": "M1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 10000, "monthly_rent": 100},
            ]
        }
    }
    run_collect(out_dir=out, config_path=cfg, source="manual", manual_path=_manual_multi(tmp_path, day1), now=TODAY)
    run_collect(
        out_dir=out,
        config_path=cfg,
        source="manual",
        manual_path=_manual_multi(tmp_path, day2),
        now=TODAY + timedelta(days=1),
    )
    rent2 = json.loads((out / "list_41463_rent.json").read_text(encoding="utf-8"))
    m1 = rent2["complexes"]["1040"]["monthly"]["listings"][0]
    assert m1["status"] == "하락"
    assert m1["change_pct"] == 0.0
    assert m1["rent_change_amount"] == -10
    assert m1["rent_change_pct"] == -9.1

    idx = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert idx["complexes"]["1040"]["rent"]["monthly"]["rent_cut_count"] == 1


# ── 8. 호가 기준 전세가율·갭 산식 ────────────────────────────────────────────
def test_jeonse_ratio_math():
    ratio, gap, basis = compute_asking_jeonse_metrics(
        sale_count=5,
        sale_median=105000,
        jeonse_count=4,
        jeonse_median=75000,
        as_of="2026-12-10",
        source="naver_land_browser",
    )
    assert ratio == 71.4
    assert gap == 30000
    assert basis["sale_median_asking"] == 105000
    assert basis["jeonse_median_deposit"] == 75000


# ── 9. 전세 표본 3건 미만 → null ─────────────────────────────────────────────
def test_ratio_null_when_sample_lt_3():
    ratio, gap, _ = compute_asking_jeonse_metrics(
        sale_count=5, sale_median=105000, jeonse_count=2, jeonse_median=75000
    )
    assert ratio is None
    assert gap is None


# ── 10. 매매 표본 없음 → null (0 금지) ───────────────────────────────────────
def test_ratio_null_when_sale_missing():
    ratio, gap, _ = compute_asking_jeonse_metrics(
        sale_count=0, sale_median=None, jeonse_count=5, jeonse_median=75000
    )
    assert ratio is None
    assert gap is None


# ── 11. B1만 실패 → 전세 stale:true 이전값 유지, 월세는 정상 갱신 ──────────────
def test_partial_failure_keeps_prev_rent(tmp_path, monkeypatch):
    out = _make_out(tmp_path)
    cfg = _make_config(
        tmp_path,
        {
            "1040": {
                "complex_name": "기흥역더퍼스트푸르지오",
                "lawd_cd": "41463",
                "naver_complex_no": "109893",
                "watch": True,
                "enabled": True,
            }
        },
    )
    day1 = {
        "1040": {
            "sale": [
                {"listing_id": "S1", "dong": "101", "floor": 10, "area": 84.92, "asking_price": 105000},
                {"listing_id": "S2", "dong": "102", "floor": 11, "area": 84.92, "asking_price": 105000},
                {"listing_id": "S3", "dong": "103", "floor": 12, "area": 84.92, "asking_price": 105000},
            ],
            "jeonse": [
                {"listing_id": "J1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 70000},
                {"listing_id": "J2", "dong": "103", "floor": 9, "area": 84.92, "deposit": 72000},
                {"listing_id": "J3", "dong": "104", "floor": 10, "area": 84.92, "deposit": 74000},
            ],
            "monthly": [
                {"listing_id": "M1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 10000, "monthly_rent": 110},
            ],
        }
    }
    run_collect(out_dir=out, config_path=cfg, source="manual", manual_path=_manual_multi(tmp_path, day1), now=TODAY)

    def fake_fetch(complex_no, *, complex_id, complex_name, policy, lo, hi, sleep, trade_type="sale", max_pages=None):
        if trade_type == "sale":
            return [
                normalize_record(
                    {"listing_id": f"S{i}", "dong": "101", "floor": 10 + i, "area": 84.92, "asking_price": 105000},
                    complex_id=complex_id,
                    complex_name=complex_name,
                    source="naver",
                    trade_type="sale",
                )
                for i in (1, 2, 3)
            ], None, 1
        if trade_type == "jeonse":
            return [], "TimeoutError", 1
        return [
            normalize_record(
                {"listing_id": "M1", "dong": "102", "floor": 8, "area": 84.92, "deposit": 10000, "monthly_rent": 105},
                complex_id=complex_id,
                complex_name=complex_name,
                source="naver",
                trade_type="monthly",
            )
        ], None, 1

    monkeypatch.setattr(cl, "fetch_naver_complex", fake_fetch)
    res = run_collect(
        out_dir=out,
        config_path=cfg,
        source="naver",
        now=TODAY + timedelta(days=1),
        sleep=lambda _s: None,
    )
    assert res["available"] is True
    rent2 = json.loads((out / "list_41463_rent.json").read_text(encoding="utf-8"))
    j_block = rent2["complexes"]["1040"]["jeonse"]
    m_block = rent2["complexes"]["1040"]["monthly"]
    assert j_block["stale"] is True
    assert j_block["median_deposit"] == 72000  # 이전 값 유지
    assert m_block["stale"] is False
    assert m_block["min_monthly_rent"] == 105  # 월세는 정상 갱신


# ── 12. 429 3연속 → partial=True, 성공분 저장, 이후 요청 0 ────────────────────
def test_blocked_aborts_after_3(tmp_path, monkeypatch):
    cids = (1040, 17, 33, 37, 96)
    out = _make_out(tmp_path, cids=cids)
    sources = {
        str(cid): {
            "complex_name": f"단지{cid}",
            "lawd_cd": "41463",
            "naver_complex_no": str(100000 + cid),
            "watch": True,
            "enabled": True,
        }
        for cid in cids
    }
    cfg = _make_config(tmp_path, sources, policy={"consecutive_block_abort": 3})

    called_cids: list[int] = []

    def fake_fetch(complex_no, *, complex_id, complex_name, policy, lo, hi, sleep, trade_type="sale", max_pages=None):
        called_cids.append(complex_id)
        if complex_id == 1040:
            if trade_type == "sale":
                return [
                    normalize_record(
                        {"listing_id": f"S{i}", "dong": "101", "floor": 5 + i, "area": 84.92, "asking_price": 100000},
                        complex_id=complex_id,
                        complex_name=complex_name,
                        source="naver",
                        trade_type="sale",
                    )
                    for i in (1, 2, 3)
                ], None, 1
            return [
                normalize_record(
                    {"listing_id": f"{trade_type[0]}{i}", "dong": "101", "floor": 5 + i, "area": 84.92, "deposit": 70000, "monthly_rent": 100 if trade_type == "monthly" else 0},
                    complex_id=complex_id,
                    complex_name=complex_name,
                    source="naver",
                    trade_type=trade_type,
                )
                for i in (1, 2, 3)
            ], None, 1
        return [], "HTTP 429", 1

    monkeypatch.setattr(cl, "fetch_naver_complex", fake_fetch)
    res = run_collect(
        out_dir=out,
        config_path=cfg,
        source="naver",
        now=TODAY,
        sleep=lambda _s: None,
    )
    assert res["partial"] is True
    assert res["blocked_at"] == "37"
    assert 96 not in called_cids  # 3연속(17, 33, 37) 차단 이후 96은 요청 0
    # 성공한 1040 데이터는 정상 저장됨
    idx = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert "1040" in idx["complexes"]
    assert idx["complexes"]["1040"]["count"] == 3


# ── 13. 15단지 기준 list_41463_rent.json ≤ 250KB ─────────────────────────────
def test_rent_file_size_cap(tmp_path):
    cids = list(range(1001, 1016))  # 15 complexes
    out = _make_out(tmp_path, cids=cids)
    sources = {
        str(cid): {
            "complex_name": f"기흥확장단지{cid}",
            "lawd_cd": "41463",
            "watch": cid < 1007,
            "enabled": True,
        }
        for cid in cids
    }
    cfg = _make_config(tmp_path, sources)
    complexes_map = {}
    for cid in cids:
        complexes_map[str(cid)] = {
            "sale": [
                {"listing_id": f"S{cid}_{i}", "dong": f"{100 + i % 5}", "floor": 3 + i, "total_floor": 30,
                 "area": 84.92, "asking_price": 95000 + i * 500, "confirmed_date": "2026-12-09", "realtor_count": 3}
                for i in range(12)
            ],
            "jeonse": [
                {"listing_id": f"J{cid}_{i}", "dong": f"{100 + i % 5}", "floor": 3 + i, "total_floor": 30,
                 "area": 84.92, "deposit": 65000 + i * 500, "confirmed_date": "2026-12-09", "realtor_count": 2}
                for i in range(12)
            ],
            "monthly": [
                {"listing_id": f"M{cid}_{i}", "dong": f"{100 + i % 5}", "floor": 3 + i, "total_floor": 30,
                 "area": 84.92, "deposit": 10000 + i * 1000, "monthly_rent": 100 + i * 5, "confirmed_date": "2026-12-09", "realtor_count": 2}
                for i in range(12)
            ],
        }
    res = run_collect(
        out_dir=out,
        config_path=cfg,
        source="manual",
        manual_path=_manual_multi(tmp_path, complexes_map),
        now=TODAY,
    )
    assert res["available"] is True
    assert res["rent_available"] is True
    rent_size = (out / "list_41463_rent.json").stat().st_size
    assert rent_size <= LIST_FILE_MAX_BYTES
    # 매매 파일 분할 확인: watch=true → list_41463.json, watch=false → list_41463_b.json
    list_a = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    list_b = json.loads((out / "list_41463_b.json").read_text(encoding="utf-8"))
    assert len(list_a["complexes"]) == 6
    assert len(list_b["complexes"]) == 9
    idx = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert idx["complexes"]["1001"]["listings_file"] == "list_41463.json"
    assert idx["complexes"]["1010"]["listings_file"] == "list_41463_b.json"
    assert idx["complexes"]["1010"]["rent_listings_file"] == "list_41463_rent.json"


# ── 14. --source none → 전월세 available:false + 매매 동작 불변 ───────────────
def test_source_none_rent_available_false(tmp_path):
    out = _make_out(tmp_path)
    cfg = _make_config(
        tmp_path,
        {"1040": {"complex_name": "기흥역더퍼스트푸르지오", "lawd_cd": "41463", "watch": True, "enabled": True}},
    )
    res = run_collect(out_dir=out, config_path=cfg, source="none", now=TODAY)
    assert res["available"] is False
    assert res["rent_available"] is False

    sale_f = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    rent_f = json.loads((out / "list_41463_rent.json").read_text(encoding="utf-8"))
    idx_f = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert sale_f["available"] is False
    assert rent_f["available"] is False
    assert idx_f["available"] is False


# ── 15. 텔레그램 매물 알림 전세 요약 1줄 (작업 9-3) ──────────────────────────
def test_telegram_jeonse_summary_line_and_sample_guard():
    listing_items = [
        {
            "alert_type": "LISTING_BARGAIN",
            "listing_id": f"L{i}",
            "complex_id": cid,
            "complex_name": cname,
            "unit_type_label": "84",
            "dong": "102",
            "floor": 8 + i,
            "price": 97000,
            "status": "신규",
            "is_bargain": True,
            "gap_pct": -3.0,
        }
        for i, (cid, cname) in enumerate([
            (1040, "기흥역더퍼스트푸르지오"),
            (17, "기흥역센트럴푸르지오"),
            (33, "기흥역파크푸르지오"),
            (37, "기흥역 롯데캐슬 레이시티"),
        ])
    ]
    listings_index = {
        "available": True,
        "complexes": {
            "1040": {
                "complex_name": "기흥역더퍼스트푸르지오",
                "rent": {"jeonse": {"count": 7, "min_deposit": 68000, "median_deposit": 72000}},
                "jeonse_ratio_asking_pct": 71.0,
                "gap_asking_manwon": 28000,
            },
            "17": {
                "complex_name": "기흥역센트럴푸르지오",
                "rent": {"jeonse": {"count": 2, "min_deposit": 75000, "median_deposit": 76000}},
                "jeonse_ratio_asking_pct": None,
                "gap_asking_manwon": None,
            },
            "33": {
                "complex_name": "기흥역파크푸르지오",
                "rent": {"jeonse": {"count": 4, "min_deposit": 66000, "median_deposit": 69000}},
                "jeonse_ratio_asking_pct": 63.0,
                "gap_asking_manwon": 41000,
            },
            "37": {
                "complex_name": "기흥역 롯데캐슬 레이시티",
                "rent": {"jeonse": {"count": 5, "min_deposit": 65000, "median_deposit": 67000}},
                "jeonse_ratio_asking_pct": 68.0,
                "gap_asking_manwon": 32000,
            },
        },
    }
    msg = build_consolidated_message(
        listing_items,
        generated_at="2026-12-10 07:05",
        listings_index=listings_index,
        meta={"total_rents": 0},
    )
    assert "· 기흥역더퍼스트푸르지오 전세 6.8억 · 전세가율(호가) 71% · 갭(호가) 2.8억 (호가 기준)" in msg
    assert "· 기흥역센트럴푸르지오 전세 호가 표본 부족(2건) (호가 기준)" in msg
    assert "· 외 1단지" in msg
    # 표본 부족 단지에 0%·0원으로 채우지 않는다
    assert "전세가율(호가) 0%" not in msg
    assert "갭(호가) 0" not in msg


# ── 16. 삭제 후 재등록된 동일 listing_id 중복 방지 ─────────────────────────────
def test_relisted_removed_listing_id_not_duplicated():
    prev_block = {
        "listings": [
            {
                "listing_id": "J-RELIST-1",
                "trade_type": "jeonse",
                "dong": "101",
                "floor": 10,
                "floor_label": "10층",
                "area": 84.92,
                "deposit": 68000,
                "monthly_rent": 0,
                "status": "삭제",
                "first_seen": "2026-12-07",
                "last_seen": "2026-12-09",
            }
        ]
    }
    fresh = [
        normalize_record(
            {"listing_id": "J-RELIST-1", "dong": "101", "floor": 10, "area": 84.92, "deposit": 68000},
            complex_id=1040,
            complex_name="기흥역더퍼스트푸르지오",
            source="naver",
            trade_type="jeonse",
        )
    ]
    merged, newly_removed = cl.merge_rent_complex("1040", "jeonse", fresh, prev_block, "2026-12-10")
    ids = [m["listing_id"] for m in merged]
    assert ids == ["J-RELIST-1"]
    assert merged[0]["status"] == "신규"
    assert newly_removed == 0


# ── 17. 확장 후보 선정 스크립트 (해제·직거래·기존 6단지 제외 · 12개월·82~87㎡ 필터) ──
def test_select_expansion_complexes_sqlite_and_snapshot(tmp_path):
    import sqlite3
    from scripts.select_expansion_complexes import select_expansion_complexes

    # 1) SQLite 경로 검증
    db_path = tmp_path / "test.db"
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE complexes (id INTEGER PRIMARY KEY, name TEXT, dong_code TEXT, address TEXT, build_year INTEGER);
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY, complex_id INTEGER, deal_date TEXT,
            price INTEGER, floor INTEGER, area REAL, deal_type TEXT, is_canceled INTEGER
        );
        INSERT INTO complexes VALUES (1040, '기흥역더퍼스트푸르지오', '4146310200', '기흥역로', 2018);
        INSERT INTO complexes VALUES (84, '블루밍구성더센트럴', '4146311300', '연원로42번길', 2000);
        INSERT INTO complexes VALUES (13, '용인기흥효성해링턴플레이스', '4146311100', '덕영대로2077번길', 2019);
        INSERT INTO complexes VALUES (999, '수지단지', '4146510100', '풍덕천로', 2015);

        -- watch 6단지(1040): 제외돼야 함
        INSERT INTO transactions VALUES (1, 1040, '2026-11-01', 100000, 10, 84.92, '중개거래', 0);
        INSERT INTO transactions VALUES (2, 1040, '2026-10-01', 100000, 11, 84.92, '중개거래', 0);
        -- 84: 유효 3건 + 해제 1건 + 직거래 1건 + 59㎡ 1건 + 13개월 전 1건 → 최종 3건
        INSERT INTO transactions VALUES (3, 84, '2026-11-10', 80000, 5, 84.82, '중개거래', 0);
        INSERT INTO transactions VALUES (4, 84, '2026-06-10', 81000, 6, 84.82, '중개거래', 0);
        INSERT INTO transactions VALUES (5, 84, '2026-01-10', 79000, 7, 84.82, '', 0);
        INSERT INTO transactions VALUES (6, 84, '2026-11-11', 80000, 8, 84.82, '중개거래', 1);
        INSERT INTO transactions VALUES (7, 84, '2026-11-12', 80000, 9, 84.82, '직거래', 0);
        INSERT INTO transactions VALUES (8, 84, '2026-11-13', 60000, 9, 59.99, '중개거래', 0);
        INSERT INTO transactions VALUES (9, 84, '2025-10-01', 78000, 9, 84.82, '중개거래', 0);
        -- 13: 유효 1건
        INSERT INTO transactions VALUES (10, 13, '2026-11-05', 90000, 12, 84.92, '중개거래', 0);
        -- 다른 구(41465): 제외돼야 함
        INSERT INTO transactions VALUES (11, 999, '2026-11-05', 90000, 12, 84.92, '중개거래', 0);
        """
    )
    con.close()

    res_db = select_expansion_complexes(
        lawd="41463", min_area=82.0, max_area=87.0, months=12, limit=10, db_path=db_path, ref_date="2026-12-08"
    )
    assert [r["complex_id"] for r in res_db] == [84, 13]
    assert res_db[0]["tx_count_12m"] == 3
    assert res_db[0]["rank"] == 1
    assert res_db[1]["tx_count_12m"] == 1
    assert res_db[1]["rank"] == 2

    # 2) 정적 스냅샷 폴백 검증
    snap_dir = tmp_path / "snap"
    snap_dir.mkdir()
    (snap_dir / "meta.json").write_text(json.dumps({"data_latest_deal_date": "2026-12-08"}), encoding="utf-8")
    (snap_dir / "complexes.json").write_text(
        json.dumps([
            {"id": 1040, "name": "기흥역더퍼스트푸르지오", "dong_code": "4146310200", "address": "기흥역로", "build_year": 2018},
            {"id": 84, "name": "블루밍구성더센트럴", "dong_code": "4146311300", "address": "연원로42번길", "build_year": 2000},
            {"id": 13, "name": "용인기흥효성해링턴플레이스", "dong_code": "4146311100", "address": "덕영대로2077번길", "build_year": 2019},
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    (snap_dir / "tx_41463.json").write_text(
        json.dumps({
            "1040": [[1, 1, "2026-11-01", 100000, 10, 84.92, 2, 0]],
            "84": [
                [2, 1, "2026-11-10", 80000, 5, 84.82, 2, 0],
                [3, 1, "2026-11-11", 80000, 6, 84.82, 1, 0],  # 직거래 제외
                [4, 1, "2026-11-12", 80000, 7, 84.82, 2, 1],  # 해제 제외
            ],
            "13": [
                [5, 1, "2026-11-05", 90000, 12, 84.92, 2, 0],
                [6, 1, "2026-10-05", 89000, 11, 84.92, 0, 0],
            ],
        }),
        encoding="utf-8",
    )
    res_snap = select_expansion_complexes(
        lawd="41463", min_area=82.0, max_area=87.0, months=12, limit=10, db_path=tmp_path / "missing.db", data_dir=snap_dir
    )
    assert [r["complex_id"] for r in res_snap] == [13, 84]
    assert res_snap[0]["tx_count_12m"] == 2
    assert res_snap[1]["tx_count_12m"] == 1


# ── 18. config/listing_sources.json 확장 단지 예산·매핑 계약 검증 (작업 9-5) ──
def test_listing_sources_expansion_budget_and_contract():
    cfg_path = Path(__file__).resolve().parents[2] / "config" / "listing_sources.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    sources = cfg["sources"]
    policy = cfg["request_policy"]
    tcfg = cfg["trade_types"]

    watch_enabled = [k for k, v in sources.items() if v.get("watch") is True and v.get("enabled") is True]
    exp_enabled = [k for k, v in sources.items() if v.get("watch") is False and v.get("enabled") is True]
    assert set(watch_enabled) == {"1040", "17", "33", "37", "96", "36"}
    assert 12 <= len(exp_enabled) <= 20

    # 모든 활성 단지는 수동 확인된 naver_complex_no 보유
    for cid in watch_enabled + exp_enabled:
        assert sources[cid].get("naver_complex_no"), f"complex {cid} missing naver_complex_no"

    # 최대 요청 예산 검산: (단지당 페이지 진입 1회 + sale/jeonse/monthly 페이지 수) 합계 <= max_requests_total(160)
    total_budget = 0
    for cid in watch_enabled + exp_enabled:
        pages = sources[cid].get("pages") or {}
        req_per_c = 1 + sum(
            int(pages.get(tt, tcfg[tt]["default_pages"]))
            for tt in ("sale", "jeonse", "monthly")
        )
        total_budget += req_per_c
    assert total_budget <= int(policy["max_requests_total"])

