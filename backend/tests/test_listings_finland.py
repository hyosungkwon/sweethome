"""fin.land.naver.com(front-api/v1) 전환 뒤 Playwright 호가 수집기 단위 테스트.

검증 대상
1. ``build_fin_article_body`` — 사이트 요청 스키마(complexNumber, size<=30, seed/lastInfo/pageToken 커서)
2. ``fin_item_to_article``·``parse_fin_land_articles`` — 원→만원, 대표 매물+중개사 수,
   매매·전세·월세, 면적/거래유형 필터
3. ``_fetch_trade_type_pages`` — lastInfo/seed/pageToken 페이지네이션, 429·API 오류·단지명 불일치·반복 쪽 중단
4. ``_is_blocked_url`` — fin.land 지도 URL 의 base64 layer 쿼리에 'block' 글자가 있어도 차단 오탐 없음
5. ``fetch_naver_complex_in_page`` — 가짜 페이지로 진입→유형별 POST→정규화 흐름 확인
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import scripts.collect_listings_playwright as pw  # noqa: E402

COMPLEX_NAME = "기흥역더퍼스트푸르지오"
POLICY = {"delay_seconds": 0, "max_pages_per_complex": 3}


def _item(
    article_no: str,
    *,
    trade: str = "A1",
    deal: int | None = None,
    warranty: int | None = None,
    rent: int | None = None,
    area: float = 84.92,
    dong: str = "102",
    floor: str = "8/37",
    confirmed: str = "2026-12-26",
    realtor: int = 8,
    complex_name: str = COMPLEX_NAME,
):
    return {
        "representativeArticleInfo": {
            "complexName": complex_name,
            "complexNumber": 109893,
            "articleNumber": article_no,
            "articleName": complex_name,
            "dongName": dong,
            "tradeType": trade,
            "realEstateType": "A01",
            "spaceInfo": {"supplySpace": 112.4, "exclusiveSpace": area, "supplySpaceName": "84A"},
            "verificationInfo": {
                "verificationType": "OWNER",
                "exposureStartDate": "2026-12-01",
                "articleConfirmDate": confirmed,
            },
            "articleDetail": {
                "direction": "SS",
                "articleFeatureDescription": "테스트",
                "floorInfo": floor,
            },
            "priceInfo": {
                "dealPrice": deal or 0,
                "warrantyPrice": warranty or 0,
                "rentPrice": rent or 0,
                "managementFeeAmount": 0,
                "priceChangeStatus": 0,
            },
        },
        "duplicatedArticleInfo": {"realtorCount": realtor, "directTradeCount": 0},
    }


def _result(items, *, has_next=False, seed="seed-1", last_info=None, next_page_token=None):
    result = {
        "totalCount": len(items),
        "hasNextPage": has_next,
        "seed": seed,
        "lastInfo": last_info if last_info is not None else [],
        "list": items,
    }
    if next_page_token:
        result["nextPageToken"] = next_page_token
    return result


def _envelope(result, *, is_success=True, detail="success"):
    return {
        "status": 200,
        "ok": True,
        "json": {"isSuccess": is_success, "detailCode": detail, "message": "", "result": result},
    }


class FakeEvalPage:
    """page.evaluate 만 쓰는 함수 테스트용 — 호출마다 본문(arg['body'])을 기록한다."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.bodies: list[dict] = []
        self.paths: list[str] = []

    def evaluate(self, js, arg):
        self.paths.append(arg.get("path"))
        self.bodies.append(arg.get("body"))
        r = self._responses.pop(0)
        return r(arg) if callable(r) else r


class FakeResp:
    def __init__(self, url, status=200):
        self.url = url
        self.status = status


