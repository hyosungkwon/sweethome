"""Playwright(Chromium) 실제 브라우저 세션 기반 기흥역세권 6단지 84㎡ 네이버 호가 수집기.

왜 Playwright인가:
- GitHub Actions 데이터센터 IP 및 단순 urllib 요청은 네이버 부동산에서
  타임아웃 또는 ``HTTP 429`` 를 반환한다.
- 24시간 운영되는 로컬 Windows PC에서 실제 Chromium 브라우저로 단지 페이지에 정상 진입해
  브라우저 세션(쿠키·SPA 헤더)으로 공개 매물 JSON을 수집한다.

2026-12-23 호가 수집 중단 원인과 fin.land 전환:
- 네이버가 ``new.land.naver.com`` 을 닫고 ``fin.land.naver.com`` 으로 옮겼다.
  이제 새 사이트 SPA 안에서만 ``POST /front-api/v1/complex/article/list`` 가 열린다
  (일반 HTTP 요청·옛 ``/api/articles/complex/{no}`` 는 404/타임아웃 또는 ``TypeError: Failed to fetch``).
- 응답은 ``{isSuccess, detailCode, message, result:{list:[...], totalCount, hasNextPage, seed, lastInfo, nextPageToken?}}``
  이고 항목은 ``representativeArticleInfo``(금액은 원 단위) + ``duplicatedArticleInfo.realtorCount`` 로 온다.
  ``parse_fin_land_articles`` 가 기존 정규화 파이프라인(``normalize_record``)에 맞는 모양으로 변환한다.

설계 원칙 (docs/listings-source.md 준수):
- 로그인 쿠키·개인 세션을 쓰지 않는다(매 실행 깨끗한 임시 브라우저 컨텍스트).
- CAPTCHA·로그인 리다이렉트·429/403 차단 시 우회·풀이 시도 없이 즉시 해당 단지를 중단하고
  사유를 기록한 뒤 기존 스냅샷을 유지한다.
- 화면 캡처·HTML 원문·중개사 상호·전화번호는 저장하지 않는다(``realtor_count`` 숫자만).
- 정규화·어제 대비 변동·3개월 실거래 중위가·의견 템플릿·JSON 출력은 ``collect_listings.py``
  단일 파이프라인을 그대로 재사용한다(중복 구현 금지).

실행 예:
    python backend/scripts/collect_listings_playwright.py --dry-run
    python backend/scripts/collect_listings_playwright.py --complex 1040 --dry-run
    python backend/scripts/collect_listings_playwright.py --out frontend/public/data --sync-meta
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
import urllib.parse
import uuid
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.collect_listings import (  # noqa: E402
    ALL_TRADE_TYPES,
    DEFAULT_CONFIG,
    DEFAULT_OUT,
    DEFAULT_TRADE_TYPES_CFG,
    _is_block_error,
    _load_json,
    _name_matches,
    _resolve_complex_pages,
    _write_json,
    append_listings_history,
    normalize_record,
    parse_trade_types,
    run_collect,
    sync_listing_alerts,
)

FIN_ORIGIN = "https://fin.land.naver.com"
FIN_COMPLEX_PAGE_URL = "https://fin.land.naver.com/complexes/{no}"
FIN_ARTICLE_LIST_PATH = "/front-api/v1/complex/article/list"
FIN_ARTICLE_PAGE_SIZE = 30  # 사이트 요청 스키마 상한(size <= 30)
FIN_ARTICLE_SORT = "PRICE_ASC"
BLOCK_URL_TOKENS = ("nid.naver.com", "captcha", "block", "error/403", "error/429")


def _is_blocked_url(url: str) -> bool:
    """차단/인증 페이지 URL 판정 — 호스트·경로만 본다.

    fin.land 지도 URL 의 ``layer=`` 는 base64 라 쿼리 전체를 검사하면 ``block`` 같은 글자에
    우연히 걸릴 수 있어 쿼리·프래그먼트는 제외한다.
    """
    try:
        parts = urllib.parse.urlsplit(url or "")
    except ValueError:
        return False
    target = f"{parts.hostname or ''}{parts.path or ''}".lower()
    return any(tok in target for tok in BLOCK_URL_TOKENS)


def _detect_page_block(page) -> str | None:
    """CAPTCHA·로그인 리다이렉트·차단 화면 감지 시 즉시 중단 사유 반환(우회 금지)."""
    cur_url = page.url or ""
    if _is_blocked_url(cur_url):
        return f"차단/인증 페이지 리다이렉트({cur_url[:80]})"
    try:
        title = (page.title() or "").lower()
        if "captcha" in title or "자동입력" in title or "로그인" in title:
            return f"인증/차단 화면 감지({title[:60]})"
    except Exception:
        pass
    return None


# ── fin.land(front-api/v1) 요청·응답 변환 ─────────────────────────────────────
FIN_ARTICLE_FETCH_JS = """async ({ path, body }) => {
    try {
        const r = await fetch(path, {
            method: 'POST',
            credentials: 'include',
            headers: { 'content-type': 'application/json', 'accept': 'application/json, text/plain, */*' },
            body: JSON.stringify(body),
        });
        const text = await r.text();
        let json = null;
        try { json = JSON.parse(text); } catch {}
        return { status: r.status, ok: r.ok, json };
    } catch (e) {
        return { status: 0, ok: false, error: String(e) };
    }
}"""


def _fin_won_to_manwon(value) -> int | None:
    """fin.land 금액(원) → 만원 정수. 0·음수·비숫자는 None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        won = float(value)
    except (TypeError, ValueError):
        return None
    if won <= 0:
        return None
    return int(round(won / 10_000))


