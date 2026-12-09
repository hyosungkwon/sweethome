"""등록 매물(호가) 수집·정규화 스크립트 (작업 5 — 기흥역세권 6단지 84㎡ 매매).

하는 일
1. ``config/listing_sources.json`` 의 수동 큐레이션 매핑으로 6개 단지의 매매 매물을 모은다.
   - 1순위: 네이버 부동산 비공식 JSON (``/api/articles/complex/{no}``)
   - 2순위: 호갱노노 (A단계에서는 미구현 — 1순위가 3일 연속 실패한 단지에만 붙인다)
   - 폴백: ``listings_manual.json`` (NAS n8n·로컬 브라우저·수동 정리 파일) → ``import_listings.py``
   - ``--source none``: 수집 실패 경로를 강제로 재현하는 검증용 플래그
2. 어제 스냅샷(``list_<lawd>.json``)과 비교해 ``prev_asking_price``·``status``·``first_seen``·
   ``days_on_market``·``삭제`` 를 계산한다.
3. 실거래(해제·직거래 제외, 최근 3개월, 84㎡대) 중위가와 비교해 ``gap_pct``·``is_bargain``·
   ``next_floor_tx``·``summary_opinion``·``complex_opinion`` 을 만든다(5-3 결정적 템플릿).
4. ``listings_index.json``(대시보드·배지용, 작게)과 ``list_<lawd>.json``(단지별 매물 배열)을 쓴다.

설계 원칙
- **실패해도 빌드가 깨지지 않는다.** 매물은 '있으면 좋은' 부가 데이터다. 수집이 막히면
  ``available: false``(이전 데이터가 있으면 그 단지만 ``stale: true`` 유지)로 내보내고 종료 코드 0.
- **추정 금지.** 실거래 표본 3건 미만이면 중위·갭·급매 판정은 ``null``.
- **개인정보·중개사 정보 저장 금지.** 중개사 상호·전화번호는 저장하지 않고 ``realtor_count`` 숫자만.
- **웹 화면·HTML 원문 저장 금지.** 매물 JSON 필드만 남긴다.

실행 예
    python backend/scripts/collect_listings.py --source none
    python backend/scripts/collect_listings.py --source naver --complex 1040
    python backend/scripts/import_listings.py --file listings_manual.json
    python backend/scripts/collect_listings.py --source naver --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.listing_analysis import (  # noqa: E402
    AREA_MAX_DEFAULT,
    AREA_MIN_DEFAULT,
    REMOVED_RETENTION_DAYS,
    STATUS_DOWN,
    STATUS_FLAT,
    STATUS_NEW,
    STATUS_REMOVED,
    STATUS_UP,
    area_in_range,
    area_label,
    build_complex_opinion,
    build_summary_opinion,
    change_pct,
    compute_tx_metrics,
    gap_pct,
    is_bargain,
    median_int,
    nearest_floor_tx,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "config" / "listing_sources.json"
DEFAULT_OUT = REPO_ROOT / "frontend" / "public" / "data"
MANUAL_FILE_CANDIDATES = (
    REPO_ROOT / "listings_manual.json",
    REPO_ROOT / "data" / "listings_manual.json",
    DEFAULT_OUT / "listings_manual.json",
)
NAVER_ARTICLE_URL = "https://new.land.naver.com/api/articles/complex/{no}"
DEFAULT_TRADE_TYPES_CFG = {
    "sale": {"naver": "A1", "label": "매매", "default_pages": 2},
    "jeonse": {"naver": "B1", "label": "전세", "default_pages": 1},
    "monthly": {"naver": "B2", "label": "월세", "default_pages": 1},
}
ALL_TRADE_TYPES = ("sale", "jeonse", "monthly")
RENT_TRADE_TYPES = ("jeonse", "monthly")
RENT_MIN_SAMPLES = 3
LIST_FILE_MAX_BYTES = 250 * 1024
INDEX_FILE_MAX_BYTES = 60 * 1024
HISTORY_SCHEMA_VERSION = 1
HISTORY_MAX_DAYS = 60
RELISTING_WINDOW_DAYS = 14

SOURCE_LABEL = {
    "naver": "naver_land",
    "playwright": "naver_land_browser",
    "manual": "manual_file",
    "hogangnono": "hogangnono",
}


def parse_trade_types(raw) -> list[str]:
    """'sale,jeonse,monthly' 또는 리스트 → 유효한 거래 유형 목록."""
    if raw is None:
        return list(ALL_TRADE_TYPES)
    if isinstance(raw, str):
        parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    else:
        parts = [str(p).strip().lower() for p in raw if str(p).strip()]
    out: list[str] = []
    for p in parts:
        if p in DEFAULT_TRADE_TYPES_CFG and p not in out:
            out.append(p)
    return out or list(ALL_TRADE_TYPES)


def _is_block_error(err: str | None) -> bool:
    """403/429/캡차/차단 응답 여부 — 우회 금지, 연속 차단 시 즉시 중단 판정용."""
    if not err:
        return False
    low = str(err).lower()
    return any(tok in low for tok in ("http 429", "http 403", "429", "403", "captcha", "캡차", "차단", "자동입력"))


def _resolve_complex_pages(meta: dict, trade_type: str, trade_types_cfg: dict, policy: dict) -> int:
    pages_map = meta.get("pages") if isinstance(meta.get("pages"), dict) else {}
    if trade_type in pages_map and pages_map[trade_type] is not None:
        val = int(pages_map[trade_type])
    else:
        tcfg = trade_types_cfg.get(trade_type) or DEFAULT_TRADE_TYPES_CFG.get(trade_type) or {}
        val = int(tcfg.get("default_pages") or policy.get("max_pages_per_complex") or 2)
    cap = int(policy.get("max_pages_per_complex") or 3)
    return max(1, min(val, cap))


# ── 공통 유틸 ────────────────────────────────────────────────────────────────
def _load_json(path):
    if path is None:
        return None
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_json(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def _today(now: datetime | None = None) -> str:
    return (now or datetime.now(KST)).strftime("%Y-%m-%d")


def _days_between(a: str | None, b: str | None) -> int | None:
    if not a or not b:
        return None
    try:
        return (date.fromisoformat(str(b)[:10]) - date.fromisoformat(str(a)[:10])).days
    except ValueError:
        return None


_NUM_RE = re.compile(r"[-+]?\d[\d,]*\.?\d*")


def _num(text) -> float | None:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    m = _NUM_RE.search(str(text))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def parse_price_manwon(text) -> int | None:
    """'9억 7,000' / '97,000' / '9억7,000만' / '12억' → 만원 정수."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return int(round(float(text)))
    raw = str(text).replace(",", "").strip()
    if not raw:
        return None
    if "억" in raw:
        head, _, tail = raw.partition("억")
        eok = _num(head)
        if eok is None:
            return None
        rest = _num(tail) if tail.strip() else 0.0
        return int(round(eok * 10000 + (rest or 0)))
    val = _num(raw)
    return int(round(val)) if val is not None else None


FLOOR_LABEL_MAP = {"저": "저층", "중": "중층", "고": "고층"}


def parse_floor_info(text) -> tuple[int | None, int | None, str | None]:
    """네이버 '해당층/총층' 표기 → (floor, total_floor, floor_label).

    - ``8/37`` · ``8층/37층`` → ``(8, 37, None)``  (실제 층이 숫자로 올 때)
    - ``저/37층`` · ``중(13~24층) / 37층`` → ``(None, 37, '저층'/'중층')``  (층 구간 표기)
    - ``37/37층`` → ``(37, 37, None)``  (실제 최상층과 구간 표기를 혼동하지 않는다)
    - 숫자가 없으면 ``(None, None, '저층'/'중층'/'고층' 또는 None)``
    """
    if text is None:
        return None, None, None
    if isinstance(text, (int, float)):
        return int(text), None, None
    raw = str(text).strip()
    if not raw:
        return None, None, None

    # '저(1~12층) / 37층'처럼 괄호 안 구간 안내 숫자를 층으로 오인하지 않도록 괄호를 먼저 제거한다.
    s = re.sub(r"\([^)]*\)", " ", raw)
    m = re.search(r"(저|중|고)", s)
    label = FLOOR_LABEL_MAP[m.group(1)] if m else None

    parts = [p for p in re.split(r"/", s) if p.strip()]
    part_nums = [[int(n) for n in re.findall(r"\d+", p)] for p in parts]

    if label:
        # 층 구간 표기 — 숫자는 모두 총층이며 해당 층은 알 수 없다.
        nums = [n for group in part_nums for n in group]
        return None, (nums[0] if nums else None), label

    if len(parts) >= 2 and part_nums[0] and part_nums[1]:
        return part_nums[0][0], part_nums[1][0], None

    nums = [int(n) for n in re.findall(r"\d+", s)]
    if not nums:
        return None, None, None
    return nums[0], (nums[1] if len(nums) > 1 else None), None


def parse_area(text) -> float | None:
    return _num(text)


def fallback_listing_id(
    complex_id: int,
    dong: str | None,
    floor,
    area,
    asking_price: int,
    floor_label: str | None = None,
    trade_type: str = "sale",
    monthly_rent: int = 0,
) -> str:
    """수집원이 매물 고유 ID를 주지 않을 때만 쓰는 대체 키.

    주의: 가격이 키에 포함되므로 호가가 바뀌면 키가 바뀐다(같은 매물이 '신규'로 중복 집계될 수 있음).
    그래서 merge 단계에서 (동, 층, 전용면적) 2차 매칭으로 prev_*·status를 복원한다.
    전월세(jeonse/monthly)는 매매와 같은 동·층·면적·금액이 겹칠 수 있으므로 trade_type을 해시에 반드시 포함한다.
    """
    floor_key = floor if floor is not None else (floor_label or "")
    if trade_type and trade_type != "sale":
        extra = f":{int(monthly_rent or 0)}" if trade_type == "monthly" else ""
        basis = f"{trade_type}:{complex_id}:{dong or ''}:{floor_key}:{float(area or 0):.1f}:{asking_price}{extra}"
    else:
        basis = f"{complex_id}:{dong or ''}:{floor_key}:{float(area or 0):.1f}:{asking_price}"
    return hashlib.sha1(basis.encode("utf-8")).hexdigest()[:12]