class FakePage(FakeEvalPage):
    """goto/response 리스너/제목까지 흉내 내는 단지 단위 흐름 테스트용 페이지."""

    def __init__(self, responses, *, goto_status=200, title="구갈동 기흥역더퍼스트푸르지오 시세/실거래, 매물, 중개사, 살아본 후기"):
        super().__init__(responses)
        self._goto_status = goto_status
        self._title = title
        self.url = "about:blank"
        self.handlers: dict[str, list] = {}
        self.visited: list[str] = []

    def on(self, event, handler):
        self.handlers.setdefault(event, []).append(handler)

    def remove_listener(self, event, handler):
        if handler in self.handlers.get(event, []):
            self.handlers[event].remove(handler)

    def goto(self, url, wait_until=None, timeout=None):
        self.visited.append(url)
        self.url = "https://fin.land.naver.com/map?layer=NobwRAlgJmBcYGMD2BbADgGwKYA8D6UWALgIYQZgA0YaJATiSgM5zjLrY4CSMsAjAAYAnAA4hAZgC%2B1JlnoIAFgAV6jFrHCkARnDBEGAOyYkERCEgNhJkgLpA"
        for h in list(self.handlers.get("response", [])):
            h(FakeResp("https://fin.land.naver.com/front-api/v1/complex/pyeongList?complexNumber=109893", 200))
        return FakeResp(url, self._goto_status)

    def wait_for_timeout(self, ms):
        pass

    def title(self):
        return self._title


# ── 1. 요청 본문 ─────────────────────────────────────────────────────────────
def test_build_fin_article_body_defaults_and_cursor():
    body = pw.build_fin_article_body("109893", "A1", seed="seed-x")
    assert body["complexNumber"] == 109893 and isinstance(body["complexNumber"], int)
    assert body["tradeTypes"] == ["A1"]
    assert body["size"] == 30
    assert body["userChannelType"] == "PC"
    assert body["articleSortType"] == "PRICE_ASC"
    assert body["lastInfo"] == []
    assert body["seed"] == "seed-x"
    assert "pageToken" not in body

    body2 = pw.build_fin_article_body(109893, "B1", last_info=[1, 100.0, "1001"], seed="seed-x", page_token="tok")
    assert body2["complexNumber"] == 109893
    assert body2["lastInfo"] == [1, 100.0, "1001"]
    assert body2["pageToken"] == "tok"


# ── 2. 응답 변환 ─────────────────────────────────────────────────────────────
def test_fin_item_to_article_sale_jeonse_monthly():
    sale = pw.fin_item_to_article(_item("1001", deal=970_000_000), "A1")
    assert sale["articleNo"] == "1001"
    assert sale["asking_price"] == 97000
    assert sale["area2"] == 84.92
    assert sale["buildingName"] == "102"
    assert sale["floorInfo"] == "8/37"
    assert sale["articleConfirmYmd"] == "2026-12-26"
    assert sale["sameAddrCnt"] == 8
    assert sale["tradeTypeCode"] == "A1"

    jeonse = pw.fin_item_to_article(_item("2001", trade="B1", warranty=650_000_000), "B1")
    assert jeonse["deposit"] == 65000
    assert "asking_price" not in jeonse

    monthly = pw.fin_item_to_article(_item("3001", trade="B2", warranty=20_000_000, rent=2_300_000), "B2")
    assert monthly["deposit"] == 2000
    assert monthly["monthly_rent"] == 230


def test_fin_item_to_article_rejects_bad_items():
    assert pw.fin_item_to_article(None) is None
    assert pw.fin_item_to_article({"representativeArticleInfo": {}}) is None
    no_price = pw.fin_item_to_article(_item("1001", deal=0), "A1")
    assert no_price["asking_price"] is None