def build_fin_article_body(
    cno_str: str | int,
    trade_code: str,
    *,
    page_size: int = FIN_ARTICLE_PAGE_SIZE,
    last_info=None,
    seed: str | None = None,
    page_token: str | None = None,
) -> dict:
    """fin.land ``/complex/article/list`` POST 본문(사이트 번들 요청 스키마 기준)."""
    cno = str(cno_str)
    body = {
        "size": int(page_size),
        "complexNumber": int(cno) if cno.isdigit() else cno,
        "tradeTypes": [trade_code],
        "pyeongTypes": [],
        "dongNumbers": [],
        "userChannelType": "PC",
        "articleSortType": FIN_ARTICLE_SORT,
        "lastInfo": list(last_info or []),
    }
    if seed:
        body["seed"] = str(seed)
    if page_token:
        body["pageToken"] = str(page_token)
    return body


def fin_complex_name_from_items(items) -> str:
    for it in items or []:
        rep = it.get("representativeArticleInfo") if isinstance(it, dict) else None
        if isinstance(rep, dict):
            name = str(rep.get("complexName") or "").strip()
            if name:
                return name
    return ""


def fin_item_to_article(item: dict, trade_code: str = "") -> dict | None:
    """fin.land 목록 항목(대표 매물 + 중복 묶음) → 옛 articleList 레코드와 같은 평면 dict.

    새 API 는 같은 물건을 여러 중개사가 올린 것을 한 줄(representativeArticleInfo)로 묶고
    중개사 수를 ``duplicatedArticleInfo.realtorCount`` 로 준다. 금액은 원 단위다.
    """
    if not isinstance(item, dict):
        return None
    rep = item.get("representativeArticleInfo")
    if not isinstance(rep, dict):
        return None
    art_no = str(rep.get("articleNumber") or "").strip()
    if not art_no:
        return None
    api_tt = str(rep.get("tradeType") or trade_code or "").strip().upper()
    price = rep.get("priceInfo") if isinstance(rep.get("priceInfo"), dict) else {}
    space = rep.get("spaceInfo") if isinstance(rep.get("spaceInfo"), dict) else {}
    detail = rep.get("articleDetail") if isinstance(rep.get("articleDetail"), dict) else {}
    verify = rep.get("verificationInfo") if isinstance(rep.get("verificationInfo"), dict) else {}
    dup = item.get("duplicatedArticleInfo") if isinstance(item.get("duplicatedArticleInfo"), dict) else {}
    realtor_count = dup.get("realtorCount")
    art = {
        "articleNo": art_no,
        "buildingName": rep.get("dongName"),
        "floorInfo": detail.get("floorInfo"),
        "area2": space.get("exclusiveSpace"),
        "tradeTypeCode": api_tt,
        "articleConfirmYmd": verify.get("articleConfirmDate"),
        "sameAddrCnt": realtor_count if realtor_count is not None else 1,
    }
    if api_tt == "A1":
        art["asking_price"] = _fin_won_to_manwon(price.get("dealPrice"))
    elif api_tt == "B1":
        art["deposit"] = _fin_won_to_manwon(price.get("warrantyPrice")) or _fin_won_to_manwon(price.get("dealPrice"))
    elif api_tt == "B2":
        art["deposit"] = _fin_won_to_manwon(price.get("warrantyPrice"))
        art["monthly_rent"] = _fin_won_to_manwon(price.get("rentPrice")) or 0
    return art