# ── 정규화 ──────────────────────────────────────────────────────────────────
def normalize_record(
    raw: dict,
    *,
    complex_id: int,
    complex_name: str,
    source: str,
    lo: float = AREA_MIN_DEFAULT,
    hi: float = AREA_MAX_DEFAULT,
    default_area: float | None = None,
    trade_type: str = "sale",
) -> dict | None:
    """수집원·수동 파일의 서로 다른 키 이름을 하나의 레코드로 정규화한다. 실패는 None.

    - trade_type='sale': 기존 매매 스키마 그대로(asking_price 사용, diff 0 보장).
    - trade_type='jeonse'/'monthly': deposit + monthly_rent 사용(asking_price 미포함).
    """
    if not isinstance(raw, dict):
        return None
    tt = str(trade_type or "sale").strip().lower()
    if tt not in DEFAULT_TRADE_TYPES_CFG:
        tt = "sale"

    dong_raw = raw.get("dong") or raw.get("aptDong") or raw.get("building_name") or raw.get("buildingName")
    dong = str(dong_raw).strip() if dong_raw else None
    if dong and dong.endswith("동") and len(dong) > 1:
        dong = dong[:-1].strip()
    floor, total_floor, floor_kind = parse_floor_info(
        raw.get("floor_info") if raw.get("floor_info") is not None else (
            raw.get("floorInfo") if raw.get("floorInfo") is not None else raw.get("floor")
        )
    )
    if raw.get("total_floor") is not None:
        _tf_floor, _tf_total, _ = parse_floor_info(raw.get("total_floor"))
        total_floor = _tf_total or _tf_floor or total_floor
    floor_label = str(raw.get("floor_label") or "").strip() or floor_kind
    if not floor_label and floor is not None:
        floor_label = f"{floor}층"

    area = parse_area(raw.get("area") if raw.get("area") is not None else raw.get("exclusive_area"))
    if area is None:
        area = parse_area(raw.get("area2"))
    if area is None:
        area = default_area
    if area is None or not area_in_range(area, lo, hi):
        return None

    confirmed_raw = raw.get("confirmed_date") or raw.get("confirmed_date_ymd") or raw.get("articleConfirmYmd")
    confirmed_str = str(confirmed_raw).strip() if confirmed_raw else ""
    if re.match(r"^\d{8}$", confirmed_str):
        confirmed = f"{confirmed_str[:4]}-{confirmed_str[4:6]}-{confirmed_str[6:8]}"
    elif re.match(r"^\d{4}-\d{2}-\d{2}", confirmed_str):
        confirmed = confirmed_str[:10]
    else:
        confirmed = None

    realtor_count = raw.get("realtor_count")
    if realtor_count is None:
        rc = raw.get("sameAddrCnt") if raw.get("sameAddrCnt") is not None else raw.get("realtorCount")
        realtor_count = int(_num(rc)) if _num(rc) is not None else None
    else:
        realtor_count = int(_num(realtor_count)) if _num(realtor_count) is not None else None

    if tt == "sale":
        asking = parse_price_manwon(
            raw.get("asking_price") if raw.get("asking_price") is not None else (
                raw.get("dealOrWarrantPrc") if raw.get("dealOrWarrantPrc") is not None else raw.get("price")
            )
        )
        if not asking or asking <= 0:
            return None

        listing_id = str(raw.get("listing_id") or raw.get("articleNo") or raw.get("id") or "").strip()
        if not listing_id:
            listing_id = fallback_listing_id(complex_id, dong, floor, area, asking, floor_label, trade_type="sale")

        return {
            "listing_id": listing_id,
            "complex_id": complex_id,
            "complex_name": complex_name,
            "dong": str(dong).strip() if dong else None,
            "floor": floor,
            "floor_label": floor_label,
            "total_floor": total_floor,
            "area": round(float(area), 2),
            "area_label": str(raw.get("area_label") or area_label(area, lo, hi)),
            "asking_price": int(asking),
            "confirmed_date": confirmed,
            "realtor_count": realtor_count,
            "source": source,
        }

    # 전세(B1) / 월세(B2): deposit + monthly_rent 만 사용 (asking_price 금지)
    deposit_raw = (
        raw.get("deposit") if raw.get("deposit") is not None else (
            raw.get("dealOrWarrantPrc") if raw.get("dealOrWarrantPrc") is not None else (
                raw.get("warrantPrice") if raw.get("warrantPrice") is not None else raw.get("price")
            )
        )
    )
    deposit = parse_price_manwon(deposit_raw)
    if not deposit or deposit <= 0:
        return None

    if tt == "jeonse":
        monthly_rent = 0
    else:
        mr_raw = (
            raw.get("monthly_rent") if raw.get("monthly_rent") is not None else (
                raw.get("rentPrc") if raw.get("rentPrc") is not None else raw.get("monthlyRent")
            )
        )
        mr_val = parse_price_manwon(mr_raw)
        monthly_rent = int(mr_val) if (mr_val is not None and mr_val >= 0) else 0

    listing_id = str(raw.get("listing_id") or raw.get("articleNo") or raw.get("id") or "").strip()
    if not listing_id:
        listing_id = fallback_listing_id(
            complex_id, dong, floor, area, deposit, floor_label, trade_type=tt, monthly_rent=monthly_rent
        )

    return {
        "listing_id": listing_id,
        "complex_id": complex_id,
        "complex_name": complex_name,
        "trade_type": tt,
        "dong": str(dong).strip() if dong else None,
        "floor": floor,
        "floor_label": floor_label,
        "total_floor": total_floor,
        "area": round(float(area), 2),
        "area_label": str(raw.get("area_label") or area_label(area, lo, hi)),
        "deposit": int(deposit),
        "monthly_rent": int(monthly_rent),
        "confirmed_date": confirmed,
        "realtor_count": realtor_count,
        "source": source,
    }


def parse_naver_articles(
    payload: dict,
    *,
    complex_id: int,
    complex_name: str,
    lo,
    hi,
    trade_type: str = "sale",
) -> list[dict]:
    """네이버 부동산 ``articleList`` 응답 → 정규화 레코드. 알 수 없는 필드는 조용히 건너뛴다."""
    expected_code = (DEFAULT_TRADE_TYPES_CFG.get(trade_type) or {}).get("naver")
    out: list[dict] = []
    for art in (payload or {}).get("articleList") or []:
        if not isinstance(art, dict):
            continue
        api_tt = str(art.get("tradeTypeCode") or "").strip().upper()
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


def normalize_manual_file_by_type(data, config: dict) -> dict[str, dict[str, list[dict]]]:
    """``listings_manual.json`` → {cid_str: {'sale': [...], 'jeonse': [...], 'monthly': [...]}}.

    허용 형식
    A) {"source": "...", "collected_at": "...", "complexes": {"1040": [ {매물}, … ]}}
    B) {"complexes": {"1040": {"listings": [ … ]}}}
    C) {"complexes": {"1040": {"sale": [...], "jeonse": [...], "monthly": [...]}}}
    D) [ {"complex_id": 1040, "trade_type": "jeonse", "deposit": 70000, ...}, … ]
    """
    lo = float(config.get("area_min", AREA_MIN_DEFAULT))
    hi = float(config.get("area_max", AREA_MAX_DEFAULT))
    sources = config.get("sources") or {}
    grouped: dict[str, dict[str, list[dict]]] = {}

    def _infer_tt(raw: dict, explicit: str | None = None) -> str:
        if explicit in DEFAULT_TRADE_TYPES_CFG:
            return explicit
        val = str(raw.get("trade_type") or "").strip().lower()
        if val in DEFAULT_TRADE_TYPES_CFG:
            return val
        if raw.get("deposit") is not None and raw.get("asking_price") is None:
            return "monthly" if (raw.get("monthly_rent") or raw.get("rentPrc") or 0) else "jeonse"
        return "sale"

    def add(cid, raw, explicit_tt: str | None = None):
        try:
            cid_int = int(cid)
        except (TypeError, ValueError):
            return
        cid_str = str(cid_int)
        meta = sources.get(cid_str) or {}
        tt = _infer_tt(raw, explicit_tt)
        rec = normalize_record(
            raw,
            complex_id=cid_int,
            complex_name=meta.get("complex_name") or raw.get("complex_name") or "?",
            source="manual",
            lo=lo,
            hi=hi,
            default_area=meta.get("unit_area_hint"),
            trade_type=tt,
        )
        if rec:
            grouped.setdefault(cid_str, {}).setdefault(tt, []).append(rec)

    if isinstance(data, list):
        for raw in data:
            if isinstance(raw, dict):
                add(raw.get("complex_id") if raw.get("complex_id") is not None else raw.get("complexId"), raw)
        return grouped

    complexes = (data or {}).get("complexes") or {}
    if isinstance(complexes, dict):
        for cid, value in complexes.items():
            if isinstance(value, dict) and any(k in value for k in ALL_TRADE_TYPES):
                for tt in ALL_TRADE_TYPES:
                    sub = value.get(tt)
                    if sub is None:
                        continue
                    items = sub.get("listings") if isinstance(sub, dict) else sub
                    if isinstance(items, list):
                        # 명시된 빈 리스트([])도 수집됨으로 보존한다(전세 0건 구분).
                        try:
                            cid_str = str(int(cid))
                            grouped.setdefault(cid_str, {}).setdefault(tt, [])
                        except (TypeError, ValueError):
                            pass
                        for raw in items:
                            if isinstance(raw, dict):
                                add(cid, raw, explicit_tt=tt)
            else:
                items = value.get("listings") if isinstance(value, dict) else value
                for raw in items or []:
                    if isinstance(raw, dict):
                        add(cid, raw)
    return grouped


def normalize_manual_file(data, config: dict) -> dict[int, list[dict]]:
    """하위 호환 래퍼 — ``listings_manual.json`` 의 매매(sale) 레코드만 {complex_id: [레코드…]} 반환."""
    by_type = normalize_manual_file_by_type(data, config)
    return {int(cid): buckets["sale"] for cid, buckets in by_type.items() if buckets.get("sale")}


# ── 수집원 ──────────────────────────────────────────────────────────────────
def _http_get_json(url: str, headers: dict, timeout: float = 15.0) -> dict:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as res:  # noqa: S310 — 고정 https URL
        body = res.read().decode("utf-8", errors="replace")
    return json.loads(body)


def _name_matches(api_name: str, config_name: str) -> bool:
    """공백·괄호 제거 후 포함관계로만 느슨하게 비교 — 자동 매칭이 아니라 매핑 검증용."""
    def norm(s: str) -> str:
        return re.sub(r"[\s()（）]", "", str(s)).replace("주상복합", "")
    a, b = norm(api_name), norm(config_name)
    if not a or not b:
        return True
    return a in b or b in a


def fetch_naver_complex(
    complex_no: str | int,
    *,
    complex_id: int,
    complex_name: str,
    policy: dict,
    lo: float,
    hi: float,
    sleep=time.sleep,
    trade_type: str = "sale",
    max_pages: int | None = None,
) -> tuple[list[dict], str | None, int]:
    """네이버 부동산 매물 목록 수집. 실패는 (빈 목록, 사유, 사용한 요청 수)로 돌려주고 예외를 올리지 않는다."""
    headers = {
        "User-Agent": policy.get("user_agent") or "Mozilla/5.0",
        "Referer": policy.get("referer") or "https://new.land.naver.com/",
        "Accept": "application/json, text/plain, */*",
    }
    pages_limit = int(max_pages if max_pages is not None else (policy.get("max_pages_per_complex") or 3))
    delay = float(policy.get("delay_seconds") or 2.5)
    retries = int(policy.get("retries") or 3)
    backoffs = policy.get("retry_backoff_seconds") or [5, 15, 45]
    trade_code = (DEFAULT_TRADE_TYPES_CFG.get(trade_type) or {}).get("naver", "A1")
    records: list[dict] = []
    last_err: str | None = None
    requests_made = 0

    for page in range(1, pages_limit + 1):
        query = urllib.parse.urlencode({
            "realEstateType": "APT",
            "tradeType": trade_code,
            "areaMin": "0",
            "areaMax": "900000000",
            "page": page,
            "sameAddressGroup": "false",
            "order": "priceAsc",
        })
        url = f"{NAVER_ARTICLE_URL.format(no=urllib.parse.quote(str(complex_no)))}?{query}"
        payload = None
        for attempt in range(retries):
            requests_made += 1
            try:
                payload = _http_get_json(url, headers)
                last_err = None
                break
            except urllib.error.HTTPError as e:
                last_err = f"HTTP {e.code}"
                if e.code in (403, 429):
                    # 403/429 차단 시 우회·재시도 폭주 없이 즉시 중단
                    break
                if e.code in (500, 502, 503, 504) and attempt < retries - 1:
                    sleep(float(backoffs[min(attempt, len(backoffs) - 1)]))
                    continue
                break
            except Exception as e:  # URLError·타임아웃·JSON 파싱 실패
                last_err = f"{type(e).__name__}: {e}"[:160]
                if attempt < retries - 1:
                    sleep(float(backoffs[min(attempt, len(backoffs) - 1)]))
                    continue
                break
        if payload is None:
            return records, last_err or "unknown error", requests_made

        # 단지명이 다르면 매핑 오류 — 다른 단지의 호가를 섞지 않도록 그 단지는 건너뛴다.
        api_name = str(payload.get("complexName") or "").strip()
        if api_name and not _name_matches(api_name, complex_name):
            return [], f"단지명 불일치(응답 '{api_name}' ≠ 설정 '{complex_name}') — 매핑 확인 필요", requests_made

        page_records = parse_naver_articles(
            payload, complex_id=complex_id, complex_name=complex_name, lo=lo, hi=hi, trade_type=trade_type
        )
        records.extend(page_records)
        has_more = bool(payload.get("isMoreData")) or str(payload.get("moreDataYn") or "") == "Y"
        if not has_more or not page_records:
            break
        sleep(delay)

    return records, None, requests_made