def test_parse_fin_land_articles_filters_area_trade_and_missing():
    result = _result([
        _item("1001", deal=970_000_000),
        _item("1002", deal=990_000_000, area=59.9),           # 면적 밖
        _item("1003", trade="B1", warranty=650_000_000),       # 거래유형 불일치
        {"representativeArticleInfo": {"complexName": COMPLEX_NAME, "tradeType": "A1"}},  # 번호 없음
    ])
    recs = pw.parse_fin_land_articles(
        result, complex_id=1040, complex_name=COMPLEX_NAME, lo=82.0, hi=87.0,
        trade_type="sale", expected_trade_code="A1",
    )
    assert [r["listing_id"] for r in recs] == ["1001"]
    r = recs[0]
    assert r["asking_price"] == 97000
    assert r["dong"] == "102"
    assert r["floor"] == 8 and r["total_floor"] == 37
    assert r["confirmed_date"] == "2026-12-26"
    assert r["realtor_count"] == 8
    assert r["source"] == "naver"

    # 층 구간 표기(저/37층)는 총층으로 오인하지 않는다
    recs2 = pw.parse_fin_land_articles(
        _result([_item("1004", deal=1_050_000_000, floor="저/37층")]),
        complex_id=1040, complex_name=COMPLEX_NAME, lo=82.0, hi=87.0,
        trade_type="sale", expected_trade_code="A1",
    )
    assert recs2[0]["floor"] is None
    assert recs2[0]["total_floor"] == 37
    assert recs2[0]["floor_label"] == "저층"

    rents = pw.parse_fin_land_articles(
        _result([_item("3001", trade="B2", warranty=20_000_000, rent=2_300_000)]),
        complex_id=1040, complex_name=COMPLEX_NAME, lo=82.0, hi=87.0,
        trade_type="monthly", expected_trade_code="B2",
    )
    assert rents[0]["deposit"] == 2000 and rents[0]["monthly_rent"] == 230
    assert rents[0]["trade_type"] == "monthly"


# ── 3. 페이지네이션·오류 처리 ────────────────────────────────────────────────
def test_fetch_trade_type_pages_follows_lastinfo_and_seed():
    page = FakeEvalPage([
        _envelope(_result([_item("1001", deal=970_000_000)], has_next=True, seed="seed-A", last_info=[1, 100.0, "1001"])),
        _envelope(_result([_item("1002", deal=990_000_000)], has_next=False, seed="seed-A", last_info=[1, 100.0, "1002"])),
    ])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=3, delay=0,
        lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert err is None and status == 200 and saw is True
    assert used == 2 and [r["listing_id"] for r in recs] == ["1001", "1002"]
    assert page.paths == [pw.FIN_ARTICLE_LIST_PATH, pw.FIN_ARTICLE_LIST_PATH]
    b1, b2 = page.bodies
    assert b1["lastInfo"] == [] and b1["seed"]
    assert b1["tradeTypes"] == ["A1"] and b1["complexNumber"] == 109893
    assert b2["seed"] == "seed-A"
    assert b2["lastInfo"] == [1, 100.0, "1001"]
    assert "pageToken" not in b2


def test_fetch_trade_type_pages_uses_page_token_and_stops_without_cursor():
    page = FakeEvalPage([
        _envelope(_result([_item("1001", deal=970_000_000)], has_next=True, next_page_token="tok-1")),
        _envelope(_result([_item("1002", deal=980_000_000)], has_next=True, last_info=[], next_page_token=None)),
    ])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=3, delay=0,
        lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert used == 2  # 2쪽은 커서가 없어 되풀이하지 않고 멈춘다
    assert page.bodies[1]["pageToken"] == "tok-1"
    assert err is None and saw is True
    assert [r["listing_id"] for r in recs] == ["1001", "1002"]


def test_fetch_trade_type_pages_stops_on_repeated_page():
    same = _item("1001", deal=970_000_000)
    page = FakeEvalPage([
        _envelope(_result([same], has_next=True, last_info=[1, "1001"])),
        _envelope(_result([same], has_next=True, last_info=[1, "1001"])),  # 같은 쪽 반복
    ])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=3, delay=0,
        lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert used == 2
    assert len(recs) == 1
    assert err is None