def parse_fin_land_articles(
    result: dict,
    *,
    complex_id: int,
    complex_name: str,
    lo,
    hi,
    trade_type: str = "sale",
    expected_trade_code: str | None = None,
) -> list[dict]:
    """fin.land article/list 응답의 ``result``({'list': [...]}) → 정규화 레코드."""
    expected_code = str(
        expected_trade_code or (DEFAULT_TRADE_TYPES_CFG.get(trade_type) or {}).get("naver") or ""
    ).upper()
    items = (result or {}).get("list") if isinstance(result, dict) else None
    out: list[dict] = []
    for item in items or []:
        art = fin_item_to_article(item, expected_code)
        if not art:
            continue
        api_tt = str(art.get("tradeTypeCode") or "").upper()
        if expected_code and api_tt and api_tt != expected_code:
            continue
        rec = normalize_record(
            art,
            complex_id=complex_id,
            complex_name=complex_name,
            source="naver",
            lo=lo,
            hi=hi,
            trade_type=trade_type,
        )
        if rec:
            out.append(rec)
    return out


def _fin_article_request(page, body: dict) -> dict:
    """fin.land 페이지 세션(쿠키 포함) 안에서 article/list 를 POST 호출한다."""
    try:
        res = page.evaluate(FIN_ARTICLE_FETCH_JS, {"path": FIN_ARTICLE_LIST_PATH, "body": body})
    except Exception as e:
        return {"status": 0, "ok": False, "error": f"{type(e).__name__}: {str(e)[:160]}"}
    return res if isinstance(res, dict) else {"status": 0, "ok": False, "error": "응답 없음"}