# ── 병합(상태·이력) ──────────────────────────────────────────────────────────
def load_previous(out_dir: Path, lawd_codes: list[str]) -> tuple[dict[str, dict], dict[str, dict]]:
    """어제 매매 스냅샷(list_<lawd>.json + list_<lawd>_b.json) → (단지별 매물 맵, 단지별 인덱스)."""
    prev_listings: dict[str, dict] = {}
    for lawd in sorted(set(lawd_codes)):
        for fname in (f"list_{lawd}.json", f"list_{lawd}_b.json"):
            data = _load_json(Path(out_dir) / fname)
            if not isinstance(data, dict) or not data.get("available"):
                continue
            for _cid, block in (data.get("complexes") or {}).items():
                for item in block.get("listings") or []:
                    lid = item.get("listing_id")
                    if lid:
                        prev_listings[str(lid)] = item
    idx = _load_json(Path(out_dir) / "listings_index.json")
    prev_index = (idx.get("complexes") or {}) if isinstance(idx, dict) and idx.get("available") else {}
    return prev_listings, prev_index


def load_previous_rent(out_dir: Path, lawd_codes: list[str]) -> dict[str, dict]:
    """어제 전월세 스냅샷(list_<lawd>_rent.json) → {cid_str: complex_rent_block}."""
    prev_rent: dict[str, dict] = {}
    for lawd in sorted(set(lawd_codes)):
        data = _load_json(Path(out_dir) / f"list_{lawd}_rent.json")
        if not isinstance(data, dict) or not data.get("available"):
            continue
        for cid, block in (data.get("complexes") or {}).items():
            if isinstance(block, dict):
                prev_rent[str(cid)] = block
    return prev_rent


def is_relisting(
    prev_item: dict | None,
    today: str,
    window_days: int = RELISTING_WINDOW_DAYS,
) -> bool:
    """기존 필드(status, last_seen)만으로 14일 이내 소멸 후 재등장 여부를 판정한다."""
    if not isinstance(prev_item, dict):
        return False
    if prev_item.get("status") != STATUS_REMOVED:
        return False
    gap = _days_between(prev_item.get("last_seen"), today)
    if gap is None:
        return False
    return 0 <= gap <= window_days


def merge_complex(cid: str, records: list[dict], prev_listings: dict[str, dict], today: str) -> tuple[list[dict], int]:
    """오늘 수집분 + 어제 스냅샷 → 상태·이력이 붙은 배열과 '오늘 새로 사라진' 건수."""
    prev_for_complex = {
        lid: it for lid, it in prev_listings.items() if str(it.get("complex_id")) == str(cid)
    }
    prev_by_shape: dict[tuple, dict] = {}
    for it in prev_for_complex.values():
        if it.get("status") == STATUS_REMOVED:
            continue
        shape = (
            str(it.get("dong") or ""),
            it.get("floor"),
            it.get("floor_label") if it.get("floor") is None else "",
            round(float(it.get("area") or 0), 1),
        )
        prev_by_shape.setdefault(shape, it)

    merged: list[dict] = []
    matched_ids: set[str] = set()
    for rec in records:
        lid = str(rec["listing_id"])
        raw_prev = prev_for_complex.get(lid)
        relisted = is_relisting(raw_prev, today)
        prev = raw_prev
        if prev is not None and prev.get("status") == STATUS_REMOVED:
            prev = None  # 어제 삭제된 매물이 다시 보이면 새 매물로 본다.
        if prev is None:
            shape = (
                str(rec.get("dong") or ""),
                rec.get("floor"),
                rec.get("floor_label") if rec.get("floor") is None else "",
                round(float(rec.get("area") or 0), 1),
            )
            candidate = prev_by_shape.get(shape)
            if candidate is not None and str(candidate.get("listing_id")) not in matched_ids:
                prev = candidate
        prev_price = int(prev["asking_price"]) if prev and prev.get("asking_price") else None
        asking = int(rec["asking_price"])
        if prev is None:
            status = STATUS_NEW
        elif prev_price is not None and asking < prev_price:
            status = STATUS_DOWN
        elif prev_price is not None and asking > prev_price:
            status = STATUS_UP
        else:
            status = STATUS_FLAT
        if prev is not None:
            matched_ids.add(str(prev.get("listing_id")))
        matched_ids.add(lid)
        first_seen = (prev or {}).get("first_seen") or today
        merged.append({
            **rec,
            "prev_asking_price": prev_price,
            "change_amount": (asking - prev_price) if prev_price is not None else None,
            "change_pct": change_pct(prev_price, asking),
            "status": status,
            "relisting": relisted,
            "first_seen": first_seen,
            "last_seen": today,
            "days_on_market": _days_between(first_seen, today),
        })

    # 오늘 목록에서 사라진 매물 → status="삭제" 로 보관(7일 뒤 제거). '계약·판매됨'으로 단정하지 않는다.
    newly_removed = 0
    for lid, prev in prev_for_complex.items():
        if lid in matched_ids:
            continue
        last_seen = prev.get("last_seen") or today
        if prev.get("status") == STATUS_REMOVED:
            # 이미 삭제 표시된 매물은 보관 기간 동안만 유지
            if (_days_between(last_seen, today) or 0) > REMOVED_RETENTION_DAYS:
                continue
        else:
            newly_removed += 1
        merged.append({
            "listing_id": lid,
            "complex_id": prev.get("complex_id"),
            "complex_name": prev.get("complex_name"),
            "dong": prev.get("dong"),
            "floor": prev.get("floor"),
            "floor_label": prev.get("floor_label"),
            "total_floor": prev.get("total_floor"),
            "area": prev.get("area"),
            "area_label": prev.get("area_label"),
            "asking_price": prev.get("asking_price"),
            "prev_asking_price": prev.get("prev_asking_price"),
            "change_amount": prev.get("change_amount"),
            "change_pct": prev.get("change_pct"),
            "status": STATUS_REMOVED,
            "first_seen": prev.get("first_seen"),
            "last_seen": last_seen,
            "days_on_market": _days_between(prev.get("first_seen"), last_seen),
            "confirmed_date": prev.get("confirmed_date"),
            "realtor_count": prev.get("realtor_count"),
            "source": prev.get("source"),
        })

    merged.sort(key=lambda x: (x.get("asking_price") or 0, str(x.get("dong") or ""), x.get("floor") or 0))
    return merged, newly_removed


def merge_rent_complex(
    cid: str,
    trade_type: str,
    records: list[dict],
    prev_trade_block: dict | None,
    today: str,
) -> tuple[list[dict], int]:
    """오늘 전세/월세 수집분 + 어제 스냅샷 블록 → 상태·이력이 붙은 배열과 '오늘 새로 사라진' 건수.

    - change_pct는 보증금 기준.
    - 월세만 바뀐 경우 rent_change_amount·rent_change_pct를 추가로 넣고 status는 하락/상승으로만 표기.
    - status="삭제"는 7일 뒤 배열에서 제거('계약됨'으로 단정하지 않는다).
    """
    prev_items = (prev_trade_block or {}).get("listings") or []
    prev_for_type = {str(it["listing_id"]): it for it in prev_items if isinstance(it, dict) and it.get("listing_id")}
    prev_by_shape: dict[tuple, dict] = {}
    for it in prev_for_type.values():
        if it.get("status") == STATUS_REMOVED:
            continue
        shape = (
            str(it.get("dong") or ""),
            it.get("floor"),
            it.get("floor_label") if it.get("floor") is None else "",
            round(float(it.get("area") or 0), 1),
        )
        prev_by_shape.setdefault(shape, it)

    merged: list[dict] = []
    matched_ids: set[str] = set()
    for rec in records:
        lid = str(rec["listing_id"])
        raw_prev = prev_for_type.get(lid)
        relisted = is_relisting(raw_prev, today)
        prev = raw_prev
        if prev is not None and prev.get("status") == STATUS_REMOVED:
            prev = None
        if prev is None:
            shape = (
                str(rec.get("dong") or ""),
                rec.get("floor"),
                rec.get("floor_label") if rec.get("floor") is None else "",
                round(float(rec.get("area") or 0), 1),
            )
            candidate = prev_by_shape.get(shape)
            if candidate is not None and str(candidate.get("listing_id")) not in matched_ids:
                prev = candidate

        deposit = int(rec["deposit"])
        monthly_rent = int(rec.get("monthly_rent") or 0) if trade_type == "monthly" else 0
        prev_deposit = int(prev["deposit"]) if prev and prev.get("deposit") else None
        prev_monthly_rent = (
            int(prev["monthly_rent"])
            if (trade_type == "monthly" and prev is not None and prev.get("monthly_rent") is not None)
            else None
        )

        dep_diff = (deposit - prev_deposit) if prev_deposit is not None else None
        dep_pct = change_pct(prev_deposit, deposit)
        rent_diff = (
            (monthly_rent - prev_monthly_rent)
            if (trade_type == "monthly" and prev_monthly_rent is not None)
            else None
        )
        rent_pct = change_pct(prev_monthly_rent, monthly_rent) if (trade_type == "monthly" and prev_monthly_rent) else None

        if prev is None:
            status = STATUS_NEW
        elif dep_diff is not None and dep_diff < 0:
            status = STATUS_DOWN
        elif dep_diff is not None and dep_diff > 0:
            status = STATUS_UP
        elif trade_type == "monthly" and rent_diff is not None and rent_diff < 0:
            status = STATUS_DOWN
        elif trade_type == "monthly" and rent_diff is not None and rent_diff > 0:
            status = STATUS_UP
        else:
            status = STATUS_FLAT

        if prev is not None:
            matched_ids.add(str(prev.get("listing_id")))
        matched_ids.add(lid)
        first_seen = (prev or {}).get("first_seen") or today
        entry = {
            "listing_id": lid,
            "trade_type": trade_type,
            "dong": rec.get("dong"),
            "floor": rec.get("floor"),
            "floor_label": rec.get("floor_label"),
            "total_floor": rec.get("total_floor"),
            "area": rec.get("area"),
            "area_label": rec.get("area_label"),
            "deposit": deposit,
            "monthly_rent": monthly_rent,
            "prev_deposit": prev_deposit,
            "change_amount": dep_diff,
            "change_pct": dep_pct,
            "status": status,
            "relisting": relisted,
            "first_seen": first_seen,
            "last_seen": today,
            "days_on_market": _days_between(first_seen, today),
            "confirmed_date": rec.get("confirmed_date"),
            "realtor_count": rec.get("realtor_count"),
        }
        if trade_type == "monthly" and rent_diff is not None and rent_diff != 0:
            entry["prev_monthly_rent"] = prev_monthly_rent
            entry["rent_change_amount"] = rent_diff
            entry["rent_change_pct"] = rent_pct
        merged.append(entry)

    newly_removed = 0
    for lid, prev in prev_for_type.items():
        if lid in matched_ids:
            continue
        last_seen = prev.get("last_seen") or today
        if prev.get("status") == STATUS_REMOVED:
            if (_days_between(last_seen, today) or 0) > REMOVED_RETENTION_DAYS:
                continue
        else:
            newly_removed += 1
        rem_entry = {
            "listing_id": lid,
            "trade_type": trade_type,
            "dong": prev.get("dong"),
            "floor": prev.get("floor"),
            "floor_label": prev.get("floor_label"),
            "total_floor": prev.get("total_floor"),
            "area": prev.get("area"),
            "area_label": prev.get("area_label"),
            "deposit": prev.get("deposit"),
            "monthly_rent": int(prev.get("monthly_rent") or 0) if trade_type == "monthly" else 0,
            "prev_deposit": prev.get("prev_deposit"),
            "change_amount": prev.get("change_amount"),
            "change_pct": prev.get("change_pct"),
            "status": STATUS_REMOVED,
            "first_seen": prev.get("first_seen"),
            "last_seen": last_seen,
            "days_on_market": _days_between(prev.get("first_seen"), last_seen),
            "confirmed_date": prev.get("confirmed_date"),
            "realtor_count": prev.get("realtor_count"),
        }
        if trade_type == "monthly" and prev.get("rent_change_amount") is not None:
            rem_entry["prev_monthly_rent"] = prev.get("prev_monthly_rent")
            rem_entry["rent_change_amount"] = prev.get("rent_change_amount")
            rem_entry["rent_change_pct"] = prev.get("rent_change_pct")
        merged.append(rem_entry)

    merged.sort(
        key=lambda x: (
            x.get("deposit") or 0,
            x.get("monthly_rent") or 0,
            str(x.get("dong") or ""),
            x.get("floor") or 0,
        )
    )
    return merged, newly_removed