def test_fetch_trade_type_pages_error_cases():
    # API isSuccess=false
    page = FakeEvalPage([_envelope(None, is_success=False, detail="C400")])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=2, delay=0, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert recs == [] and err == "API 오류(C400)" and used == 1 and saw is False

    # HTTP 429 → 즉시 중단
    page = FakeEvalPage([{"status": 429, "ok": False}])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=2, delay=0, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert recs == [] and err == "HTTP 429" and status == 429 and used == 1

    # fetch 예외(TypeError: Failed to fetch 등) — 사유를 그대로 남긴다
    page = FakeEvalPage([{"status": 0, "ok": False, "error": "TypeError: Failed to fetch"}])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=2, delay=0, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert recs == [] and err == "TypeError: Failed to fetch" and used == 1


def test_fetch_trade_type_pages_complex_name_mismatch():
    page = FakeEvalPage([
        _envelope(_result([_item("1001", deal=970_000_000, complex_name="다른아파트")])),
    ])
    recs, err, used, status, saw = pw._fetch_trade_type_pages(
        page, cno_str="109893", complex_id=1040, complex_name=COMPLEX_NAME,
        trade_type="sale", trade_code="A1", max_pages=2, delay=0, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert recs == [] and saw is False and used == 1
    assert err.startswith("단지명 불일치") and "다른아파트" in err


# ── 4. 차단 URL 판정 ──────────────────────────────────────────────────────────
def test_is_blocked_url_ignores_layer_query_but_flags_auth_paths():
    assert pw._is_blocked_url("https://fin.land.naver.com/map?layer=abblockcd&zoom=15") is False
    assert pw._is_blocked_url("https://fin.land.naver.com/complexes/109893") is False
    assert pw._is_blocked_url("https://nid.naver.com/nidlogin.login") is True
    assert pw._is_blocked_url("https://fin.land.naver.com/captcha") is True
    assert pw._is_blocked_url("https://fin.land.naver.com/error/429") is True


# ── 5. 단지 단위 흐름 ─────────────────────────────────────────────────────────
def test_fetch_naver_complex_in_page_end_to_end_with_fake_page():
    page = FakePage([
        _envelope(_result([_item("1001", deal=970_000_000), _item("1002", deal=990_000_000, area=59.9)])),
        _envelope(_result([_item("2001", trade="B1", warranty=650_000_000)])),
        _envelope(_result([_item("3001", trade="B2", warranty=20_000_000, rent=2_300_000)])),
    ])
    recs, errs, skips, used, blocked = pw.fetch_naver_complex_in_page(
        page, "109893", complex_id=1040, complex_name=COMPLEX_NAME,
        policy=POLICY, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert blocked is False and errs == {} and skips == {}
    assert used == 4  # 단지 페이지 1회 + 매매·전세·월세 각 1쪽
    assert page.visited == ["https://fin.land.naver.com/complexes/109893"]
    assert [b["tradeTypes"] for b in page.bodies] == [["A1"], ["B1"], ["B2"]]
    assert [r["listing_id"] for r in recs["sale"]] == ["1001"]
    assert recs["jeonse"][0]["deposit"] == 65000
    assert recs["monthly"][0]["deposit"] == 2000 and recs["monthly"][0]["monthly_rent"] == 230
    # 리스너 정리 확인
    assert page.handlers.get("response") == []


def test_fetch_naver_complex_in_page_stops_on_block_screen():
    page = FakePage([], title="자동입력 방지")
    recs, errs, skips, used, blocked = pw.fetch_naver_complex_in_page(
        page, "109893", complex_id=1040, complex_name=COMPLEX_NAME,
        policy=POLICY, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert blocked is True and used == 1 and recs == {}
    assert set(errs) == {"sale", "jeonse", "monthly"}
    assert all("인증/차단 화면 감지" in v for v in errs.values())
    assert page.bodies == []


def test_fetch_naver_complex_in_page_goto_429_blocks():
    page = FakePage([], goto_status=429)
    recs, errs, skips, used, blocked = pw.fetch_naver_complex_in_page(
        page, "109893", complex_id=1040, complex_name=COMPLEX_NAME,
        policy=POLICY, lo=82.0, hi=87.0, sleep=lambda s: None,
    )
    assert blocked is True and recs == {}
    assert errs["sale"] == "HTTP 429 (페이지 진입 차단)"