def _dedupe_records(records: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for rec in records:
        lid = str(rec.get("listing_id") or "")
        if lid and lid in seen:
            continue
        if lid:
            seen.add(lid)
        out.append(rec)
    return out


def _fetch_trade_type_pages(
    page,
    *,
    cno_str: str,
    complex_id: int,
    complex_name: str,
    trade_type: str,
    trade_code: str,
    max_pages: int,
    delay: float,
    lo: float,
    hi: float,
    sleep=time.sleep,
    expected_naver_name: str = "",
) -> tuple[list[dict], str | None, int, int, bool]:
    """fin.land ``/front-api/v1/complex/article/list``(POST)를 max_pages까지 in-page fetch한다.

    반환: (records, err, requests_made, last_http_status, saw_valid_schema)
    """
    records: list[dict] = []
    last_err: str | None = None
    last_status = 0
    saw_valid_schema = False
    requests_made = 0
    last_info: list = []
    page_token: str | None = None
    seed = str(uuid.uuid4())
    seen_articles: set[str] = set()

    for pno in range(1, max_pages + 1):
        body = build_fin_article_body(
            cno_str, trade_code, last_info=last_info, seed=seed, page_token=page_token
        )
        requests_made += 1
        res = _fin_article_request(page, body)
        status = int(res.get("status") or 0)
        last_status = status
        if status in (401, 403, 429):
            last_err = f"HTTP {status}"
            break
        envelope = res.get("json")
        if not res.get("ok") or not isinstance(envelope, dict):
            last_err = str(res.get("error") or f"HTTP {status}")
            break
        result = envelope.get("result")
        if envelope.get("isSuccess") is False or not isinstance(result, dict):
            detail = envelope.get("detailCode") or envelope.get("message") or "result 없음"
            last_err = f"API 오류({detail})"
            break

        seed = str(result.get("seed") or seed)
        items = result.get("list")
        if isinstance(items, list):
            saw_valid_schema = True

        api_name = fin_complex_name_from_items(items)
        if api_name and not (
            _name_matches(api_name, complex_name)
            or (expected_naver_name and _name_matches(api_name, expected_naver_name))
        ):
            return [], f"단지명 불일치(응답 '{api_name}' ≠ 설정 '{complex_name}') — 매핑 확인 필요", requests_made, status, False

        items = items or []
        records.extend(
            parse_fin_land_articles(
                result,
                complex_id=complex_id,
                complex_name=complex_name,
                lo=lo,
                hi=hi,
                trade_type=trade_type,
                expected_trade_code=trade_code,
            )
        )
        raw_ids = [
            str(((it or {}).get("representativeArticleInfo") or {}).get("articleNumber") or "")
            for it in items
            if isinstance(it, dict)
        ]
        fresh = [aid for aid in raw_ids if aid and aid not in seen_articles]
        seen_articles.update(aid for aid in raw_ids if aid)

        has_more = bool(result.get("hasNextPage"))
        if not has_more or not items:
            last_err = None
            break
        next_token = str(result.get("nextPageToken") or "").strip()
        next_last = result.get("lastInfo")
        if not fresh:
            # 커서가 없거나 같은 쪽을 되풀이 — 무한 루프 방지
            last_err = None
            break
        if next_token:
            page_token = next_token
            if isinstance(next_last, list):
                last_info = next_last
        elif isinstance(next_last, list) and next_last:
            page_token = None
            last_info = next_last
        else:
            last_err = None
            break
        if pno < max_pages:
            sleep(delay + random.uniform(0.3, 1.0))

    records = _dedupe_records(records)
    return records, last_err, requests_made, last_status, saw_valid_schema


def fetch_naver_complex_in_page(
    page,
    complex_no: str | int,
    *,
    complex_id: int,
    complex_name: str,
    policy: dict,
    lo: float,
    hi: float,
    sleep=time.sleep,
    trade_types: list[str] | tuple[str, ...] = ALL_TRADE_TYPES,
    trade_types_cfg: dict | None = None,
    complex_meta: dict | None = None,
) -> tuple[dict[str, list[dict]], dict[str, str], dict[str, str], int, bool]:
    """실제 Chromium 페이지 세션으로 단일 단지의 매매(A1)·전세(B1)·월세(B2) 84㎡ 매물을 수집한다.

    fin.land(2026-10 하반기 new.land 대체)는 SPA 안 fetch 로만 front-api 가 열린다:
    - ``https://fin.land.naver.com/complexes/{no}`` 로 1회 진입해 쿠키(NNB 등)를 받고,
      같은 페이지에서 거래 유형별로 ``POST /front-api/v1/complex/article/list`` 를 호출한다
      (페이지당 30건, ``seed``·``lastInfo``/``pageToken`` 커서).
    """
    active_tts = parse_trade_types(trade_types)
    tcfg_all = {**DEFAULT_TRADE_TYPES_CFG, **(trade_types_cfg or {})}
    meta = complex_meta or {}
    delay = float(policy.get("delay_seconds") or 2.5)
    cno_str = str(complex_no)

    api_responses: list[int] = []

    def on_response(resp) -> None:
        url = resp.url or ""
        if "land.naver.com/front-api/" in url:
            try:
                api_responses.append(int(resp.status or 0))
            except Exception:
                api_responses.append(0)

    page.on("response", on_response)

    requests_made = 0
    recs_by_type: dict[str, list[dict]] = {}
    errs_by_type: dict[str, str] = {}
    skips_by_type: dict[str, str] = {}
    blocked = False

    def _enter_page() -> str | None:
        nonlocal requests_made, blocked
        api_responses.clear()
        page_url = FIN_COMPLEX_PAGE_URL.format(no=urllib.parse.quote(cno_str))
        requests_made += 1
        try:
            resp = page.goto(page_url, wait_until="domcontentloaded", timeout=25000)
            if resp is not None and resp.status in (403, 429):
                blocked = True
                return f"HTTP {resp.status} (페이지 진입 차단)"
        except Exception as e:
            return f"페이지 로드 실패: {type(e).__name__}: {str(e)[:120]}"

        # SPA 가 front-api 를 부르기 시작하면 세션 쿠키가 준비된 것(최대 8초 대기)
        for _ in range(16):
            if api_responses:
                break
            page.wait_for_timeout(500)
        page.wait_for_timeout(600)

        block_reason = _detect_page_block(page)
        if block_reason:
            blocked = True
            return block_reason
        return None

    try:
        entry_err = _enter_page()
        if entry_err:
            for tt in active_tts:
                errs_by_type[tt] = entry_err
            return recs_by_type, errs_by_type, skips_by_type, requests_made, blocked

        expected_naver_name = str(meta.get("naver_complex_name") or "").strip()

        for tt_idx, tt in enumerate(active_tts):
            trade_code = (tcfg_all.get(tt) or DEFAULT_TRADE_TYPES_CFG[tt]).get("naver", "A1")
            tt_pages = _resolve_complex_pages(meta, tt, tcfg_all, policy)

            recs, err, used, status, saw_schema = _fetch_trade_type_pages(
                page,
                cno_str=cno_str,
                complex_id=complex_id,
                complex_name=complex_name,
                trade_type=tt,
                trade_code=trade_code,
                max_pages=tt_pages,
                delay=delay,
                lo=lo,
                hi=hi,
                sleep=sleep,
                expected_naver_name=expected_naver_name,
            )
            requests_made += used

            # 401/403(세션 만료·일시 거절)이면 페이지를 다시 열어 쿠키를 새로 받고 1회만 재시도
            if not recs and status in (401, 403):
                sleep(delay)
                re_err = _enter_page()
                if not re_err:
                    recs, err, used2, status, saw_schema2 = _fetch_trade_type_pages(
                        page,
                        cno_str=cno_str,
                        complex_id=complex_id,
                        complex_name=complex_name,
                        trade_type=tt,
                        trade_code=trade_code,
                        max_pages=tt_pages,
                        delay=delay,
                        lo=lo,
                        hi=hi,
                        sleep=sleep,
                        expected_naver_name=expected_naver_name,
                    )
                    requests_made += used2
                    saw_schema = saw_schema or saw_schema2
                else:
                    err = re_err

            if err and not recs:
                errs_by_type[tt] = err
                if status == 429 or _is_block_error(err):
                    blocked = True
                    if status == 429:
                        # 429 즉시 중단(우회 금지)
                        for rest_tt in active_tts[tt_idx + 1:]:
                            errs_by_type[rest_tt] = err
                        break
            elif tt == "sale" and not recs:
                skips_by_type[tt] = "매물 0건(응답 스키마/면적 필터 확인 필요) — 이전 데이터 유지"
            elif not recs and not saw_schema:
                errs_by_type[tt] = "응답 스키마 오류(articleList 없음)"
            else:
                recs_by_type[tt] = recs

            if tt_idx < len(active_tts) - 1:
                sleep(max(0.8, delay * 0.5) + random.uniform(0.2, 0.6))

        return recs_by_type, errs_by_type, skips_by_type, requests_made, blocked
    finally:
        try:
            page.remove_listener("response", on_response)
        except Exception:
            pass


def fetch_naver_complexes_playwright(
    sources: dict,
    *,
    policy: dict,
    lo: float,
    hi: float,
    headless: bool = True,
    sleep=time.sleep,
    trade_types: list[str] | tuple[str, ...] = ALL_TRADE_TYPES,
    trade_types_cfg: dict | None = None,
) -> dict:
    """Playwright Chromium 단일 세션으로 대상 단지 목록의 매매·전세·월세 매물을 순차 수집한다."""
    active_tts = parse_trade_types(trade_types)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        err = f"playwright 미설치({e}) — pip install playwright && playwright install chromium"
        return {
            "records": {},
            "failures": {str(cid): {tt: err for tt in active_tts} for cid in sources},
            "skipped": {},
            "requests": 0,
            "partial": False,
            "blocked_at": None,
        }

    records_by_complex: dict[str, dict[str, list[dict]]] = {}
    failures: dict[str, dict[str, str]] = {}
    skipped: dict[str, dict[str, str]] = {}
    requests_made = 0
    max_requests = int(policy.get("max_requests_total") or 160)
    deadline = time.monotonic() + float(policy.get("max_seconds_total") or 900)
    delay = float(policy.get("delay_seconds") or 2.5)
    consecutive_block_abort = int(policy.get("consecutive_block_abort") or 3)
    consecutive_blocks = 0
    partial = False
    blocked_at: str | None = None
    user_agent = policy.get("user_agent") or (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            user_agent=user_agent,
            locale="ko-KR",
            timezone_id="Asia/Seoul",
            viewport={"width": 1280, "height": 900},
        )
        # 불필요한 이미지·폰트·미디어 요청을 줄여 네이버 서버 부하와 실행 시간을 최소화한다.
        context.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ("image", "font", "media")
            else route.continue_(),
        )
        page = context.new_page()

        try:
            items = list(sources.items())
            aborted = False
            for idx, (cid, meta) in enumerate(items):
                cid_str = str(cid)
                if aborted:
                    msg = f"연속 차단 중단({consecutive_block_abort}회, blocked_at={blocked_at}) — 요청 생략"
                    skipped[cid_str] = {tt: msg for tt in active_tts}
                    continue
                if not meta.get("enabled", True):
                    skipped[cid_str] = {tt: "config에서 enabled=false" for tt in active_tts}
                    continue
                complex_no = meta.get("naver_complex_no")
                if not complex_no:
                    skipped[cid_str] = {tt: "네이버 단지번호 미입력(config 큐레이션 전)" for tt in active_tts}
                    continue
                if requests_made >= max_requests:
                    msg = f"요청 상한({max_requests}회) 도달 — 다음 실행으로 미룸"
                    skipped[cid_str] = {tt: msg for tt in active_tts}
                    continue
                if time.monotonic() > deadline:
                    msg = "수집 시간 상한 도달 — 다음 실행으로 미룸"
                    skipped[cid_str] = {tt: msg for tt in active_tts}
                    continue

                recs_map, errs_map, skips_map, used, was_blocked = fetch_naver_complex_in_page(
                    page,
                    complex_no,
                    complex_id=int(cid),
                    complex_name=meta.get("complex_name") or "?",
                    policy=policy,
                    lo=lo,
                    hi=hi,
                    sleep=sleep,
                    trade_types=active_tts,
                    trade_types_cfg=trade_types_cfg,
                    complex_meta=meta,
                )
                requests_made += used
                if recs_map:
                    records_by_complex[cid_str] = recs_map
                if errs_map:
                    failures[cid_str] = errs_map
                    print(
                        f"[Listings/Playwright] {cid_str}({meta.get('complex_name')}) 일부/전체 중단(우회 금지): {errs_map}",
                        file=sys.stderr,
                    )
                if skips_map:
                    skipped[cid_str] = skips_map
                    print(
                        f"[Listings/Playwright] {cid_str}({meta.get('complex_name')}) skip: {skips_map}",
                        file=sys.stderr,
                    )

                if was_blocked and not recs_map:
                    consecutive_blocks += 1
                    if consecutive_blocks >= consecutive_block_abort:
                        partial = True
                        blocked_at = cid_str
                        aborted = True
                        print(
                            f"[Listings/Playwright] 연속 {consecutive_blocks}단지 차단 감지(blocked_at={cid_str}) — 즉시 중단(우회 금지)",
                            file=sys.stderr,
                        )
                elif recs_map:
                    consecutive_blocks = 0

                if idx < len(items) - 1 and not aborted:
                    sleep(delay + random.uniform(0.5, 1.5))
        finally:
            context.close()
            browser.close()

    return {
        "records": records_by_complex,
        "failures": failures,
        "skipped": skipped,
        "requests": requests_made,
        "partial": partial,
        "blocked_at": blocked_at,
    }