def build_rent_trade_block(
    trade_type: str,
    listings: list[dict],
    newly_removed: int,
    prev_rent_index_sub: dict | None,
    *,
    today: str,
    stale: bool,
    stale_reason: str | None = None,
) -> tuple[dict, dict]:
    """단일 전세/월세 거래 유형 → (list_<lawd>_rent.json 서브 블록, listings_index.rent 서브 블록)."""
    active = [x for x in listings if x.get("status") != STATUS_REMOVED]
    deposits = [int(x["deposit"]) for x in active if x.get("deposit")]
    min_dep = min(deposits) if deposits else None
    med_dep = median_int(deposits) if deposits else None
    prev_min_dep = (prev_rent_index_sub or {}).get("min_deposit")
    prev_count = (prev_rent_index_sub or {}).get("count")
    new_count = sum(1 for x in active if x.get("status") == STATUS_NEW)
    cut_count = sum(1 for x in active if (x.get("change_amount") or 0) < 0)

    file_block: dict = {
        "count": len(active),
        "min_deposit": min_dep,
        "median_deposit": med_dep,
    }
    idx_block: dict = {
        "count": len(active),
        "min_deposit": min_dep,
        "median_deposit": med_dep,
        "prev_min_deposit": prev_min_dep,
        "prev_count": prev_count,
        "new_count": new_count,
        "cut_count": cut_count,
        "removed_count": newly_removed,
    }
    if trade_type == "monthly":
        rents = [int(x["monthly_rent"]) for x in active if x.get("monthly_rent") is not None and x.get("monthly_rent") > 0]
        min_mr = min(rents) if rents else None
        med_mr = median_int(rents) if rents else None
        prev_min_mr = (prev_rent_index_sub or {}).get("min_monthly_rent")
        rent_cut_count = sum(1 for x in active if (x.get("rent_change_amount") or 0) < 0)
        file_block["min_monthly_rent"] = min_mr
        file_block["median_monthly_rent"] = med_mr
        idx_block["min_monthly_rent"] = min_mr
        idx_block["median_monthly_rent"] = med_mr
        idx_block["prev_min_monthly_rent"] = prev_min_mr
        idx_block["rent_cut_count"] = rent_cut_count

    file_block["stale"] = bool(stale)
    if stale and stale_reason:
        file_block["stale_reason"] = stale_reason
    file_block["as_of"] = today
    file_block["listings"] = listings

    idx_block["stale"] = bool(stale)
    if stale and stale_reason:
        idx_block["stale_reason"] = stale_reason
    idx_block["as_of"] = today
    return file_block, idx_block


def compute_asking_jeonse_metrics(
    sale_count: int | None,
    sale_median: int | None,
    jeonse_count: int | None,
    jeonse_median: int | None,
    *,
    as_of: str | None = None,
    source: str | None = None,
) -> tuple[float | None, int | None, dict]:
    """호가 기준 전세가율·갭 계산 — 매매·전세 모두 표본 3건 미만이면 None(추정 금지).

    실거래 전세가율(jeonse_ratio)·갭(gap)과 절대 섞지 않는다.
    """
    sc = int(sale_count or 0)
    jc = int(jeonse_count or 0)
    if sc >= RENT_MIN_SAMPLES and jc >= RENT_MIN_SAMPLES and sale_median and sale_median > 0 and jeonse_median and jeonse_median > 0:
        ratio = round(jeonse_median / sale_median * 100, 1)
        gap = int(sale_median - jeonse_median)
    else:
        ratio = None
        gap = None
    basis = {
        "sale_median_asking": sale_median,
        "jeonse_median_deposit": jeonse_median,
        "as_of": as_of,
        "source": source,
    }
    return ratio, gap, basis


def _serialized_bytes(data) -> int:
    return len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _enforce_rent_file_cap(payload: dict, max_bytes: int = LIST_FILE_MAX_BYTES) -> dict:
    """list_<lawd>_rent.json 파일 크기 250KB 상한 보장 — 초과 시 삭제 이력부터 축약."""
    if _serialized_bytes(payload) <= max_bytes:
        return payload
    complexes = payload.get("complexes") or {}
    # 1단계: STATUS_REMOVED 항목 제거
    for cblock in complexes.values():
        if not isinstance(cblock, dict):
            continue
        for tt in RENT_TRADE_TYPES:
            sub = cblock.get(tt)
            if isinstance(sub, dict) and isinstance(sub.get("listings"), list):
                sub["listings"] = [x for x in sub["listings"] if x.get("status") != STATUS_REMOVED]
    if _serialized_bytes(payload) <= max_bytes:
        return payload
    # 2단계: 단지×유형당 매물 배열 상한 단계적 축소 (집계 count/min/median 유지)
    for cap in (30, 20, 15, 10):
        for cblock in complexes.values():
            if not isinstance(cblock, dict):
                continue
            for tt in RENT_TRADE_TYPES:
                sub = cblock.get(tt)
                if isinstance(sub, dict) and isinstance(sub.get("listings"), list) and len(sub["listings"]) > cap:
                    sub["listings"] = sub["listings"][:cap]
        if _serialized_bytes(payload) <= max_bytes:
            return payload
    return payload


def _enforce_index_file_cap(payload: dict, max_bytes: int = INDEX_FILE_MAX_BYTES) -> dict:
    """listings_index.json 60KB 상한 보장 — 초과 시 rent 블록을 rent_summary로 축약."""
    if _serialized_bytes(payload) <= max_bytes:
        return payload
    for cblock in (payload.get("complexes") or {}).values():
        if not isinstance(cblock, dict) or "rent" not in cblock:
            continue
        r = cblock.pop("rent") or {}
        j = r.get("jeonse") or {}
        m = r.get("monthly") or {}
        cblock["rent_summary"] = {
            "jeonse_count": j.get("count"),
            "jeonse_min": j.get("min_deposit"),
            "jeonse_median": j.get("median_deposit"),
            "monthly_count": m.get("count"),
            "monthly_min_rent": m.get("min_monthly_rent"),
        }
    return payload


# ── 실거래 중위가 로딩 ───────────────────────────────────────────────────────
def load_tx_rows(complex_id: int, *, db_path: Path | None, out_dir: Path) -> list:
    """SQLite(있으면) → complex_tx/<id>.json 순으로 compact 거래 행을 읽는다."""
    if db_path and Path(db_path).exists():
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            try:
                cur = con.execute(
                    "SELECT id, unit_type_id, deal_date, price, floor, area, deal_type, is_canceled "
                    "FROM transactions WHERE complex_id = ?",
                    (int(complex_id),),
                )
                rows = []
                for tid, utid, ddate, price, floor, area, dtype, cancel in cur.fetchall():
                    dt_code = 1 if dtype == "직거래" else (2 if dtype == "중개거래" else 0)
                    rows.append([tid, utid, ddate, price, floor, area, dt_code, 1 if cancel else 0])
                if rows:
                    return rows
            finally:
                con.close()
        except sqlite3.Error:
            pass
    data = _load_json(Path(out_dir) / "complex_tx" / f"{int(complex_id)}.json")
    return data if isinstance(data, list) else []


def resolve_ref_date(out_dir: Path, now: datetime | None = None) -> str:
    """'최근 3개월' 기준일 = 스냅샷 최신 실거래일(없으면 오늘) — UI 기간 필터와 같은 기준."""
    meta = _load_json(Path(out_dir) / "meta.json") or {}
    latest = meta.get("data_latest_deal_date")
    if latest and re.match(r"^\d{4}-\d{2}-\d{2}", str(latest)):
        return str(latest)[:10]
    return _today(now)


# ── 출력 조립 ────────────────────────────────────────────────────────────────
def build_complex_block(
    cid: str,
    meta: dict,
    listings: list[dict],
    newly_removed: int,
    prev_index_block: dict | None,
    tx_rows: list,
    ref_date: str,
    *,
    target_price: int | None,
    lo: float,
    hi: float,
    unit_area: int,
    today: str,
    stale: bool,
    generated_at: str,
    source_label: str,
    collected_at: str | None,
) -> tuple[dict, dict]:
    """단지 1개 → (list_<lawd> 블록, listings_index 블록)."""
    active = [x for x in listings if x.get("status") != STATUS_REMOVED]
    prices = [int(x["asking_price"]) for x in active if x.get("asking_price")]
    ask_min = min(prices) if prices else None
    ask_median = median_int(prices) if prices else None
    prev_min = (prev_index_block or {}).get("min_asking")
    prev_count = (prev_index_block or {}).get("count")

    tx = compute_tx_metrics(tx_rows, ref_date, lo, hi)
    tx_median = tx["tx_median_3m"]
    tx_count = tx["tx_median_3m_count"]

    for item in listings:
        item["gap_pct"] = gap_pct(item.get("asking_price"), tx_median)
        item["is_bargain"] = is_bargain(item["gap_pct"], item.get("change_pct"))
        if item.get("status") == STATUS_REMOVED:
            item["summary_opinion"] = None
            continue
        if item["is_bargain"] or item.get("status") in (STATUS_NEW, STATUS_DOWN):
            item["summary_opinion"] = build_summary_opinion(
                dong=item.get("dong"),
                floor=item.get("floor"),
                floor_label=item.get("floor_label"),
                asking_price=int(item["asking_price"]),
                prev_asking_price=item.get("prev_asking_price"),
                status=item.get("status") or STATUS_FLAT,
                last_seen=item.get("last_seen"),
                tx_median=tx_median,
                next_floor_tx=nearest_floor_tx(tx_rows, item.get("floor"), ref_date, lo, hi),
            )
        else:
            item["summary_opinion"] = None

    new_count = sum(1 for x in active if x.get("status") == STATUS_NEW)
    cut_count = sum(1 for x in active if (x.get("change_amount") or 0) < 0)
    relisting_count = sum(1 for x in active if x.get("relisting"))
    bargain_count = sum(1 for x in active if x.get("is_bargain"))
    lowest = min(active, key=lambda x: x.get("asking_price") or 10**12) if active else None
    opinion = build_complex_opinion(
        count=len(active),
        prev_count=prev_count,
        ask_min=ask_min,
        prev_min=prev_min,
        ask_median=ask_median,
        tx_median=tx_median,
        tx_median_count=tx_count,
        bargain_count=bargain_count,
        new_count=new_count,
        cut_count=cut_count,
        removed_count=newly_removed,
        target_price=target_price,
        lowest=lowest,
    )

    list_block = {
        "complex_name": meta.get("complex_name"),
        "naver_complex_no": meta.get("naver_complex_no"),
        "unit_area": unit_area,
        "as_of": today,
        "tx_median_3m": tx_median,
        "tx_median_3m_count": tx_count,
        "tx_window_start": tx["tx_window_start"],
        "next_floor_tx": tx["tx_latest"],
        "complex_opinion": opinion,
        "source": source_label,
        "collected_at": collected_at,
        "listings": listings,
    }
    index_block = {
        "complex_name": meta.get("complex_name"),
        "unit_area": unit_area,
        "count": len(active),
        "min_asking": ask_min,
        "median_asking": ask_median,
        "prev_min_asking": prev_min,
        "prev_count": prev_count,
        "new_count": new_count,
        "cut_count": cut_count,
        "removed_count": newly_removed,
        "relisting_count": relisting_count,
        "bargain_count": bargain_count,
        "tx_median_3m": tx_median,
        "tx_median_3m_count": tx_count,
        "ask_gap_pct": gap_pct(ask_min, tx_median) if ask_min is not None else None,
        "stale": bool(stale),
        "as_of": today,
        "source": source_label,
        "collected_at": collected_at,
        "generated_at": generated_at,
    }
    return list_block, index_block


