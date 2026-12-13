"""호가 변동 이력(listings_history.json) · 재등장 감지 · 전세가율 변화 단위 테스트 (작업 10-B).

검증 항목:
1. append / 같은 as_of 덮어쓰기 / 70일 입력 시 최근 60일만 최신순 유지
2. 월세 0건 등 표본 없는 지표는 0이 아니라 null 유지 (실제 listings_history.json 계약 포함)
3. 재등장(relisting) 14일 경계 판정 (last_seen 10일 전 True · 20일 전 False)
4. 전세가율 변화(compute_jeonse_ratio_change): 직전 점 없음 → delta None, 3%p 차이 → +3.0
5. Playwright 수집기에서 history append 실패 시에도 수집 결과 유지 + 경고 로그 1줄
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.collect_listings import (  # noqa: E402
    HISTORY_MAX_DAYS,
    append_listings_history,
    build_history_day_entry,
    build_listing_alerts,
    compute_jeonse_ratio_change,
    is_relisting,
    merge_complex,
    merge_history_days,
)


def _sample_index(as_of: str = "2026-12-10", *, sale_med: int = 110000, ratio: float | None = 60.9) -> dict:
    return {
        "available": True,
        "generated_at": f"{as_of} 07:12",
        "source": "naver_land_browser",
        "unit_area": 84,
        "complexes": {
            "1040": {
                "complex_name": "기흥역더퍼스트푸르지오",
                "unit_area": 84,
                "count": 28,
                "median_asking": sale_med,
                "bargain_count": 2,
                "new_count": 3,
                "cut_count": 1,
                "removed_count": 2,
                "relisting_count": 1,
                "as_of": as_of,
                "jeonse_ratio_asking_pct": ratio,
                "rent": {
                    "jeonse": {"count": 3, "median_deposit": 67000},
                    "monthly": {"count": 0, "median_deposit": None, "median_monthly_rent": None},
                },
            },
            "33": {
                "complex_name": "기흥역파크푸르지오",
                "unit_area": 84,
                "count": 21,
                "median_asking": 106000,
                "bargain_count": 1,
                "new_count": 0,
                "cut_count": 0,
                "removed_count": 0,
                "relisting_count": 0,
                "as_of": as_of,
                "jeonse_ratio_asking_pct": None,
                "rent": {
                    "jeonse": {"count": 2, "median_deposit": 64500},
                    "monthly": {"count": 2, "median_deposit": 25000, "median_monthly_rent": 240},
                },
            },
        },
    }


def test_history_overwrite_same_day_and_cap_60_days_newest_first():
    """같은 as_of 2번 → 점 1개 덮어쓰기 · 70일 입력 → 60일만 남고 최신이 앞."""
    d1_a = build_history_day_entry(_sample_index("2026-12-10", sale_med=110000))
    d1_b = build_history_day_entry(_sample_index("2026-12-10", sale_med=108000))
    hist = merge_history_days(None, d1_a, generated_at="2026-12-10 07:10")
    hist = merge_history_days(hist, d1_b, generated_at="2026-12-10 07:20")
    assert hist["schema"] == 1
    assert len(hist["days"]) == 1
    assert hist["summary"] == {"latest": "2026-12-10", "days": 1}
    assert hist["days"][0]["complexes"]["1040"]["sale"]["median_asking"] == 108000

    # 70일 누적 → 60일만 남고 최신 날짜가 인덱스 0
    base = date(2026, 10, 1)
    acc = None
    for i in range(70):
        ymd = (base + timedelta(days=i)).isoformat()
        entry = build_history_day_entry(_sample_index(ymd, sale_med=100000 + i * 100))
        acc = merge_history_days(acc, entry, generated_at=f"{ymd} 07:10")

    assert len(acc["days"]) == HISTORY_MAX_DAYS == 60
    expected_latest = (base + timedelta(days=69)).isoformat()
    expected_oldest = (base + timedelta(days=10)).isoformat()
    assert acc["days"][0]["as_of"] == expected_latest
    assert acc["days"][-1]["as_of"] == expected_oldest
    assert acc["summary"] == {"latest": expected_latest, "days": 60}
    # 내림차순 정렬 확인
    as_ofs = [d["as_of"] for d in acc["days"]]
    assert as_ofs == sorted(as_ofs, reverse=True)


def test_history_keeps_null_for_zero_monthly_and_real_snapshot_contract(tmp_path):
    """월세 0건 단지는 median_monthly_rent=None(0 금지) + 실제 listings_history.json 구조 계약 검증.

    실제 데이터 값(예: 특정 단지의 월세 건수)은 수집 결과에 따라 매일 바뀌므로 값 자체를
    단언하지 않고, "count == 0 → null · count > 0 → null 아닌 양수"라는 구조적 계약만 검증한다.
    """
    idx = _sample_index("2026-12-10")
    # 0이 들어와도 count=0이면 null 강제
    idx["complexes"]["1040"]["rent"]["monthly"] = {"count": 0, "median_deposit": 0, "median_monthly_rent": 0}
    (tmp_path / "listings_index.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")

    hist = append_listings_history(tmp_path)
    assert hist is not None
    day = hist["days"][0]["complexes"]
    c1040 = day["1040"]
    assert c1040["monthly"]["count"] == 0
    assert c1040["monthly"]["median_deposit"] is None
    assert c1040["monthly"]["median_monthly_rent"] is None
    # count > 0이면 null로 지우지 않고 실제 값을 유지 (33: 월세 2건)
    c33 = day["33"]
    assert c33["monthly"]["count"] == 2
    assert c33["monthly"]["median_deposit"] == 25000
    assert c33["monthly"]["median_monthly_rent"] == 240
    assert c33["jeonse_ratio_asking_pct"] is None

    # 실제 저장소 frontend/public/data/listings_history.json 구조 계약 확인
    repo_root = Path(__file__).resolve().parents[2]
    real_hist_path = repo_root / "frontend" / "public" / "data" / "listings_history.json"
    real_idx_path = repo_root / "frontend" / "public" / "data" / "listings_index.json"
    assert real_hist_path.exists()
    real_hist = json.loads(real_hist_path.read_text(encoding="utf-8"))
    real_idx = json.loads(real_idx_path.read_text(encoding="utf-8"))
    assert real_hist["schema"] == 1
    assert real_hist["summary"]["days"] >= 1
    latest_day = real_hist["days"][0]
    assert set(latest_day["complexes"].keys()) == set(real_idx["complexes"].keys())
    assert len(latest_day["complexes"]) >= 1

    checked_with_samples = 0
    for cid, c in latest_day["complexes"].items():
        # (블록, 지표 키, 허용 하한) — 월세 보증금만 0원(보증금 없는 월세)이 가능하다.
        for label, key, floor in (
            ("sale", "median_asking", 1),
            ("jeonse", "median_deposit", 1),
            ("monthly", "median_deposit", 0),
        ):
            block = c[label]
            assert isinstance(block.get("count"), int) and block["count"] >= 0, f"{cid} {label} count"
            if block["count"] == 0:
                assert block[key] is None, f"{cid} {label}: count 0인데 {key}={block[key]!r} (null이어야 함)"
            else:
                assert isinstance(block[key], (int, float)) and not isinstance(block[key], bool), f"{cid} {label}: {key}={block[key]!r}"
                assert block[key] >= floor, f"{cid} {label}: count>0인데 {key}={block[key]!r}"
                checked_with_samples += 1
        m = c["monthly"]
        if m["count"] == 0:
            assert m["median_monthly_rent"] is None
        else:
            assert isinstance(m["median_monthly_rent"], (int, float)) and m["median_monthly_rent"] > 0
            checked_with_samples += 1
        ratio = c["jeonse_ratio_asking_pct"]
        assert ratio is None or (isinstance(ratio, (int, float)) and not isinstance(ratio, bool))

    # 표본이 있는 지표는 최소 한 번은 검증돼야 한다(전부 null로 비어 계약이 무력화되지 않도록)
    assert checked_with_samples >= 1


def test_relisting_14_day_boundary_and_merge_flag():
    """재등장 판정: last_seen 10일 전 True · 14일 전 True · 20일 전 False."""
    today = "2026-12-20"
    removed_10d = {"listing_id": "L1", "complex_id": 1040, "status": "삭제", "last_seen": "2026-12-10", "asking_price": 100000}
    removed_14d = {"listing_id": "L2", "complex_id": 1040, "status": "삭제", "last_seen": "2026-12-06", "asking_price": 100000}
    removed_20d = {"listing_id": "L3", "complex_id": 1040, "status": "삭제", "last_seen": "2026-11-30", "asking_price": 100000}
    active_item = {"listing_id": "L4", "complex_id": 1040, "status": "유지", "last_seen": "2026-12-19", "asking_price": 100000}

    assert is_relisting(removed_10d, today) is True
    assert is_relisting(removed_14d, today) is True
    assert is_relisting(removed_20d, today) is False
    assert is_relisting(active_item, today) is False
    assert is_relisting(None, today) is False

    # merge_complex에서 relisting bool이 정확히 붙는지 확인
    prev_map = {"L1": removed_10d, "L3": removed_20d}
    fresh = [
        {"listing_id": "L1", "complex_id": 1040, "complex_name": "단지", "dong": "101", "floor": 10, "area": 84.9, "asking_price": 99000},
        {"listing_id": "L3", "complex_id": 1040, "complex_name": "단지", "dong": "102", "floor": 12, "area": 84.9, "asking_price": 99000},
    ]
    merged, _ = merge_complex("1040", fresh, prev_map, today)
    by_id = {m["listing_id"]: m for m in merged}
    assert by_id["L1"]["relisting"] is True
    assert by_id["L1"]["status"] == "신규"
    assert by_id["L3"]["relisting"] is False


def test_jeonse_ratio_change_null_and_delta():
    """전세가율 변화: 직전 점 없음 → delta None · 있고 3%p 차이 → +3.0."""
    # 직전 점 없음(오늘 점만 존재)
    hist_one = {
        "schema": 1,
        "days": [
            {"as_of": "2026-12-10", "complexes": {"1040": {"jeonse_ratio_asking_pct": 61.0}}},
        ],
    }
    res_none = compute_jeonse_ratio_change(hist_one, "1040", 61.0, current_as_of="2026-12-10")
    assert res_none["jeonse_ratio_pct"] == 61.0
    assert res_none["jeonse_ratio_prev_pct"] is None
    assert res_none["jeonse_ratio_delta_pct"] is None

    # 직전 점 존재(3%p 상승)
    hist_two = {
        "schema": 1,
        "days": [
            {"as_of": "2026-12-10", "complexes": {"1040": {"jeonse_ratio_asking_pct": 61.0}}},
            {"as_of": "2026-12-03", "complexes": {"1040": {"jeonse_ratio_asking_pct": 58.0}}},
        ],
    }
    res_delta = compute_jeonse_ratio_change(hist_two, "1040", 61.0, current_as_of="2026-12-10")
    assert res_delta["jeonse_ratio_pct"] == 61.0
    assert res_delta["jeonse_ratio_prev_pct"] == 58.0
    assert res_delta["jeonse_ratio_delta_pct"] == 3.0

    # 현재 전세가율 None(표본 부족) → 모두 None
    res_missing = compute_jeonse_ratio_change(hist_two, "1040", None, current_as_of="2026-12-10")
    assert res_missing == {
        "jeonse_ratio_pct": None,
        "jeonse_ratio_prev_pct": None,
        "jeonse_ratio_delta_pct": None,
    }


def test_build_listing_alerts_includes_relisting_dom_and_jeonse_delta(tmp_path):
    """알림 항목에 relisting·days_on_market·jeonse_ratio_* 키가 기존 키와 함께 채워진다."""
    (tmp_path / "listings_index.json").write_text(
        json.dumps({
            "available": True,
            "complexes": {
                "1040": {
                    "complex_name": "기흥역더퍼스트푸르지오",
                    "unit_area": 84,
                    "watch": True,
                    "listings_file": "list_41463.json",
                    "as_of": "2026-12-10",
                    "jeonse_ratio_asking_pct": 60.9,
                }
            },
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    (tmp_path / "list_41463.json").write_text(
        json.dumps({
            "available": True,
            "complexes": {
                "1040": {
                    "complex_name": "기흥역더퍼스트푸르지오",
                    "as_of": "2026-12-10",
                    "listings": [{
                        "listing_id": "L-CUT-1",
                        "dong": "102",
                        "floor": 8,
                        "floor_label": "8층",
                        "area_label": "84",
                        "asking_price": 108500,
                        "prev_asking_price": 110000,
                        "change_amount": -1500,
                        "change_pct": -1.4,
                        "gap_pct": 5.6,
                        "status": "하락",
                        "relisting": True,
                        "days_on_market": 12,
                        "is_bargain": False,
                        "summary_opinion": None,
                    }],
                }
            },
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    (tmp_path / "listings_history.json").write_text(
        json.dumps({
            "schema": 1,
            "days": [
                {"as_of": "2026-12-10", "complexes": {"1040": {"jeonse_ratio_asking_pct": 60.9}}},
                {"as_of": "2026-12-03", "complexes": {"1040": {"jeonse_ratio_asking_pct": 58.2}}},
            ],
        }),
        encoding="utf-8",
    )
    wt = tmp_path / "watch_targets.json"
    wt.write_text("[]", encoding="utf-8")

    alerts = build_listing_alerts(tmp_path, watch_targets_path=wt, complex_lawd_map={1040: "41463"})
    assert len(alerts) == 1
    a = alerts[0]
    assert a["alert_type"] == "LISTING_PRICE_CUT"
    assert a["change_amount"] == -1500
    assert a["change_pct"] == -1.4
    assert a["relisting"] is True
    assert a["days_on_market"] == 12
    assert a["jeonse_ratio_pct"] == 60.9
    assert a["jeonse_ratio_prev_pct"] == 58.2
    assert a["jeonse_ratio_delta_pct"] == 2.7


def test_playwright_main_keeps_result_when_history_append_fails(tmp_path, monkeypatch, capsys):
    """history append가 실패해도 수집 결과(exit 0)는 유지되고 stderr에 경고 로그 1줄이 남는다."""
    import scripts.collect_listings_playwright as pw

    monkeypatch.setattr(
        pw,
        "run_collect",
        lambda **kwargs: {"available": True, "type_summary": {"sale": {"ok": 1, "fail": 0}}, "requests": 1, "partial": False},
    )

    def _boom(_out):
        raise OSError("disk full")

    monkeypatch.setattr(pw, "append_listings_history", _boom)

    rc = pw.main(["--out", str(tmp_path)])
    assert rc == 0
    captured = capsys.readouterr()
    assert "경고: listings_history.json 갱신 실패" in captured.err
    assert '"history_updated": false' in captured.out


def test_notify_price_cut_fragments_three_cases():
    """알림 문구: 인하 폭·재등장·등록일 조각이 값이 있을 때만 붙는다(3케이스, '—' 미사용)."""
    from scripts.notify_alerts import format_listing_line

    base = {
        "alert_type": "LISTING_PRICE_CUT",
        "listing_id": "L-CUT-1",
        "complex_id": 1040,
        "complex_name": "기흥역더퍼스트푸르지오",
        "unit_type_label": "84",
        "dong": "102",
        "floor": 8,
        "price": 108500,
        "prev_price": 110000,
        "status": "하락",
        "is_bargain": False,
    }

    # 케이스 1: 인하 폭 + 재등장 + 등록일 모두 존재
    line_all = format_listing_line({
        **base,
        "change_amount": -1500,
        "change_pct": -1.4,
        "relisting": True,
        "days_on_market": 12,
    })
    assert "▼1,500만 (-1.4%) · 재등장 · 등록 12일" in line_all
    assert "—" not in line_all

    # 케이스 2: 인하 폭만 존재 (재등장 False · 등록일 None → 해당 조각 생략)
    line_cut_only = format_listing_line({
        **base,
        "change_amount": -1500,
        "change_pct": -1.4,
        "relisting": False,
        "days_on_market": None,
    })
    assert "▼1,500만 (-1.4%)" in line_cut_only
    assert "재등장" not in line_cut_only
    assert "등록 " not in line_cut_only
    assert "—" not in line_cut_only

    # 케이스 3: 등록일만 존재 (인하 폭 None · 재등장 False → 해당 조각 생략)
    line_dom_only = format_listing_line({
        **base,
        "prev_price": None,
        "change_amount": None,
        "change_pct": None,
        "relisting": False,
        "days_on_market": 12,
    })
    assert "등록 12일" in line_dom_only
    assert "▼" not in line_dom_only
    assert "재등장" not in line_dom_only
    assert "—" not in line_dom_only


def test_notify_jeonse_summary_with_and_without_prev_point_and_price_dedup():
    """전세 요약 줄 직전 점 유무에 따른 괄호 표기 + LISTING_PRICE_CUT 가격 변동 중복 키."""
    from scripts.notify_alerts import build_consolidated_message, format_jeonse_summary_lines, make_dedup_key

    listings_index = {
        "available": True,
        "complexes": {
            "1040": {
                "complex_name": "기흥역더퍼스트푸르지오",
                "as_of": "2026-12-10",
                "rent": {"jeonse": {"count": 3, "min_deposit": 65000, "median_deposit": 67000}},
                "jeonse_ratio_asking_pct": 60.9,
                "gap_asking_manwon": 43000,
            }
        },
    }
    history_with_prev = {
        "schema": 1,
        "days": [
            {"as_of": "2026-12-10", "complexes": {"1040": {"jeonse_ratio_asking_pct": 60.9}}},
            {"as_of": "2026-12-03", "complexes": {"1040": {"jeonse_ratio_asking_pct": 58.2}}},
        ],
    }
    history_no_prev = {
        "schema": 1,
        "days": [
            {"as_of": "2026-12-10", "complexes": {"1040": {"jeonse_ratio_asking_pct": 60.9}}},
        ],
    }

    lines_with = format_jeonse_summary_lines(["1040"], listings_index, meta={"total_rents": 0}, listings_history=history_with_prev)
    assert len(lines_with) == 1
    assert "전세가율(호가) 60.9% (전주 58.2%, +2.7%p)" in lines_with[0]

    lines_without = format_jeonse_summary_lines(["1040"], listings_index, meta={"total_rents": 0}, listings_history=history_no_prev)
    assert len(lines_without) == 1
    assert "전세가율(호가) 60.9%" in lines_without[0]
    assert "(전주 " not in lines_without[0]

    # 중복 방지 키: 같은 listing_id라도 가격이 바뀌면 새 알림 1회
    k1 = make_dedup_key({"alert_type": "LISTING_PRICE_CUT", "listing_id": "L1", "price": 108500})
    k2 = make_dedup_key({"alert_type": "LISTING_PRICE_CUT", "listing_id": "L1", "price": 108500})
    k3 = make_dedup_key({"alert_type": "LISTING_PRICE_CUT", "listing_id": "L1", "price": 106000})
    assert k1 == k2
    assert k1 != k3

    # 통합 메시지에서 LISTING_PRICE_CUT + 전세 요약 줄 함께 확인
    msg = build_consolidated_message(
        [{
            "alert_type": "LISTING_PRICE_CUT",
            "listing_id": "L1",
            "complex_id": 1040,
            "complex_name": "기흥역더퍼스트푸르지오",
            "unit_type_label": "84",
            "dong": "102",
            "floor": 8,
            "price": 108500,
            "prev_price": 110000,
            "change_amount": -1500,
            "change_pct": -1.4,
            "relisting": True,
            "days_on_market": 12,
            "status": "하락",
            "is_bargain": False,
        }],
        generated_at="2026-12-10 07:12",
        listings_index=listings_index,
        meta={"total_rents": 0},
        listings_history=history_with_prev,
    )
    assert "▼1,500만 (-1.4%) · 재등장 · 등록 12일" in msg
    assert "전세가율(호가) 60.9% (전주 58.2%, +2.7%p)" in msg

