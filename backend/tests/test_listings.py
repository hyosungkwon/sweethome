"""등록 매물(호가) 수집·분석 단위 테스트 (작업 5).

검증 항목
1. 가격·층·면적 파서 ('9억 7,000' / '97000' / '8/37')
2. 수동 파일 정규화 → listings_index.json / list_41463.json 생성 (상태 신규·전세대비 갭·급매 판정)
3. 둘째 날 병합: 호가 인하 → 하락+prev_asking_price, 목록에서 사라짐 → 삭제 보관(7일 뒤 제거)
4. ID 없는 매물의 (동, 층, 면적) 2차 매칭
5. 실거래 표본 3건 미만 → 중위·갭·급매 null, 의견은 '표본 부족'
6. `--source none` 실패 경로 → available:false (빌드·배포는 계속)
7. 5-3 의견 템플릿 6규칙
8. 매물 알림: 중복키 분리·5건 상한·상태 파일 삭제 후 24시간 재발송 차단
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.collect_listings import (  # noqa: E402
    parse_floor_info,
    parse_price_manwon,
    run_collect,
)
from scripts.notify_alerts import (  # noqa: E402
    build_consolidated_message,
    make_dedup_key,
    run_notify,
)
from services.listing_analysis import (  # noqa: E402
    build_complex_opinion,
    build_summary_opinion,
    compute_tx_metrics,
    gap_pct,
    is_bargain,
    shift_months,
)

TODAY = datetime(2026, 12, 4, 7, 0)

# 1040 84㎡ 실거래 — 3개월 창(2026-09-02~) 4건: 97,000 / 102,800 / 102,700 / 94,800 → 중위 99,750
TX_ROWS = [
    [1, 2401, "2026-11-20", 97000, 23, 84.92, 2, 0],
    [2, 2401, "2026-10-06", 102800, 23, 84.92, 2, 0],
    [3, 2401, "2026-09-08", 102700, 8, 84.92, 2, 0],
    [4, 2401, "2026-09-03", 94800, 7, 84.92, 2, 0],
    [5, 2401, "2026-08-22", 95000, 25, 84.92, 2, 0],   # 창 밖
    [6, 2401, "2026-10-01", 80000, 10, 84.92, 2, 1],   # 해제
    [7, 2401, "2026-10-02", 70000, 11, 84.92, 1, 0],   # 직거래
    [8, 2401, "2026-10-03", 60000, 12, 59.9, 2, 0],    # 59㎡
]


def _make_out(tmp_path: Path, tx_rows=TX_ROWS) -> Path:
    out = tmp_path / "data"
    (out / "complex_tx").mkdir(parents=True, exist_ok=True)
    (out / "complex_tx" / "1040.json").write_text(json.dumps(tx_rows), encoding="utf-8")
    (out / "meta.json").write_text(json.dumps({"data_latest_deal_date": "2026-12-02"}), encoding="utf-8")
    return out


def _manual(tmp_path: Path, listings: dict, collected_at="2026-12-04 06:50") -> Path:
    path = tmp_path / "listings_manual.json"
    path.write_text(json.dumps({
        "source": "manual",
        "collected_at": collected_at,
        "complexes": {"1040": listings},
    }, ensure_ascii=False), encoding="utf-8")
    return path


LISTINGS_DAY1 = [
    {"listing_id": "A1", "dong": "102", "floor": 8, "total_floor": 37, "area": 84.92,
     "asking_price": 97000, "confirmed_date": "2026-11-20", "realtor_count": 6},
    {"listing_id": "A2", "dong": "103", "floor": 12, "area": 84.92, "asking_price": 105000},
    {"listing_id": "A3", "dong": "104", "floor": 5, "area": 84.97, "asking_price": 103000},
]


# ── 1. 파서 ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("raw,expected", [
    ("9억 7,000", 97000),
    ("9억7,000만", 97000),
    ("97000", 97000),
    ("12억", 120000),
    (102800, 102800),
    ("10억 2,000만원", 102000),
])
def test_parse_price_manwon(raw, expected):
    assert parse_price_manwon(raw) == expected


def test_parse_floor_info():
    assert parse_floor_info("8/37") == (8, 37, None)
    assert parse_floor_info("15층/25층") == (15, 25, None)
    assert parse_floor_info(12) == (12, None, None)
    assert parse_floor_info(None) == (None, None, None)
    # 네이버가 실제 층 대신 층 구간을 표기한 경우 — 총층(37/38)을 층으로 쓰지 않는다.
    assert parse_floor_info("저/37층") == (None, 37, "저층")
    assert parse_floor_info("중/37층") == (None, 37, "중층")
    assert parse_floor_info("고/38층") == (None, 38, "고층")
    assert parse_floor_info("중(13~24층) / 37층") == (None, 37, "중층")
    assert parse_floor_info("저(1~12층) / 38층") == (None, 38, "저층")
    assert parse_floor_info("저층") == (None, None, "저층")
    # 실제 최상층(37/37)은 구간 표기와 구분되어야 한다.
    assert parse_floor_info("37/37층") == (37, 37, None)


def test_naver_floor_range_label_is_not_floor():
    """'저/37층'을 floor=37로 읽던 오류 회귀 테스트."""
    from scripts.collect_listings import parse_naver_articles

    payload = {
        "articleList": [
            {"articleNo": "2666078630", "buildingName": "102동", "floorInfo": "저/37층",
             "area2": 84.92, "dealOrWarrantPrc": "9억 7,000"},
            {"articleNo": "2665973733", "buildingName": "101동", "floorInfo": "고/37층",
             "area2": 84.97, "dealOrWarrantPrc": "11억 5,000"},
            {"articleNo": "2666162458", "buildingName": "102동", "floorInfo": "8/37층",
             "area2": 84.92, "dealOrWarrantPrc": "9억 7,000"},
        ]
    }
    recs = parse_naver_articles(payload, complex_id=1040, complex_name="기흥역더퍼스트푸르지오", lo=82.0, hi=87.0)
    by_id = {r["listing_id"]: r for r in recs}
    assert by_id["2666078630"]["floor"] is None
    assert by_id["2666078630"]["total_floor"] == 37
    assert by_id["2666078630"]["floor_label"] == "저층"
    assert by_id["2665973733"]["floor_label"] == "고층"
    assert by_id["2666162458"]["floor"] == 8
    assert by_id["2666162458"]["floor_label"] == "8층"
    assert by_id["2666162458"]["total_floor"] == 37


def test_shift_months_month_end():
    assert shift_months("2026-12-02", 3) == "2026-09-02"
    assert shift_months("2026-03-31", 1) == "2026-02-28"


# ── 2. 첫 수집 ──────────────────────────────────────────────────────────────
def test_first_collect_writes_index_and_list(tmp_path):
    out = _make_out(tmp_path)
    manual = _manual(tmp_path, LISTINGS_DAY1)
    res = run_collect(out_dir=out, source="manual", manual_path=manual, now=TODAY)

    assert res["available"] is True
    index = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    block = index["complexes"]["1040"]
    assert block["count"] == 3
    assert block["min_asking"] == 97000
    assert block["median_asking"] == 103000
    assert block["new_count"] == 3
    assert block["tx_median_3m"] == 99850          # 해제·직거래·59㎡·창밖 제외 4건 중위
    assert block["tx_median_3m_count"] == 4
    assert block["ask_gap_pct"] == -2.9             # (97,000-99,850)/99,850
    assert block["bargain_count"] == 1              # 최저 호가가 중위 이하

    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    items = {x["listing_id"]: x for x in listed["complexes"]["1040"]["listings"]}
    assert items["A1"]["status"] == "신규"
    assert items["A1"]["gap_pct"] == -2.9
    assert items["A1"]["is_bargain"] is True
    assert items["A1"]["days_on_market"] == 0
    assert "최근 3개월 중위" in items["A1"]["summary_opinion"]
    assert "대비" in items["A1"]["summary_opinion"]
    assert "같은 8층 09-08 실거래 10.27억 대비" in items["A1"]["summary_opinion"]
    assert items["A2"]["summary_opinion"] is not None       # 신규는 문장 생성
    assert listed["complexes"]["1040"]["complex_opinion"]


# ── 3. 둘째 날 상태 전이 ────────────────────────────────────────────────────
def test_second_day_price_cut_removed_and_retention(tmp_path):
    out = _make_out(tmp_path)
    run_collect(out_dir=out, source="manual", manual_path=_manual(tmp_path, LISTINGS_DAY1), now=TODAY)

    day2 = [
        {"listing_id": "A1", "dong": "102", "floor": 8, "area": 84.92, "asking_price": 92000},
        {"listing_id": "A2", "dong": "103", "floor": 12, "area": 84.92, "asking_price": 105000},
    ]
    res = run_collect(
        out_dir=out, source="manual",
        manual_path=_manual(tmp_path, day2, collected_at="2026-12-05 06:50"),
        now=TODAY + timedelta(days=1),
    )
    assert res["available"] is True
    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    items = {x["listing_id"]: x for x in listed["complexes"]["1040"]["listings"]}

    assert items["A1"]["status"] == "하락"
    assert items["A1"]["prev_asking_price"] == 97000
    assert items["A1"]["change_amount"] == -5000
    assert items["A1"]["change_pct"] == -5.2
    assert items["A2"]["status"] == "유지"
    assert items["A3"]["status"] == "삭제"               # 목록에서 사라짐 — 계약으로 단정하지 않음
    assert items["A3"]["last_seen"] == "2026-12-04"

    index = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert index["complexes"]["1040"]["cut_count"] == 1
    assert index["complexes"]["1040"]["removed_count"] == 1
    assert index["complexes"]["1040"]["count"] == 2

    # 8일 뒤: 삭제 표시는 보관 기간(7일)이 지나면 목록에서 빠진다
    res2 = run_collect(
        out_dir=out, source="manual",
        manual_path=_manual(tmp_path, day2, collected_at="2026-12-12 06:50"),
        now=TODAY + timedelta(days=8),
    )
    assert res2["available"] is True
    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    assert {x["listing_id"] for x in listed["complexes"]["1040"]["listings"]} == {"A1", "A2"}


def test_id_less_listing_shape_match_recovers_prev_price(tmp_path):
    out = _make_out(tmp_path)
    day1 = [{"dong": "102", "floor": 8, "area": 84.92, "asking_price": 102000}]
    day2 = [{"dong": "102", "floor": 8, "area": 84.92, "asking_price": 97000}]  # 가격만 바뀜 → 해시 키 변경
    run_collect(out_dir=out, source="manual", manual_path=_manual(tmp_path, day1), now=TODAY)
    run_collect(out_dir=out, source="manual", manual_path=_manual(tmp_path, day2),
                now=TODAY + timedelta(days=1))

    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    items = listed["complexes"]["1040"]["listings"]
    assert len(items) == 1
    assert items[0]["status"] == "하락"
    assert items[0]["prev_asking_price"] == 102000
    assert items[0]["first_seen"] == "2026-12-04"


def test_collect_with_floor_range_label_keeps_floor_null(tmp_path):
    """구간 표기('저/37층')가 수집·저장·문장까지 `null층` 없이 저층으로 이어지는지."""
    out = _make_out(tmp_path)
    listings = [{"listing_id": "R1", "dong": "102", "floor_info": "저/37층", "area": 84.92,
                 "asking_price": 97000, "confirmed_date": "2026-12-07"}]
    run_collect(out_dir=out, source="manual", manual_path=_manual(tmp_path, listings), now=TODAY)

    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    item = listed["complexes"]["1040"]["listings"][0]
    assert item["floor"] is None
    assert item["floor_label"] == "저층"
    assert item["total_floor"] == 37
    assert item["summary_opinion"].startswith("102동 저층 9.70억")
    assert "37층" not in item["summary_opinion"]


# ── 4. 표본 부족 / 실패 경로 ────────────────────────────────────────────────
def test_insufficient_samples_keep_null(tmp_path):
    out = _make_out(tmp_path, tx_rows=TX_ROWS[:2] + [TX_ROWS[5]])  # 유효 2건
    manual = _manual(tmp_path, LISTINGS_DAY1)
    run_collect(out_dir=out, source="manual", manual_path=manual, now=TODAY)

    index = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    block = index["complexes"]["1040"]
    assert block["tx_median_3m"] is None
    assert block["tx_median_3m_count"] == 2
    assert block["ask_gap_pct"] is None
    assert block["bargain_count"] == 0

    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    for item in listed["complexes"]["1040"]["listings"]:
        assert item["gap_pct"] is None
        assert item["is_bargain"] is False
    assert "표본 부족" in listed["complexes"]["1040"]["complex_opinion"]


def test_source_none_marks_unavailable_without_previous(tmp_path):
    out = _make_out(tmp_path)
    res = run_collect(out_dir=out, source="none", now=TODAY)
    assert res["available"] is False

    index = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert index["available"] is False
    assert index["reason"]
    # 단지별 파일도 available:false 로 남겨 UI가 "매물 정보 없음"을 바로 띄우게 한다(빈 배열로 위장하지 않음).
    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    assert listed["available"] is False
    assert "complexes" not in listed


def test_collect_failure_keeps_previous_complex_data_as_stale(tmp_path):
    out = _make_out(tmp_path)
    run_collect(out_dir=out, source="manual", manual_path=_manual(tmp_path, LISTINGS_DAY1), now=TODAY)
    # 다음 날 수집 실패(수동 파일 없음 + 네이버 매핑 미입력)
    res = run_collect(out_dir=out, source="manual", manual_path=tmp_path / "missing.json",
                      now=TODAY + timedelta(days=1))
    assert res["available"] is True          # 이전 데이터 유지
    index = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert index["complexes"]["1040"]["stale"] is True
    listed = json.loads((out / "list_41463.json").read_text(encoding="utf-8"))
    assert listed["complexes"]["1040"]["stale"] is True


# ── 5. 의견 템플릿 6규칙 ────────────────────────────────────────────────────
BASE = dict(
    count=5, prev_count=5, ask_min=100000, prev_min=100000, ask_median=105000,
    tx_median=99000, tx_median_count=6, bargain_count=0, new_count=0, cut_count=0,
    removed_count=0, target_price=None,
)


def test_opinion_rule1_target():
    text = build_complex_opinion(**{**BASE, "ask_min": 95000, "bargain_count": 2, "target_price": 97000,
                                    "lowest": {"dong": "102", "floor": 8}})
    assert text.startswith("🎯 목표가(9.70억) 이하 매물 2건")
    assert "102동 8층" in text
    assert "대비 -4.0%" in text


def test_opinion_rule2_below_market():
    text = build_complex_opinion(**{**BASE, "ask_min": 96000})
    assert text == "호가가 실거래 중위보다 3.0% 낮음 — 매수자 우위 신호"


def test_opinion_rule3_premium():
    text = build_complex_opinion(**{**BASE, "ask_min": 110000})
    assert text.startswith("호가 프리미엄 +11.1%")


def test_opinion_rule4_supply_buildup():
    # 호가가 중위보다 높아(갭 +2.0%) 1~3순위를 지나 4순위로 내려온다.
    text = build_complex_opinion(**{**BASE, "count": 8, "ask_min": 101000, "prev_min": 102000})
    assert text == "매물 +3건 적체, 최저 호가 10.20억→10.10억 — 매도자 우위 약화"


def test_opinion_rule5_floor_support():
    text = build_complex_opinion(**{**BASE, "count": 3, "ask_min": 102000, "prev_min": 100000})
    assert text == "매물 −2건, 최저 호가 +2,000만 — 하방 지지"


def test_opinion_rule6_flat():
    text = build_complex_opinion(**BASE)
    assert text == "호가·실거래 모두 보합 — 변동 없음"


def test_opinion_without_samples():
    text = build_complex_opinion(**{**BASE, "tx_median": None, "tx_median_count": 2})
    assert "표본 부족" in text
    assert "판정 보류" in text


def test_summary_opinion_null_safe():
    text = build_summary_opinion(
        dong="102", floor=8, asking_price=97000, prev_asking_price=None, status="신규",
        last_seen="2026-12-04", tx_median=None, next_floor_tx=None,
    )
    assert text.startswith("102동 8층 9.70억 —")
    assert "표본 부족" in text


def test_summary_opinion_uses_floor_label_when_floor_unknown():
    text = build_summary_opinion(
        dong="102", floor=None, floor_label="저층", asking_price=97000, prev_asking_price=None,
        status="신규", last_seen="2026-12-07", tx_median=102700, next_floor_tx=None,
    )
    assert text.startswith("102동 저층 9.70억 —")
    assert "37층" not in text
    assert "None층" not in text


def test_gap_and_bargain_helpers():
    assert gap_pct(97000, 99000) == -2.0
    assert gap_pct(97000, None) is None
    assert is_bargain(-0.1, None) is True
    assert is_bargain(None, -3.5) is True
    assert is_bargain(2.0, -1.0) is False


# ── 6. 텔레그램 매물 알림 ────────────────────────────────────────────────────
def _listing_alert(lid: str, price: int, **extra) -> dict:
    item = {
        "alert_type": "LISTING_BARGAIN",
        "listing_id": lid, "tx_id": None, "complex_id": 1040,
        "complex_name": "기흥역더퍼스트푸르지오", "unit_type_label": "84",
        "dong": "102", "floor": 8, "price": price, "prev_price": price + 5000,
        "change_amount": -5000, "change_pct": -4.9, "gap_pct": 4.3,
        "status": "하락", "is_bargain": True, "target_price": 95000,
        "sent_at": "2026-12-04 07:00",
    }
    item.update(extra)
    return item


def test_listing_dedup_keys_are_per_listing():
    a = make_dedup_key({"alert_type": "LISTING_BARGAIN", "listing_id": "A1", "complex_id": 1040})
    b = make_dedup_key({"alert_type": "LISTING_BARGAIN", "listing_id": "A2", "complex_id": 1040})
    assert a != b
    assert a == "LISTING_BARGAIN:listing:A1"
    fallback = make_dedup_key({"alert_type": "LISTING_PRICE_CUT", "complex_id": 1040,
                               "dong": "102", "floor": 8, "price": 97000})
    assert fallback == "LISTING_PRICE_CUT:listing:1040:102:8:97000"
    # 실거래 알림 키는 기존 규칙 유지
    assert make_dedup_key({"alert_type": "BELOW_TARGET", "tx_id": 88001}) == "BELOW_TARGET:tx:88001"


def test_listing_message_capped_at_five():
    items = [_listing_alert(f"L{i}", 90000 + i * 1000) for i in range(7)]
    msg = build_consolidated_message(items, generated_at="2026-12-04 07:05")
    assert msg.count("• ") == 5
    assert "외 <b>2건</b>" in msg
    assert "매물 신규·호가 변동 (2026-12-04)" in msg


def test_listing_alert_resend_blocked_after_state_loss(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "999999")
    alerts_path = tmp_path / "alerts.json"
    state_path = tmp_path / "state" / "alert_sent.json"
    alerts_path.write_text(json.dumps({
        "generated_at": "2026-12-04 07:05",
        "items": [_listing_alert("L1", 97000), _listing_alert("L2", 98000)],
    }, ensure_ascii=False), encoding="utf-8")

    sent: list[str] = []
    t0 = datetime(2026, 12, 4, 7, 0, tzinfo=None).replace(tzinfo=None)

    def sender(msg, token, chat_id):
        sent.append(msg)
        return True, "ok"

    # 첫 실행: 2건 → 1통
    r1 = run_notify(alerts_path=alerts_path, state_path=state_path, sender=sender, now=t0)
    assert r1["status"] == "sent"
    assert len(sent) == 1

    # 상태 파일 삭제 후 같은 날 다시 실행 → 재발송 0건 (sent_at 24시간 시드)
    state_path.unlink()
    r2 = run_notify(alerts_path=alerts_path, state_path=state_path, sender=sender, now=t0 + timedelta(hours=1))
    assert r2["status"] == "no_new_alerts"
    assert r2["sent"] == 0
    assert r2["seeded"] == 2
    assert len(sent) == 1


def test_listing_message_contains_price_change_and_opinion():
    item = _listing_alert("L1", 97000, target_price=100000,
                          opinion="102동 8층 9.70억 — 최근 3개월 중위 9.30억 대비 +4.3%")
    msg = build_consolidated_message([item], generated_at="2026-12-04 07:05")
    assert "9.70억" in msg
    assert "전일 10.20억" in msg
    assert "-5,000만" in msg
    assert "최근 3개월 중위 9.30억 대비 +4.3%" in msg
    assert "목표 10.0억 이하" in msg
    assert "https://hyosungkwon.github.io/sweethome/#/complex/1040" in msg


def test_listing_message_floor_label_not_total_floor():
    """층 구간 매물은 텔레그램 본문에 '저층'으로 표기되고, 저층·중층은 서로 다른 호실로 묶인다."""
    low = _listing_alert("L1", 97000, floor=None, floor_label="저층", prev_price=None)
    mid = _listing_alert("L2", 97000, floor=None, floor_label="중층", prev_price=None)
    msg = build_consolidated_message([low, mid], generated_at="2026-12-07 07:05")
    assert "102동 저층" in msg
    assert "102동 중층" in msg
    assert "37층" not in msg
    assert "None층" not in msg
    # 서로 다른 구간은 1줄로 합쳐지지 않는다(중복 묶기 키 분리).
    assert msg.count("• ") == 2
    # 불릿 접미사 없는 상한 문구와 구분하기 위해 '상한 문구' 자체는 없어야 한다.
    assert "외 <b>" not in msg


def test_listing_dedup_key_uses_floor_label():
    a = make_dedup_key({"alert_type": "LISTING_BARGAIN", "complex_id": 1040, "dong": "102",
                        "floor": None, "floor_label": "저층", "price": 97000})
    b = make_dedup_key({"alert_type": "LISTING_BARGAIN", "complex_id": 1040, "dong": "102",
                        "floor": None, "floor_label": "중층", "price": 97000})
    assert a != b
    assert a == "LISTING_BARGAIN:listing:1040:102:저층:97000"


# ── 7. Playwright 수집기 보조 유틸·파서·동일일 stale 보호 ─────────────────────
def test_naver_building_name_and_8digit_confirmed_date():
    from scripts.collect_listings import parse_naver_articles

    payload = {
        "articleList": [
            {
                "articleNo": "2666162458",
                "buildingName": "102동",
                "floorInfo": "8/37",
                "area2": 84.92,
                "dealOrWarrantPrc": "9억 7,000",
                "articleConfirmYmd": "20261205",
                "sameAddrCnt": 9,
            }
        ]
    }
    recs = parse_naver_articles(payload, complex_id=1040, complex_name="기흥역더퍼스트푸르지오", lo=82.0, hi=87.0)
    assert len(recs) == 1
    assert recs[0]["dong"] == "102"
    assert recs[0]["floor"] == 8
    assert recs[0]["total_floor"] == 37
    assert recs[0]["asking_price"] == 97000
    assert recs[0]["confirmed_date"] == "2026-12-05"
    assert recs[0]["realtor_count"] == 9


def test_sync_listings_meta_and_same_day_non_stale(tmp_path, monkeypatch):
    from scripts.collect_listings_playwright import _is_blocked_url, sync_listings_meta
    import scripts.collect_listings as cl

    assert _is_blocked_url("https://nid.naver.com/nidlogin.login") is True
    assert _is_blocked_url("https://new.land.naver.com/complexes/109893") is False

    out = _make_out(tmp_path)
    manual = _manual(tmp_path, LISTINGS_DAY1)
    res1 = run_collect(out_dir=out, source="manual", manual_path=manual, now=TODAY)
    assert res1["available"] is True
    assert sync_listings_meta(out) is True

    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["listings_available"] is True
    assert meta["listings_as_of"] == "2026-12-04"
    assert meta["listings_complex_count"] == 1

    # 같은 날(TODAY) 뒤늦게 실행된 Actions 수집이 실패해도 오늘 수집분은 stale=False 유지
    monkeypatch.setattr(cl, "fetch_naver_complex", lambda *a, **k: ([], "TimeoutError", 1))
    res2 = run_collect(out_dir=out, source="naver", now=TODAY + timedelta(hours=3))
    assert res2["available"] is True
    idx = json.loads((out / "listings_index.json").read_text(encoding="utf-8"))
    assert idx["complexes"]["1040"]["stale"] is False


def test_sync_listing_alerts_preserves_tx_and_caps_notify_at_five(tmp_path):
    """작업 6-3: PC 수집 직후 alerts.json에 LISTING_* 동기화(실거래 알림 유지) 및 5건 상한 검증."""
    from scripts.collect_listings import sync_listing_alerts

    out = _make_out(tmp_path)
    # 기존 실거래 알림 1건 미리 배치
    (out / "alerts.json").write_text(json.dumps({
        "generated_at": "2026-12-04 07:00",
        "items": [{
            "id": 1, "tx_id": 99001, "complex_id": 36, "complex_name": "힐스테이트기흥",
            "unit_type_label": "84", "alert_type": "BELOW_TARGET", "price": 102100,
            "target_price": 110000, "deal_date": "2026-12-01", "sent_at": "2026-12-04 07:00",
            "message": "목표가 이하",
        }],
    }, ensure_ascii=False), encoding="utf-8")

    # 급매 7건 생성(99,750 중위 이하)
    bargains = [
        {"listing_id": f"B{i}", "dong": "102", "floor": 5 + i, "total_floor": 37,
         "area": 84.92, "asking_price": 94000 + i * 500, "confirmed_date": "2026-12-04", "realtor_count": 3}
        for i in range(7)
    ]
    manual = _manual(tmp_path, bargains)
    res = run_collect(out_dir=out, source="manual", manual_path=manual, now=TODAY)
    assert res["available"] is True

    added = sync_listing_alerts(out, now_str="2026-12-04 07:05")
    assert added == 7

    alerts_data = json.loads((out / "alerts.json").read_text(encoding="utf-8"))
    tx_alerts = [it for it in alerts_data["items"] if it["alert_type"] == "BELOW_TARGET"]
    lst_alerts = [it for it in alerts_data["items"] if it["alert_type"] == "LISTING_BARGAIN"]
    assert len(tx_alerts) == 1
    assert len(lst_alerts) == 7

    msg = build_consolidated_message(lst_alerts, generated_at="2026-12-04 07:05")
    assert "[웹·07:00]" in msg
    assert msg.count("• ") == 5
    assert "외 <b>2건</b>" in msg