def run_collect(
    *,
    out_dir: Path = DEFAULT_OUT,
    config_path: Path = DEFAULT_CONFIG,
    source: str = "auto",
    manual_path: Path | None = None,
    only_complex: str | None = None,
    db_path: Path | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
    sleep=time.sleep,
    playwright_headless: bool = True,
    trade_types: str | list[str] | tuple[str, ...] = ALL_TRADE_TYPES,
) -> dict:
    """매물 수집 파이프라인 본체(매매·전세·월세). 어떤 경우에도 예외를 밖으로 던지지 않고 결과 dict를 돌려준다."""
    now = now or datetime.now(KST)
    today = _today(now)
    generated_at = now.strftime("%Y-%m-%d %H:%M")
    active_trade_types = parse_trade_types(trade_types)
    want_sale = "sale" in active_trade_types
    want_rent_types = [t for t in RENT_TRADE_TYPES if t in active_trade_types]

    config = _load_json(config_path) or {}
    lo = float(config.get("area_min", AREA_MIN_DEFAULT))
    hi = float(config.get("area_max", AREA_MAX_DEFAULT))
    unit_area = int(_num(config.get("unit_area_label")) or 84)
    policy = config.get("request_policy") or {}
    trade_types_cfg = {**DEFAULT_TRADE_TYPES_CFG, **(config.get("trade_types") or {})}
    consecutive_block_abort = int(policy.get("consecutive_block_abort") or 3)
    all_sources = config.get("sources") or {}
    sources = {str(k): v for k, v in all_sources.items() if not only_complex or str(k) == str(only_complex)}
    lawd_codes = sorted({str(v.get("lawd_cd") or "41463") for v in all_sources.values()}) or ["41463"]

    prev_listings, prev_index = load_previous(out_dir, lawd_codes)
    prev_rent_by_complex = load_previous_rent(out_dir, lawd_codes)
    watch_targets = {
        int(t.get("complex_id", 0)): t
        for t in (_load_json(REPO_ROOT / "watch_targets.json") or [])
        if str(t.get("unit_type_label") or "84").startswith("84")
    }
    ref_date = resolve_ref_date(out_dir, now)

    collected_at = None
    source_label = SOURCE_LABEL.get(source)
    records_by_complex: dict[str, list[dict]] = {}
    rent_records_by_complex: dict[str, dict[str, list[dict]]] = {}
    failures: dict[str, str] = {}
    skipped: dict[str, str] = {}
    rent_failures: dict[str, dict[str, str]] = {}
    rent_skipped: dict[str, dict[str, str]] = {}
    requests_made = 0
    partial = False
    blocked_at: str | None = None

    if source == "none":
        for cid in sources:
            failures[str(cid)] = "source=none (수집 실패 경로 검증)"
            for rt in want_rent_types:
                rent_failures.setdefault(str(cid), {})[rt] = "source=none (수집 실패 경로 검증)"
        source_label = None

    elif source in ("manual", "auto"):
        path = manual_path
        if path is None:
            path = next((p for p in MANUAL_FILE_CANDIDATES if Path(p).exists()), None)
        data = _load_json(path) if path else None
        if isinstance(data, (dict, list)):
            by_type = normalize_manual_file_by_type(data, config)
            collected_at = str((data.get("collected_at") if isinstance(data, dict) else None) or generated_at)
            any_found = False
            for cid in sources:
                buckets = by_type.get(str(cid)) or {}
                if want_sale:
                    if buckets.get("sale"):
                        records_by_complex[str(cid)] = buckets["sale"]
                        any_found = True
                    else:
                        skipped[str(cid)] = f"수동 파일에 매물 없음({Path(path).name})"
                for rt in want_rent_types:
                    if rt in buckets:
                        rent_records_by_complex.setdefault(str(cid), {})[rt] = buckets[rt]
                        any_found = True
            if any_found:
                source_label = SOURCE_LABEL["manual"]
        elif source == "manual":
            for cid in sources:
                failures[str(cid)] = f"listings_manual.json 없음/형식 오류({path})"
                for rt in want_rent_types:
                    rent_failures.setdefault(str(cid), {})[rt] = f"listings_manual.json 없음/형식 오류({path})"

    if source == "playwright" and not records_by_complex and not rent_records_by_complex:
        from scripts.collect_listings_playwright import fetch_naver_complexes_playwright

        pw_res = fetch_naver_complexes_playwright(
            sources,
            policy=policy,
            lo=lo,
            hi=hi,
            headless=playwright_headless,
            sleep=sleep,
            trade_types=active_trade_types,
            trade_types_cfg=trade_types_cfg,
        )
        # 하위 호환: 4-튜플(구버전 모킹) 또는 dict(작업 9) 모두 수용
        if isinstance(pw_res, dict):
            requests_made += int(pw_res.get("requests") or 0)
            partial = bool(pw_res.get("partial"))
            blocked_at = pw_res.get("blocked_at")
            for cid, tmap in (pw_res.get("records") or {}).items():
                if not isinstance(tmap, dict):
                    continue
                if "sale" in tmap:
                    records_by_complex[str(cid)] = tmap["sale"]
                for rt in want_rent_types:
                    if rt in tmap:
                        rent_records_by_complex.setdefault(str(cid), {})[rt] = tmap[rt]
            for cid, tmap in (pw_res.get("failures") or {}).items():
                if isinstance(tmap, dict):
                    if "sale" in tmap:
                        failures[str(cid)] = tmap["sale"]
                    for rt in want_rent_types:
                        if rt in tmap:
                            rent_failures.setdefault(str(cid), {})[rt] = tmap[rt]
                elif tmap:
                    failures[str(cid)] = str(tmap)
            for cid, tmap in (pw_res.get("skipped") or {}).items():
                if isinstance(tmap, dict):
                    if "sale" in tmap:
                        skipped[str(cid)] = tmap["sale"]
                    for rt in want_rent_types:
                        if rt in tmap:
                            rent_skipped.setdefault(str(cid), {})[rt] = tmap[rt]
                elif tmap:
                    skipped[str(cid)] = str(tmap)
        else:
            pw_recs, pw_fail, pw_skip, pw_used = pw_res
            requests_made += pw_used
            failures.update(pw_fail)
            skipped.update(pw_skip)
            if pw_recs:
                records_by_complex.update(pw_recs)

        if records_by_complex or rent_records_by_complex:
            collected_at = generated_at
            source_label = SOURCE_LABEL["playwright"]

    if source in ("naver", "hogangnono", "auto") and not records_by_complex and not rent_records_by_complex:
        deadline = time.monotonic() + float(policy.get("max_seconds_total") or 900)
        max_requests = int(policy.get("max_requests_total") or 160)
        if source == "hogangnono":
            for cid in sources:
                failures[str(cid)] = "hogangnono 수집은 A단계 미구현(1순위 3일 연속 실패 단지에만 도입)"
        else:
            consecutive_blocks = 0
            aborted = False
            for cid, meta in sources.items():
                cid_str = str(cid)
                if aborted:
                    msg = f"연속 차단 중단({consecutive_block_abort}회, blocked_at={blocked_at}) — 요청 생략"
                    if want_sale:
                        skipped[cid_str] = msg
                    for rt in want_rent_types:
                        rent_skipped.setdefault(cid_str, {})[rt] = msg
                    continue
                if not meta.get("enabled", True):
                    if want_sale:
                        skipped[cid_str] = "config에서 enabled=false"
                    for rt in want_rent_types:
                        rent_skipped.setdefault(cid_str, {})[rt] = "config에서 enabled=false"
                    continue
                complex_no = meta.get("naver_complex_no")
                if not complex_no:
                    if want_sale:
                        skipped[cid_str] = "네이버 단지번호 미입력(config 큐레이션 전)"
                    for rt in want_rent_types:
                        rent_skipped.setdefault(cid_str, {})[rt] = "네이버 단지번호 미입력(config 큐레이션 전)"
                    continue
                if requests_made >= max_requests:
                    msg = f"요청 상한({max_requests}회) 도달 — 다음 실행으로 미룸"
                    if want_sale:
                        skipped[cid_str] = msg
                    for rt in want_rent_types:
                        rent_skipped.setdefault(cid_str, {})[rt] = msg
                    continue
                if time.monotonic() > deadline:
                    msg = "수집 시간 상한 도달 — 다음 실행으로 미룸"
                    if want_sale:
                        skipped[cid_str] = msg
                    for rt in want_rent_types:
                        rent_skipped.setdefault(cid_str, {})[rt] = msg
                    continue

                complex_blocked = False
                complex_ok = False
                for tt in active_trade_types:
                    if requests_made >= max_requests:
                        msg = f"요청 상한({max_requests}회) 도달 — 다음 실행으로 미룸"
                        if tt == "sale":
                            skipped[cid_str] = msg
                        else:
                            rent_skipped.setdefault(cid_str, {})[tt] = msg
                        continue
                    tt_pages = _resolve_complex_pages(meta, tt, trade_types_cfg, policy)
                    recs, err, used = fetch_naver_complex(
                        complex_no,
                        complex_id=int(cid),
                        complex_name=meta.get("complex_name") or "?",
                        policy=policy,
                        lo=lo,
                        hi=hi,
                        sleep=sleep,
                        trade_type=tt,
                        max_pages=tt_pages,
                    )
                    requests_made += used
                    if err:
                        if tt == "sale":
                            failures[cid_str] = err
                        else:
                            rent_failures.setdefault(cid_str, {})[tt] = err
                        if _is_block_error(err):
                            complex_blocked = True
                            break  # 차단된 단지의 나머지 유형 요청 중단
                    elif tt == "sale" and not recs:
                        skipped[cid_str] = "매물 0건(응답 스키마/면적 필터 확인 필요) — 이전 데이터 유지"
                    else:
                        complex_ok = True
                        collected_at = generated_at
                        if tt == "sale":
                            records_by_complex[cid_str] = recs
                        else:
                            rent_records_by_complex.setdefault(cid_str, {})[tt] = recs

                if complex_blocked and not complex_ok:
                    consecutive_blocks += 1
                    if consecutive_blocks >= consecutive_block_abort:
                        partial = True
                        blocked_at = cid_str
                        aborted = True
                elif complex_ok:
                    consecutive_blocks = 0

            if records_by_complex or rent_records_by_complex:
                source_label = SOURCE_LABEL["naver"]

    # ── 파일 조립 (매매: watch=true → list_<lawd>.json / watch=false → list_<lawd>_b.json) ──
    list_files_a: dict[str, dict] = {}
    list_files_b: dict[str, dict] = {}
    rent_files: dict[str, dict] = {}
    index_complexes: dict[str, dict] = {}

    has_expansion_by_lawd: dict[str, bool] = {lawd: False for lawd in lawd_codes}
    for _cid, _meta in all_sources.items():
        if _meta.get("watch", True) is False:
            has_expansion_by_lawd[str(_meta.get("lawd_cd") or "41463")] = True

    # 수집 대상이 아닌 단지(단일 단지 실행 등)는 어제 파일 블록을 그대로 이어받는다.
    prev_sale_payloads_a: dict[str, dict] = {}
    prev_sale_payloads_b: dict[str, dict] = {}
    prev_rent_payloads: dict[str, dict] = {}
    for lawd in lawd_codes:
        prev_a = _load_json(Path(out_dir) / f"list_{lawd}.json")
        if isinstance(prev_a, dict) and prev_a.get("available"):
            prev_sale_payloads_a[lawd] = prev_a
            keep = {cid: b for cid, b in (prev_a.get("complexes") or {}).items() if cid not in sources}
            if keep:
                list_files_a[lawd] = {
                    "available": True,
                    "generated_at": generated_at,
                    "source": prev_a.get("source"),
                    "collected_at": prev_a.get("collected_at"),
                    "complexes": dict(keep),
                }
                for cid in keep:
                    if cid in prev_index:
                        index_complexes[cid] = dict(prev_index[cid])

        prev_b = _load_json(Path(out_dir) / f"list_{lawd}_b.json")
        if isinstance(prev_b, dict) and prev_b.get("available"):
            prev_sale_payloads_b[lawd] = prev_b
            keep_b = {cid: b for cid, b in (prev_b.get("complexes") or {}).items() if cid not in sources}
            if keep_b:
                list_files_b[lawd] = {
                    "available": True,
                    "generated_at": generated_at,
                    "source": prev_b.get("source"),
                    "collected_at": prev_b.get("collected_at"),
                    "complexes": dict(keep_b),
                }
                for cid in keep_b:
                    if cid in prev_index:
                        index_complexes[cid] = dict(prev_index[cid])

        prev_r = _load_json(Path(out_dir) / f"list_{lawd}_rent.json")
        if isinstance(prev_r, dict) and prev_r.get("available"):
            prev_rent_payloads[lawd] = prev_r
            keep_r = {cid: b for cid, b in (prev_r.get("complexes") or {}).items() if cid not in sources}
            if keep_r:
                rent_files[lawd] = {
                    "available": True,
                    "generated_at": generated_at,
                    "source": prev_r.get("source"),
                    "collected_at": prev_r.get("collected_at"),
                    "as_of": prev_r.get("as_of") or today,
                    "unit_area": unit_area,
                    "complexes": dict(keep_r),
                }

    # 유형별 성공/실패 집계 (9-6 로그 1줄 요약용)
    type_summary = {tt: {"ok": 0, "fail": 0} for tt in active_trade_types}

    for cid, meta in sources.items():
        cid = str(cid)
        if not meta.get("enabled", True) and cid not in records_by_complex and cid not in rent_records_by_complex:
            continue
        lawd = str(meta.get("lawd_cd") or "41463")
        is_watch = bool(meta.get("watch", True))
        sale_file_name = f"list_{lawd}.json" if is_watch else f"list_{lawd}_b.json"
        rent_file_name = f"list_{lawd}_rent.json"
        sale_target_map = list_files_a if is_watch else list_files_b

        prev_list_block = None
        for src_p in (prev_sale_payloads_a.get(lawd), prev_sale_payloads_b.get(lawd)):
            if src_p and cid in (src_p.get("complexes") or {}):
                prev_list_block = src_p["complexes"][cid]
                break

        if source == "none":
            if want_sale:
                type_summary["sale"]["fail"] += 1
            for rt in want_rent_types:
                type_summary[rt]["fail"] += 1
            continue

        # 1) 매매(sale) 조립
        sale_idx_block: dict | None = None
        if want_sale:
            records = records_by_complex.get(cid)
            if records is None:
                type_summary["sale"]["fail"] += 1
                if prev_list_block:
                    reason = failures.get(cid) or skipped.get(cid) or "수집 실패"
                    already_today = str(prev_list_block.get("as_of") or "")[:10] == today
                    keep_stale = False if already_today else True
                    bucket = sale_target_map.setdefault(lawd, {
                        "available": True, "generated_at": generated_at,
                        "source": prev_list_block.get("source") or "previous",
                        "collected_at": prev_list_block.get("collected_at"),
                        "complexes": {},
                    })
                    bucket["complexes"][cid] = (
                        {**prev_list_block, "stale": False}
                        if already_today
                        else {**prev_list_block, "stale": True, "stale_reason": reason}
                    )
                    sale_idx_block = {
                        **(prev_index.get(cid) or {}),
                        "watch": is_watch,
                        "listings_file": sale_file_name,
                        "rent_listings_file": rent_file_name,
                        "stale": keep_stale,
                        **({} if already_today else {"stale_reason": reason}),
                        "as_of": prev_list_block.get("as_of"),
                        "generated_at": generated_at,
                    }
            else:
                type_summary["sale"]["ok"] += 1
                tx_rows = load_tx_rows(int(cid), db_path=db_path, out_dir=out_dir)
                target = watch_targets.get(int(cid), {}).get("target_price")
                merged, newly_removed = merge_complex(cid, records, prev_listings, today)
                listed, indexed = build_complex_block(
                    cid, meta, merged, newly_removed, prev_index.get(cid), tx_rows, ref_date,
                    target_price=int(target) if target else None,
                    lo=lo, hi=hi, unit_area=unit_area, today=today, stale=False,
                    generated_at=generated_at, source_label=source_label or "manual_file",
                    collected_at=collected_at,
                )
                indexed["watch"] = is_watch
                indexed["listings_file"] = sale_file_name
                indexed["rent_listings_file"] = rent_file_name
                bucket = sale_target_map.setdefault(lawd, {
                    "available": True, "generated_at": generated_at,
                    "source": source_label or "manual_file", "collected_at": collected_at,
                    "complexes": {},
                })
                bucket["complexes"][cid] = listed
                sale_idx_block = indexed
        elif prev_list_block or cid in prev_index:
            # sale을 요청하지 않고 전월세만 수집한 경우 기존 매매 블록 유지
            if prev_list_block:
                bucket = sale_target_map.setdefault(lawd, {
                    "available": True, "generated_at": generated_at,
                    "source": prev_list_block.get("source") or "previous",
                    "collected_at": prev_list_block.get("collected_at"),
                    "complexes": {},
                })
                bucket["complexes"][cid] = prev_list_block
            if cid in prev_index:
                sale_idx_block = {
                    **prev_index[cid],
                    "watch": is_watch,
                    "listings_file": sale_file_name,
                    "rent_listings_file": rent_file_name,
                }

        # 2) 전월세(jeonse / monthly) 조립 — 유형별 부분 실패 격리
        prev_c_rent = prev_rent_by_complex.get(cid) or {}
        prev_idx_rent = (prev_index.get(cid) or {}).get("rent") or {}
        fresh_rent_map = rent_records_by_complex.get(cid) or {}
        rent_file_complex: dict = {}
        rent_idx_complex: dict = {}

        for rt in RENT_TRADE_TYPES:
            if rt in want_rent_types:
                if rt in fresh_rent_map:
                    type_summary[rt]["ok"] += 1
                    r_merged, r_removed = merge_rent_complex(
                        cid, rt, fresh_rent_map[rt], prev_c_rent.get(rt), today
                    )
                    f_sub, i_sub = build_rent_trade_block(
                        rt, r_merged, r_removed, prev_idx_rent.get(rt), today=today, stale=False
                    )
                    rent_file_complex[rt] = f_sub
                    rent_idx_complex[rt] = i_sub
                else:
                    type_summary[rt]["fail"] += 1
                    prev_sub = prev_c_rent.get(rt)
                    if isinstance(prev_sub, dict):
                        r_reason = (
                            (rent_failures.get(cid) or {}).get(rt)
                            or (rent_skipped.get(cid) or {}).get(rt)
                            or "수집 실패"
                        )
                        prev_as_of = str(prev_sub.get("as_of") or prev_c_rent.get("as_of") or "")[:10]
                        already_today = prev_as_of == today
                        keep_stale = False if already_today else True
                        rent_file_complex[rt] = (
                            {**prev_sub, "stale": False}
                            if already_today
                            else {**prev_sub, "stale": True, "stale_reason": r_reason}
                        )
                        prev_i_sub = prev_idx_rent.get(rt) if isinstance(prev_idx_rent.get(rt), dict) else None
                        if prev_i_sub:
                            rent_idx_complex[rt] = {
                                **prev_i_sub,
                                "stale": keep_stale,
                                **({} if already_today else {"stale_reason": r_reason}),
                                "as_of": prev_as_of or prev_i_sub.get("as_of"),
                            }
                        else:
                            _, i_sub = build_rent_trade_block(
                                rt,
                                prev_sub.get("listings") or [],
                                0,
                                None,
                                today=prev_as_of or today,
                                stale=keep_stale,
                                stale_reason=None if already_today else r_reason,
                            )
                            rent_idx_complex[rt] = i_sub
            elif isinstance(prev_c_rent.get(rt), dict):
                # 이 실행에서 요청하지 않은 전월세 유형은 기존 값 유지
                rent_file_complex[rt] = prev_c_rent[rt]
                if isinstance(prev_idx_rent.get(rt), dict):
                    rent_idx_complex[rt] = prev_idx_rent[rt]

        if rent_file_complex:
            rbucket = rent_files.setdefault(lawd, {
                "available": True,
                "generated_at": generated_at,
                "source": source_label or prev_c_rent.get("source") or "previous",
                "collected_at": collected_at or prev_c_rent.get("collected_at"),
                "as_of": today,
                "unit_area": unit_area,
                "complexes": {},
            })
            rbucket["complexes"][cid] = {
                "complex_name": meta.get("complex_name"),
                "naver_complex_no": meta.get("naver_complex_no"),
                "unit_area": unit_area,
                "as_of": today,
                "source": source_label or prev_c_rent.get("source") or "previous",
                "collected_at": collected_at or prev_c_rent.get("collected_at"),
                **rent_file_complex,
            }

        # 3) listings_index.json 단지 엔트리 결합 (매매 + 호가 기준 전세가율·갭)
        if sale_idx_block is None and rent_idx_complex:
            # 매매 없이 전월세만 수집된 경우에도 인덱스 엔트리 생성 (단, 매매 표본 없음 → 비율/갭 None)
            sale_idx_block = {
                "complex_name": meta.get("complex_name"),
                "unit_area": unit_area,
                "count": 0,
                "min_asking": None,
                "median_asking": None,
                "prev_min_asking": None,
                "prev_count": None,
                "new_count": 0,
                "cut_count": 0,
                "removed_count": 0,
                "bargain_count": 0,
                "tx_median_3m": None,
                "tx_median_3m_count": 0,
                "ask_gap_pct": None,
                "watch": is_watch,
                "listings_file": sale_file_name,
                "rent_listings_file": rent_file_name,
                "stale": True,
                "as_of": today,
                "source": source_label or "previous",
                "collected_at": collected_at,
                "generated_at": generated_at,
            }

        if sale_idx_block is not None:
            if rent_idx_complex:
                j_sub = rent_idx_complex.get("jeonse") or {}
                ratio_ask, gap_ask, rent_basis = compute_asking_jeonse_metrics(
                    sale_idx_block.get("count"),
                    sale_idx_block.get("median_asking"),
                    j_sub.get("count"),
                    j_sub.get("median_deposit"),
                    as_of=j_sub.get("as_of") or sale_idx_block.get("as_of") or today,
                    source=source_label or sale_idx_block.get("source"),
                )
                sale_idx_block["rent"] = rent_idx_complex
                sale_idx_block["jeonse_ratio_asking_pct"] = ratio_ask
                sale_idx_block["gap_asking_manwon"] = gap_ask
                sale_idx_block["rent_basis"] = rent_basis
            index_complexes[cid] = sale_idx_block

    sale_available = any(b.get("complexes") for b in list_files_a.values()) or any(
        b.get("complexes") for b in list_files_b.values()
    )
    rent_available = any(b.get("complexes") for b in rent_files.values())
    available = sale_available or rent_available

    reason = None
    if not available:
        bits = [f"{cid}: {msg}" for cid, msg in {**skipped, **failures}.items()]
        reason = "; ".join(bits) if bits else "수집된 매물 없음"

    rent_reason = None
    if not rent_available:
        rbits = []
        for cid, tmap in {**rent_skipped, **rent_failures}.items():
            for rt, msg in (tmap or {}).items():
                rbits.append(f"{cid}/{rt}: {msg}")
        rent_reason = "; ".join(rbits[:6]) if rbits else (reason or "전월세 호가 미수집")

    index_payload = (
        _enforce_index_file_cap({
            "available": True,
            "generated_at": generated_at,
            "source": source_label or "previous",
            "collected_at": collected_at,
            "ref_date": ref_date,
            "unit_area": unit_area,
            "rent_available": rent_available,
            "complexes": index_complexes,
        })
        if available else
        {"available": False, "reason": reason, "generated_at": generated_at, "ref_date": ref_date}
    )

    result = {
        "available": available,
        "rent_available": rent_available,
        "source": source_label,
        "ref_date": ref_date,
        "trade_types": active_trade_types,
        "counts": {cid: (index_complexes.get(cid) or {}).get("count") for cid in sources},
        "rent_counts": {
            cid: {
                "jeonse": ((index_complexes.get(cid) or {}).get("rent") or {}).get("jeonse", {}).get("count"),
                "monthly": ((index_complexes.get(cid) or {}).get("rent") or {}).get("monthly", {}).get("count"),
            }
            for cid in sources
        },
        "type_summary": type_summary,
        "failures": failures,
        "skipped": skipped,
        "rent_failures": rent_failures,
        "rent_skipped": rent_skipped,
        "requests": requests_made,
        "partial": partial,
        "blocked_at": blocked_at,
    }

    if dry_run:
        result["dry_run"] = True
        result["index_complexes"] = {k: {kk: vv for kk, vv in v.items() if kk != "listings"}
                                     for k, v in index_complexes.items()}
        return result

    _write_json(Path(out_dir) / "listings_index.json", index_payload)
    written = ["listings_index.json"]
    for lawd in lawd_codes:
        if lawd in list_files_a:
            _write_json(Path(out_dir) / f"list_{lawd}.json",
                        {**list_files_a[lawd], "available": True})
        else:
            _write_json(Path(out_dir) / f"list_{lawd}.json", {
                "available": False,
                "reason": reason,
                "generated_at": generated_at,
            })
        written.append(f"list_{lawd}.json")

        if lawd in list_files_b:
            _write_json(Path(out_dir) / f"list_{lawd}_b.json",
                        {**list_files_b[lawd], "available": True})
            written.append(f"list_{lawd}_b.json")
        elif has_expansion_by_lawd.get(lawd):
            _write_json(Path(out_dir) / f"list_{lawd}_b.json", {
                "available": False,
                "reason": reason,
                "generated_at": generated_at,
            })
            written.append(f"list_{lawd}_b.json")

        if want_rent_types:
            if lawd in rent_files:
                rent_payload = _enforce_rent_file_cap({**rent_files[lawd], "available": True})
                _write_json(Path(out_dir) / f"list_{lawd}_rent.json", rent_payload)
                written.append(f"list_{lawd}_rent.json")
            elif source == "none" or (Path(out_dir) / f"list_{lawd}_rent.json").exists():
                _write_json(Path(out_dir) / f"list_{lawd}_rent.json", {
                    "available": False,
                    "reason": rent_reason,
                    "generated_at": generated_at,
                })
                written.append(f"list_{lawd}_rent.json")

    result["written"] = written
    return result