def sync_listings_meta(out_dir: Path) -> bool:
    """listings_index.json의 최신 매물 요약 메타를 meta.json에 동기화한다."""
    meta_path = Path(out_dir) / "meta.json"
    li_path = Path(out_dir) / "listings_index.json"
    if not meta_path.exists() or not li_path.exists():
        return False
    meta = _load_json(meta_path)
    li = _load_json(li_path)
    if not isinstance(meta, dict) or not isinstance(li, dict):
        return False

    if li.get("available"):
        c_map = li.get("complexes") or {}
        as_ofs = [b.get("as_of") for b in c_map.values() if isinstance(b, dict) and b.get("as_of")]
        meta["listings_available"] = True
        meta["listings_rent_available"] = bool(li.get("rent_available"))
        meta["listings_as_of"] = max(as_ofs) if as_ofs else (li.get("generated_at") or "")[:10]
        meta["listings_source"] = li.get("source")
        meta["listings_complex_count"] = len(c_map)
        meta["listings_bargain_count"] = sum(
            int((b or {}).get("bargain_count") or 0) for b in c_map.values()
        )
    else:
        meta["listings_available"] = False
        meta["listings_rent_available"] = False
        meta["listings_as_of"] = None
        meta["listings_source"] = None
        meta["listings_complex_count"] = 0
        meta["listings_bargain_count"] = 0

    _write_json(meta_path, meta)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="SweetHome Playwright(Chromium) 네이버 매물(매매·전세·월세) 호가 수집기 (로컬 PC 전용)"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="frontend/public/data 경로")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="단지 매핑 설정 JSON")
    parser.add_argument("--complex", type=str, default=None, help="단지 1개만 수집 (예: 1040)")
    parser.add_argument("--trade-types", type=str, default="sale,jeonse,monthly",
                        help="수집할 거래 유형 쉼표 구분 (기본: sale,jeonse,monthly)")
    parser.add_argument("--db", type=Path, default=None, help="실거래 DB (없으면 complex_tx/*.json 사용)")
    parser.add_argument("--headed", action="store_true", help="브라우저 창을 표시해 디버깅")
    parser.add_argument("--sync-meta", action="store_true", help="meta.json의 listings_* 필드도 함께 동기화")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 요약만 출력")
    args = parser.parse_args(argv)

    result = run_collect(
        out_dir=args.out,
        config_path=args.config,
        source="playwright",
        only_complex=args.complex,
        db_path=args.db,
        dry_run=args.dry_run,
        playwright_headless=not args.headed,
        trade_types=args.trade_types,
    )
    if not args.dry_run and result.get("available"):
        try:
            hist = append_listings_history(args.out)
            result["history_updated"] = bool(hist)
        except Exception as e:
            result["history_updated"] = False
            print(
                f"[Listings/Playwright] 경고: listings_history.json 갱신 실패(수집 결과는 유지): {e}",
                file=sys.stderr,
            )
    if args.sync_meta and not args.dry_run:
        result["meta_synced"] = sync_listings_meta(args.out)
        result["listing_alerts_synced"] = sync_listing_alerts(args.out)

    tsum = result.get("type_summary") or {}
    parts = [
        f"{tt}(성공 {info.get('ok', 0)}/실패 {info.get('fail', 0)})"
        for tt, info in tsum.items()
    ]
    print(f"[Listings/Playwright] 유형별 수집 요약: {' · '.join(parts)} | 요청 {result.get('requests', 0)}회 | partial={result.get('partial')}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["available"]:
        detail = result.get("failures") or result.get("skipped")
        print(f"[Listings/Playwright] 매물 수집 실패 — 기존 데이터/웹 동작은 유지됩니다. 사유: {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
