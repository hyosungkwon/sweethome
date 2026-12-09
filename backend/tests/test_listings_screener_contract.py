"""24단지 통합 스크리너 데이터 계약 테스트 (작업 10-A).

`frontend/public/data/listings_index.json`이 스크리너(Screener.jsx / screenerRows.js)가
기대하는 필수 키·표본 부족 null 규칙·전세가율/갭 재계산 일치·as_of 형식·watch bool 계약을
충족하는지 검증한다.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
LISTINGS_INDEX_PATH = REPO_ROOT / "frontend" / "public" / "data" / "listings_index.json"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@pytest.fixture(scope="module")
def listings_index() -> dict:
    assert LISTINGS_INDEX_PATH.exists(), f"listings_index.json 없음: {LISTINGS_INDEX_PATH}"
    return json.loads(LISTINGS_INDEX_PATH.read_text(encoding="utf-8"))


def test_screener_contract_24_complexes_required_keys(listings_index: dict):
    assert listings_index.get("available") is True
    complexes = listings_index.get("complexes")
    assert isinstance(complexes, dict)
    assert len(complexes) == 24

    required_keys = {
        "complex_name",
        "median_asking",
        "count",
        "tx_median_3m",
        "tx_median_3m_count",
        "ask_gap_pct",
        "bargain_count",
        "new_count",
        "cut_count",
        "removed_count",
        "as_of",
        "watch",
        "jeonse_ratio_asking_pct",
        "gap_asking_manwon",
        "rent",
    }

    for cid, entry in complexes.items():
        missing = required_keys - set(entry.keys())
        assert not missing, f"단지 {cid} 필수 키 누락: {missing}"
        assert isinstance(entry["complex_name"], str) and entry["complex_name"].strip()
        assert isinstance(entry["median_asking"], (int, float)) and entry["median_asking"] > 0
        rent = entry["rent"]
        assert isinstance(rent, dict)
        assert isinstance(rent.get("jeonse"), dict)
        assert isinstance(rent.get("monthly"), dict)
        assert "count" in rent["jeonse"] and "median_deposit" in rent["jeonse"]
        assert (
            "count" in rent["monthly"]
            and "median_deposit" in rent["monthly"]
            and "median_monthly_rent" in rent["monthly"]
        )


def test_screener_contract_insufficient_jeonse_samples_null(listings_index: dict):
    complexes = listings_index["complexes"]
    insufficient_ids = []

    for cid, entry in complexes.items():
        j = entry["rent"]["jeonse"]
        if j["count"] < 3:
            insufficient_ids.append(cid)
            # 표본 3건 미만은 비율·갭 추정 금지(항상 None)
            assert entry["jeonse_ratio_asking_pct"] is None, f"단지 {cid} 전세 {j['count']}건인데 전세가율이 null 아님"
            assert entry["gap_asking_manwon"] is None, f"단지 {cid} 전세 {j['count']}건인데 갭이 null 아님"
            if j["count"] == 0:
                assert j["median_deposit"] is None, f"단지 {cid} 전세 0건인데 median_deposit이 null 아님"
            else:
                # count 1~2건은 JSON 원시 중위값이 존재하더라도 스크리너 규칙(count < 3 -> null) 대상임을 명시 확인
                assert j["count"] in (1, 2)

    assert len(insufficient_ids) >= 1


def test_screener_contract_jeonse_ratio_and_gap_recalc_match(listings_index: dict):
    complexes = listings_index["complexes"]
    verified = 0

    for cid, entry in complexes.items():
        j = entry["rent"]["jeonse"]
        sale_cnt = entry["count"]
        sale_med = entry["median_asking"]
        j_cnt = j["count"]
        j_med = j["median_deposit"]

        if sale_cnt >= 3 and j_cnt >= 3 and sale_med and j_med:
            expected_ratio = round(j_med / sale_med * 100, 1)
            expected_gap = sale_med - j_med

            assert entry["jeonse_ratio_asking_pct"] is not None, f"단지 {cid} 전세가율 누락"
            assert entry["gap_asking_manwon"] is not None, f"단지 {cid} 갭 누락"
            assert abs(entry["jeonse_ratio_asking_pct"] - expected_ratio) <= 0.1, (
                f"단지 {cid} 전세가율 불일치: json={entry['jeonse_ratio_asking_pct']} vs calc={expected_ratio}"
            )
            assert abs(entry["gap_asking_manwon"] - expected_gap) <= 1, (
                f"단지 {cid} 갭 불일치(±1만원): json={entry['gap_asking_manwon']} vs calc={expected_gap}"
            )
            verified += 1

    assert verified >= 3, f"표본 충족 단지 3곳 이상 필요 (실제 {verified}곳)"


def test_screener_contract_as_of_format_and_watch_bool(listings_index: dict):
    complexes = listings_index["complexes"]
    watch_true_count = 0

    for cid, entry in complexes.items():
        as_of = entry["as_of"]
        assert isinstance(as_of, str) and DATE_RE.match(as_of), f"단지 {cid} as_of 형식 오류: {as_of!r}"
        # 실제 달력 날짜인지 확인
        datetime.strptime(as_of, "%Y-%m-%d")

        watch = entry["watch"]
        assert isinstance(watch, bool), f"단지 {cid} watch가 bool 아님: {type(watch)}"
        if watch:
            watch_true_count += 1

    assert watch_true_count == 6


def test_screener_contract_monthly_yield_inputs(listings_index: dict):
    complexes = listings_index["complexes"]
    yield_valid = 0

    for cid, entry in complexes.items():
        m = entry["rent"]["monthly"]
        cnt = m["count"]
        if cnt == 0:
            assert m["median_deposit"] is None
            assert m["median_monthly_rent"] is None
        elif cnt >= 3:
            assert isinstance(m["median_monthly_rent"], (int, float)) and m["median_monthly_rent"] > 0
            # 보증금 제외 단순 연환산 월세 수익률 계산 가능 확인
            monthly_yield = round(m["median_monthly_rent"] * 12 / entry["median_asking"] * 100, 1)
            assert monthly_yield > 0
            yield_valid += 1

    assert yield_valid >= 1