# ── 호가 변동 이력 (작업 10-B: listings_history.json) ─────────────────────────
def _extract_top_cuts(list_payloads: list[dict], day_as_of: str, limit: int = 5) -> tuple[list[dict], int]:
    """list_<lawd>*.json 에서 가장 큰 호가 인하 상위 N건과 활성 재등장 건수를 추출한다."""
    cuts: list[dict] = []
    seen_cut_keys: set[tuple] = set()
    relisting_from_lists = 0
    for payload in list_payloads:
        if not isinstance(payload, dict) or not payload.get("available"):
            continue
        for cid_str, cblock in (payload.get("complexes") or {}).items():
            if not isinstance(cblock, dict):
                continue
            cname = cblock.get("complex_name")
            unit_area = cblock.get("unit_area") or 84
            for lst in cblock.get("listings") or []:
                if not isinstance(lst, dict) or lst.get("status") == STATUS_REMOVED:
                    continue
                if lst.get("relisting"):
                    relisting_from_lists += 1
                diff = lst.get("change_amount")
                ask_p = lst.get("asking_price")
                prev_p = lst.get("prev_asking_price")
                if not (isinstance(diff, (int, float)) and diff < 0 and ask_p and prev_p):
                    continue
                floor_label = lst.get("floor_label") or (f"{lst['floor']}층" if lst.get("floor") is not None else None)
                dedup_key = (str(cid_str), str(lst.get("dong") or ""), str(floor_label or ""), int(ask_p), int(prev_p))
                if dedup_key in seen_cut_keys:
                    continue
                seen_cut_keys.add(dedup_key)
                cuts.append({
                    "listing_id": lst.get("listing_id"),
                    "complex_id": int(cid_str) if str(cid_str).isdigit() else cid_str,
                    "complex_name": lst.get("complex_name") or cname,
                    "area_label": str(lst.get("area_label") or unit_area),
                    "dong": lst.get("dong"),
                    "floor_label": floor_label,
                    "prev_asking_price": int(prev_p),
                    "asking_price": int(ask_p),
                    "change_amount": int(round(diff)),
                    "change_pct": lst.get("change_pct"),
                    "as_of": day_as_of,
                })
    cuts.sort(key=lambda x: (x["change_amount"], x["asking_price"]))
    return cuts[:limit], relisting_from_lists


def build_history_day_entry(
    index_payload: dict,
    *,
    list_payloads: list[dict] | None = None,
    as_of: str | None = None,
) -> dict | None:
    """listings_index.json 1회 스냅샷 → listings_history.json 의 days[] 1일 엔트리.

    값이 없는 지표(매매/전세/월세 0건·표본 부족 전세가율 등)는 0으로 채우지 않고 null로 유지한다.
    """
    if not isinstance(index_payload, dict) or not index_payload.get("available"):
        return None
    c_map = index_payload.get("complexes")
    if not isinstance(c_map, dict) or not c_map:
        return None

    as_ofs = [
        str(b.get("as_of"))[:10]
        for b in c_map.values()
        if isinstance(b, dict) and b.get("as_of")
    ]
    day_as_of = str(as_of)[:10] if as_of else (
        max(as_ofs) if as_ofs else (str(index_payload.get("generated_at") or "")[:10] or _today())
    )

    day_complexes: dict[str, dict] = {}
    new_total = 0
    cut_total = 0
    removed_total = 0
    relisting_total = 0
    has_relisting_idx = False

    for cid, c in c_map.items():
        if not isinstance(c, dict):
            continue
        sale_cnt = int(c.get("count") or 0)
        sale_med = c.get("median_asking") if (sale_cnt > 0 and c.get("median_asking") is not None) else None

        rent = c.get("rent") if isinstance(c.get("rent"), dict) else {}
        rent_summary = c.get("rent_summary") if isinstance(c.get("rent_summary"), dict) else {}
        j = rent.get("jeonse") if isinstance(rent.get("jeonse"), dict) else {}
        m = rent.get("monthly") if isinstance(rent.get("monthly"), dict) else {}

        j_cnt = int(j.get("count") if j.get("count") is not None else (rent_summary.get("jeonse_count") or 0))
        j_med_raw = j.get("median_deposit") if "median_deposit" in j else rent_summary.get("jeonse_median")
        j_med = j_med_raw if (j_cnt > 0 and j_med_raw is not None) else None

        m_cnt = int(m.get("count") if m.get("count") is not None else (rent_summary.get("monthly_count") or 0))
        m_dep = m.get("median_deposit") if (m_cnt > 0 and m.get("median_deposit") is not None) else None
        m_rent = m.get("median_monthly_rent") if (m_cnt > 0 and m.get("median_monthly_rent") is not None) else None

        ratio = c.get("jeonse_ratio_asking_pct")
        ratio_val = round(float(ratio), 1) if isinstance(ratio, (int, float)) and not isinstance(ratio, bool) else None

        day_complexes[str(cid)] = {
            "sale": {"count": sale_cnt, "median_asking": sale_med},
            "jeonse": {"count": j_cnt, "median_deposit": j_med},
            "monthly": {"count": m_cnt, "median_deposit": m_dep, "median_monthly_rent": m_rent},
            "bargain_count": int(c.get("bargain_count") or 0),
            "jeonse_ratio_asking_pct": ratio_val,
        }

        new_total += int(c.get("new_count") or 0)
        cut_total += int(c.get("cut_count") or 0)
        removed_total += int(c.get("removed_count") or 0)
        if "relisting_count" in c and c.get("relisting_count") is not None:
            has_relisting_idx = True
            relisting_total += int(c.get("relisting_count") or 0)

    top_cuts, relisting_from_lists = _extract_top_cuts(list_payloads or [], day_as_of)
    if not has_relisting_idx:
        relisting_total = relisting_from_lists

    return {
        "as_of": day_as_of,
        "complexes": day_complexes,
        "changes": {
            "new": new_total,
            "cut": cut_total,
            "removed": removed_total,
            "relisting": relisting_total,
        },
        "top_cuts": top_cuts,
    }


def merge_history_days(
    existing_history: dict | None,
    day_entry: dict,
    *,
    generated_at: str | None = None,
    unit_area: int = 84,
    max_days: int = HISTORY_MAX_DAYS,
) -> dict:
    """기존 listings_history.json + 오늘 1일 엔트리 → 같은 as_of 덮어쓰기 · 최근 max_days일 최신순 유지."""
    existing_days = (existing_history.get("days") or []) if isinstance(existing_history, dict) else []
    by_day: dict[str, dict] = {}
    for d in existing_days:
        if isinstance(d, dict) and d.get("as_of"):
            by_day[str(d["as_of"])[:10]] = d
    by_day[str(day_entry["as_of"])[:10]] = day_entry

    sorted_days = sorted(by_day.values(), key=lambda x: str(x.get("as_of") or ""), reverse=True)[:max_days]
    return {
        "schema": HISTORY_SCHEMA_VERSION,
        "generated_at": generated_at or datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "unit_area": int(unit_area or 84),
        "days": sorted_days,
        "summary": {
            "latest": sorted_days[0]["as_of"] if sorted_days else None,
            "days": len(sorted_days),
        },
    }


def append_listings_history(out_dir: Path, *, max_days: int = HISTORY_MAX_DAYS) -> dict | None:
    """out_dir/listings_index.json을 읽어 listings_history.json에 오늘 스냅샷을 append(같은 날 덮어쓰기)한다."""
    out_dir = Path(out_dir)
    li = _load_json(out_dir / "listings_index.json")
    if not isinstance(li, dict) or not li.get("available"):
        return None

    list_files: set[str] = set()
    for cblock in (li.get("complexes") or {}).values():
        if isinstance(cblock, dict) and cblock.get("listings_file"):
            list_files.add(str(cblock["listings_file"]))
    list_payloads = [p for fname in sorted(list_files) if isinstance((p := _load_json(out_dir / fname)), dict)]

    day_entry = build_history_day_entry(li, list_payloads=list_payloads)
    if day_entry is None:
        return None

    hist_path = out_dir / "listings_history.json"
    existing = _load_json(hist_path) if hist_path.exists() else None
    merged = merge_history_days(
        existing,
        day_entry,
        generated_at=li.get("generated_at"),
        unit_area=int(li.get("unit_area") or 84),
        max_days=max_days,
    )
    _write_json(hist_path, merged)
    return merged


def compute_jeonse_ratio_change(
    history: dict | None,
    complex_id: str | int,
    current_ratio: float | None,
    current_as_of: str | None = None,
) -> dict:
    """이력에서 해당 단지의 직전(가능하면 7일 전 전주, 없으면 직전 점) 전세가율과 변화량(%p)을 계산한다.

    현재값 또는 직전 점이 없으면 None(추정·0 채우기 금지).
    """
    if current_ratio is None or isinstance(current_ratio, bool):
        return {
            "jeonse_ratio_pct": None,
            "jeonse_ratio_prev_pct": None,
            "jeonse_ratio_delta_pct": None,
        }
    cur_val = round(float(current_ratio), 1)
    days = (history.get("days") or []) if isinstance(history, dict) else []
    cid_str = str(complex_id)
    cur_ymd = str(current_as_of)[:10] if current_as_of else None

    earlier: list[tuple[str, float]] = []
    for d in sorted(days, key=lambda x: str((x or {}).get("as_of") or ""), reverse=True):
        if not isinstance(d, dict) or not d.get("as_of"):
            continue
        d_ymd = str(d["as_of"])[:10]
        if cur_ymd and d_ymd >= cur_ymd:
            continue
        c_entry = (d.get("complexes") or {}).get(cid_str)
        if not isinstance(c_entry, dict):
            continue
        r = c_entry.get("jeonse_ratio_asking_pct")
        if isinstance(r, (int, float)) and not isinstance(r, bool):
            earlier.append((d_ymd, round(float(r), 1)))

    if not earlier:
        return {
            "jeonse_ratio_pct": cur_val,
            "jeonse_ratio_prev_pct": None,
            "jeonse_ratio_delta_pct": None,
        }

    prev_val = earlier[0][1]
    if cur_ymd:
        for d_ymd, r_val in earlier:
            gap = _days_between(d_ymd, cur_ymd)
            if gap is not None and gap >= 7:
                prev_val = r_val
                break

    return {
        "jeonse_ratio_pct": cur_val,
        "jeonse_ratio_prev_pct": prev_val,
        "jeonse_ratio_delta_pct": round(cur_val - prev_val, 1),
    }


def build_listing_alerts(
    out_dir: Path,
    *,
    watch_targets_path: Path | None = None,
    complex_lawd_map: dict[int, str] | None = None,
    start_id: int = 1,
    now_str: str | None = None,
    existing_sent_at: dict[tuple, str] | None = None,
) -> list[dict]:
    """listings_index.json + list_<lawd>.json -> LISTING_BARGAIN / LISTING_PRICE_CUT 알림 생성 정본.

    export_static.py 와 collect_listings_playwright.py 양쪽이 이 단일 함수를 사용한다.
    매물 삭제는 계약을 뜻하지 않으므로 LISTING_SOLD 는 만들지 않는다.
    """
    out_dir = Path(out_dir)
    li = _load_json(out_dir / "listings_index.json")
    if not isinstance(li, dict) or not li.get("available"):
        return []

    wt_path = watch_targets_path or (REPO_ROOT / "watch_targets.json")
    wt_targets = _load_json(wt_path) or []
    targets_by_cid = {
        int(t.get("complex_id", 0)): t.get("target_price")
        for t in wt_targets
        if isinstance(t, dict) and str(t.get("unit_type_label") or "84").startswith("84")
    }

    if complex_lawd_map is None:
        cfg = _load_json(DEFAULT_CONFIG) or {}
        complex_lawd_map = {
            int(cid): str(meta.get("lawd_cd") or "41463")
            for cid, meta in (cfg.get("sources") or {}).items()
            if str(cid).isdigit()
        }

    listing_now_str = now_str or datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    next_alert_id = start_id
    out: list[dict] = []
    list_cache: dict[str, dict] = {}
    prev_ts = existing_sent_at or {}
    history_data = _load_json(out_dir / "listings_history.json")

    for cid_str, idx_block in (li.get("complexes") or {}).items():
        if isinstance(idx_block, dict) and idx_block.get("watch") is False:
            # 확장 단지(watch=false)는 매물 급매 알림 소음 방지(작업 9-0)
            continue
        try:
            cid_int = int(cid_str)
        except (TypeError, ValueError):
            continue
        lawd = complex_lawd_map.get(cid_int) or "41463"
        fname = (idx_block or {}).get("listings_file") or f"list_{lawd}.json"
        if fname not in list_cache:
            list_cache[fname] = _load_json(out_dir / fname) or {}
        block = ((list_cache[fname].get("complexes") or {}).get(cid_str)) or {}
        target_price = targets_by_cid.get(cid_int)
        as_of = block.get("as_of") or (idx_block or {}).get("as_of")
        jr_change = compute_jeonse_ratio_change(
            history_data,
            cid_str,
            (idx_block or {}).get("jeonse_ratio_asking_pct"),
            current_as_of=as_of,
        )

        for lst in block.get("listings") or []:
            if lst.get("status") == STATUS_REMOVED:
                continue
            asking = lst.get("asking_price")
            if not asking:
                continue
            lid = lst.get("listing_id")
            common = {
                "listing_id": lid,
                "tx_id": None,
                "complex_id": cid_int,
                "complex_name": (idx_block or {}).get("complex_name") or block.get("complex_name"),
                "unit_type_label": str(lst.get("area_label") or (idx_block or {}).get("unit_area") or "84"),
                "dong": lst.get("dong"),
                "floor": lst.get("floor"),
                "floor_label": lst.get("floor_label"),
                "price": asking,
                "prev_price": lst.get("prev_asking_price"),
                "change_amount": lst.get("change_amount"),
                "change_pct": lst.get("change_pct"),
                "gap_pct": lst.get("gap_pct"),
                "status": lst.get("status"),
                "relisting": bool(lst.get("relisting", False)),
                "days_on_market": lst.get("days_on_market"),
                "jeonse_ratio_pct": jr_change["jeonse_ratio_pct"],
                "jeonse_ratio_prev_pct": jr_change["jeonse_ratio_prev_pct"],
                "jeonse_ratio_delta_pct": jr_change["jeonse_ratio_delta_pct"],
                "is_bargain": lst.get("is_bargain"),
                "opinion": lst.get("summary_opinion"),
                "target_price": target_price,
                "as_of": as_of,
            }
            below_target = bool(target_price) and asking <= int(target_price)
            if lst.get("status") in (STATUS_NEW, STATUS_DOWN) and (lst.get("is_bargain") or below_target):
                sent_at = prev_ts.get(("LISTING_BARGAIN", lid, asking)) or listing_now_str
                out.append({
                    **common,
                    "id": next_alert_id,
                    "alert_type": "LISTING_BARGAIN",
                    "sent_at": sent_at,
                    "message": f"목표가 이하·급매 매물: {asking:,}만 ({lst.get('status')})",
                })
                next_alert_id += 1
            if (lst.get("change_amount") or 0) <= -1000:
                sent_at = prev_ts.get(("LISTING_PRICE_CUT", lid, asking)) or listing_now_str
                out.append({
                    **common,
                    "id": next_alert_id,
                    "alert_type": "LISTING_PRICE_CUT",
                    "sent_at": sent_at,
                    "message": f"호가 인하 {(lst.get('change_amount') or 0):+,}만",
                })
                next_alert_id += 1
    return out


def sync_listing_alerts(out_dir: Path, *, watch_targets_path: Path | None = None, now_str: str | None = None) -> int:
    """기존 alerts.json의 실거래 알림을 유지하면서 LISTING_* 알림을 최신 매물 기준으로 동기화한다."""
    out_dir = Path(out_dir)
    alerts_path = out_dir / "alerts.json"
    existing = _load_json(alerts_path) if alerts_path.exists() else None
    existing_items = (existing.get("items") or []) if isinstance(existing, dict) else []

    tx_items = [
        it for it in existing_items
        if (it.get("alert_type") or "") not in ("LISTING_BARGAIN", "LISTING_PRICE_CUT")
    ]
    prev_listing_ts = {
        (it.get("alert_type"), it.get("listing_id"), it.get("price")): it.get("sent_at")
        for it in existing_items
        if (it.get("alert_type") or "") in ("LISTING_BARGAIN", "LISTING_PRICE_CUT") and it.get("sent_at")
    }

    ts_now = now_str or datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    listing_items = build_listing_alerts(
        out_dir,
        watch_targets_path=watch_targets_path,
        start_id=len(tx_items) + 1,
        now_str=ts_now,
        existing_sent_at=prev_listing_ts,
    )
    payload = {
        "generated_at": ts_now,
        "items": tx_items + listing_items,
    }
    _write_json(alerts_path, payload)
    return len(listing_items)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SweetHome 등록 매물(호가) 수집기 — 작업 5")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="frontend/public/data 경로")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="단지 매핑 설정 JSON")
    parser.add_argument("--source", choices=["auto", "naver", "playwright", "hogangnono", "manual", "none"], default="auto",
                        help="수집원 (playwright=로컬 Chromium 세션, none=수집 실패 경로 강제 재현)")
    parser.add_argument("--from-file", type=Path, default=None, help="수동 매물 JSON 경로 (--source manual)")
    parser.add_argument("--complex", type=str, default=None, help="단지 1개만 (예: 1040)")
    parser.add_argument("--trade-types", type=str, default="sale,jeonse,monthly",
                        help="수집할 거래 유형 쉼표 구분 (기본: sale,jeonse,monthly)")
    parser.add_argument("--db", type=Path, default=None,
                        help="실거래 중위가 계산용 SQLite DB (없으면 complex_tx/*.json 사용)")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 요약만 출력")
    args = parser.parse_args(argv)

    result = run_collect(
        out_dir=args.out,
        config_path=args.config,
        source=args.source,
        manual_path=args.from_file,
        only_complex=args.complex,
        db_path=args.db,
        dry_run=args.dry_run,
        trade_types=args.trade_types,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["available"]:
        detail = result.get("failures") or result.get("skipped")
        print(f"[Listings] 매물 없음/수집 실패 — 웹은 '매물 정보 없음'으로 표시됩니다. 사유: {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
