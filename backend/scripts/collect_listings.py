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
SOURCE_LABEL = {
    "naver": "naver_land",
    "playwright": "naver_land_browser",
    "manual": "manual_file",
    "hogangnono": "hogangnono",
}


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


def fallback_listing_id(complex_id: int, dong: str | None, floor, area, asking_price: int,
                        floor_label: str | None = None) -> str:
    """수집원이 매물 고유 ID를 주지 않을 때만 쓰는 대체 키.

    주의: 가격이 키에 포함되므로 호가가 바뀌면 키가 바뀐다(같은 매물이 '신규'로 중복 집계될 수 있음).
    그래서 merge 단계에서 (동, 층, 전용면적) 2차 매칭으로 prev_asking_price·status를 복원한다.
    """
    floor_key = floor if floor is not None else (floor_label or "")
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
) -> dict | None:
    """수집원·수동 파일의 서로 다른 키 이름을 하나의 레코드로 정규화한다. 실패는 None."""
    if not isinstance(raw, dict):
        return None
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

    asking = parse_price_manwon(
        raw.get("asking_price") if raw.get("asking_price") is not None else (
            raw.get("dealOrWarrantPrc") if raw.get("dealOrWarrantPrc") is not None else raw.get("price")
        )
    )
    if not asking or asking <= 0:
        return None

    listing_id = str(raw.get("listing_id") or raw.get("articleNo") or raw.get("id") or "").strip()
    if not listing_id:
        listing_id = fallback_listing_id(complex_id, dong, floor, area, asking, floor_label)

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


def parse_naver_articles(payload: dict, *, complex_id: int, complex_name: str, lo, hi) -> list[dict]:
    """네이버 부동산 ``articleList`` 응답 → 정규화 레코드. 알 수 없는 필드는 조용히 건너뛴다."""
    out: list[dict] = []
    for art in (payload or {}).get("articleList") or []:
        rec = normalize_record(art, complex_id=complex_id, complex_name=complex_name, source="naver", lo=lo, hi=hi)
        if rec:
            out.append(rec)
    return out


def normalize_manual_file(data, config: dict) -> dict[int, list[dict]]:
    """``listings_manual.json`` → {complex_id: [레코드…]}.

    허용 형식
    A) {"source": "...", "collected_at": "...", "complexes": {"1040": [ {매물}, … ]}}
    B) {"complexes": {"1040": {"listings": [ … ]}}}
    C) [ {"complex_id": 1040, "dong": "102", "floor": 8, "area": 84.92, "asking_price": 97000}, … ]
    """
    lo = float(config.get("area_min", AREA_MIN_DEFAULT))
    hi = float(config.get("area_max", AREA_MAX_DEFAULT))
    sources = config.get("sources") or {}
    grouped: dict[int, list[dict]] = {}

    def add(cid, raw):
        try:
            cid = int(cid)
        except (TypeError, ValueError):
            return
        meta = sources.get(str(cid)) or {}
        rec = normalize_record(
            raw,
            complex_id=cid,
            complex_name=meta.get("complex_name") or raw.get("complex_name") or "?",
            source="manual",
            lo=lo,
            hi=hi,
            default_area=meta.get("unit_area_hint"),
        )
        if rec:
            grouped.setdefault(cid, []).append(rec)

    if isinstance(data, list):
        for raw in data:
            if isinstance(raw, dict):
                add(raw.get("complex_id") if raw.get("complex_id") is not None else raw.get("complexId"), raw)
        return grouped

    complexes = (data or {}).get("complexes") or {}
    if isinstance(complexes, dict):
        for cid, value in complexes.items():
            items = value.get("listings") if isinstance(value, dict) else value
            for raw in items or []:
                if isinstance(raw, dict):
                    add(cid, raw)
    return grouped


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
) -> tuple[list[dict], str | None, int]:
    """네이버 부동산 매물 목록 수집. 실패는 (빈 목록, 사유, 사용한 요청 수)로 돌려주고 예외를 올리지 않는다."""
    headers = {
        "User-Agent": policy.get("user_agent") or "Mozilla/5.0",
        "Referer": policy.get("referer") or "https://new.land.naver.com/",
        "Accept": "application/json, text/plain, */*",
    }
    max_pages = int(policy.get("max_pages_per_complex") or 3)
    delay = float(policy.get("delay_seconds") or 2.5)
    retries = int(policy.get("retries") or 3)
    backoffs = policy.get("retry_backoff_seconds") or [5, 15, 45]
    records: list[dict] = []
    last_err: str | None = None
    requests_made = 0

    for page in range(1, max_pages + 1):
        query = urllib.parse.urlencode({
            "realEstateType": "APT",
            "tradeType": "A1",  # 매매
            "areaMin": f"{lo}",
            "areaMax": f"{hi}",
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
                if e.code in (403, 429, 500, 502, 503, 504) and attempt < retries - 1:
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

        page_records = parse_naver_articles(payload, complex_id=complex_id, complex_name=complex_name, lo=lo, hi=hi)
        records.extend(page_records)
        has_more = bool(payload.get("isMoreData")) or str(payload.get("moreDataYn") or "") == "Y"
        if not has_more or not page_records:
            break
        sleep(delay)

    return records, None, requests_made


# ── 병합(상태·이력) ──────────────────────────────────────────────────────────
def load_previous(out_dir: Path, lawd_codes: list[str]) -> tuple[dict[str, dict], dict[str, dict]]:
    """어제 스냅샷 → (단지별 매물 맵, 단지별 인덱스)."""
    prev_listings: dict[str, dict] = {}
    for lawd in sorted(set(lawd_codes)):
        data = _load_json(Path(out_dir) / f"list_{lawd}.json")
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
        prev = prev_for_complex.get(lid)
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
        first_seen = (prev or {}).get("first_seen") or today
        merged.append({
            **rec,
            "prev_asking_price": prev_price,
            "change_amount": (asking - prev_price) if prev_price is not None else None,
            "change_pct": change_pct(prev_price, asking),
            "status": status,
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
) -> dict:
    """매물 수집 파이프라인 본체. 어떤 경우에도 예외를 밖으로 던지지 않고 결과 dict를 돌려준다."""
    now = now or datetime.now(KST)
    today = _today(now)
    generated_at = now.strftime("%Y-%m-%d %H:%M")
    config = _load_json(config_path) or {}
    lo = float(config.get("area_min", AREA_MIN_DEFAULT))
    hi = float(config.get("area_max", AREA_MAX_DEFAULT))
    unit_area = int(_num(config.get("unit_area_label")) or 84)
    policy = config.get("request_policy") or {}
    all_sources = config.get("sources") or {}
    sources = {k: v for k, v in all_sources.items() if not only_complex or str(k) == str(only_complex)}
    lawd_codes = sorted({str(v.get("lawd_cd") or "41463") for v in all_sources.values()}) or ["41463"]

    prev_listings, prev_index = load_previous(out_dir, lawd_codes)
    watch_targets = {
        int(t.get("complex_id", 0)): t
        for t in (_load_json(REPO_ROOT / "watch_targets.json") or [])
        if str(t.get("unit_type_label") or "84").startswith("84")
    }
    ref_date = resolve_ref_date(out_dir, now)

    collected_at = None
    source_label = SOURCE_LABEL.get(source)
    records_by_complex: dict[str, list[dict]] = {}
    failures: dict[str, str] = {}
    skipped: dict[str, str] = {}
    requests_made = 0

    if source == "none":
        for cid in sources:
            failures[str(cid)] = "source=none (수집 실패 경로 검증)"
        source_label = None

    elif source in ("manual", "auto"):
        path = manual_path
        if path is None:
            path = next((p for p in MANUAL_FILE_CANDIDATES if Path(p).exists()), None)
        data = _load_json(path) if path else None
        if isinstance(data, (dict, list)):
            records_by_complex = {str(k): v for k, v in normalize_manual_file(data, config).items()}
            collected_at = str((data.get("collected_at") if isinstance(data, dict) else None) or generated_at)
            for cid in sources:
                if str(cid) not in records_by_complex:
                    skipped[str(cid)] = f"수동 파일에 매물 없음({Path(path).name})"
            if records_by_complex:
                source_label = SOURCE_LABEL["manual"]
        elif source == "manual":
            for cid in sources:
                failures[str(cid)] = f"listings_manual.json 없음/형식 오류({path})"

    if source == "playwright" and not records_by_complex:
        from scripts.collect_listings_playwright import fetch_naver_complexes_playwright

        pw_recs, pw_fail, pw_skip, pw_used = fetch_naver_complexes_playwright(
            sources,
            policy=policy,
            lo=lo,
            hi=hi,
            headless=playwright_headless,
            sleep=sleep,
        )
        requests_made += pw_used
        failures.update(pw_fail)
        skipped.update(pw_skip)
        if pw_recs:
            records_by_complex.update(pw_recs)
            collected_at = generated_at
            source_label = SOURCE_LABEL["playwright"]

    if source in ("naver", "hogangnono", "auto") and not records_by_complex:
        deadline = time.monotonic() + float(policy.get("max_seconds_total") or 300)
        if source == "hogangnono":
            for cid in sources:
                failures[str(cid)] = "hogangnono 수집은 A단계 미구현(1순위 3일 연속 실패 단지에만 도입)"
        else:
            for cid, meta in sources.items():
                if not meta.get("enabled", True):
                    skipped[str(cid)] = "config에서 enabled=false"
                    continue
                complex_no = meta.get("naver_complex_no")
                if not complex_no:
                    skipped[str(cid)] = "네이버 단지번호 미입력(config 큐레이션 전)"
                    continue
                if requests_made >= int(policy.get("max_requests_total") or 60):
                    skipped[str(cid)] = "요청 상한(60회) 도달 — 다음 실행으로 미룸"
                    continue
                if time.monotonic() > deadline:
                    # 07:00 파이프라인이 매물 수집에 매달리지 않도록 전체 시간 상한을 둔다.
                    skipped[str(cid)] = "수집 시간 상한 도달 — 다음 실행으로 미룸"
                    continue
                recs, err, used = fetch_naver_complex(
                    complex_no,
                    complex_id=int(cid),
                    complex_name=meta.get("complex_name") or "?",
                    policy=policy, lo=lo, hi=hi, sleep=sleep,
                )
                requests_made += used
                if err:
                    failures[str(cid)] = err
                elif not recs:
                    # 200인데 84㎡ 매매 매물이 0건 → 응답 스키마가 바뀌었거나 평형 필터가 어긋난 경우가 많다.
                    # 빈 결과로 이전 데이터를 지우지 않고, 그 단지만 어제 데이터 유지 + 사유 기록.
                    skipped[str(cid)] = "매물 0건(응답 스키마/면적 필터 확인 필요) — 이전 데이터 유지"
                else:
                    records_by_complex[str(cid)] = recs
                    collected_at = generated_at
            if records_by_complex:
                source_label = SOURCE_LABEL["naver"]

    # ── 파일 조립 ────────────────────────────────────────────────────────────
    list_files: dict[str, dict] = {}
    index_complexes: dict[str, dict] = {}

    # 수집 대상이 아닌 단지(단일 단지 실행 등)는 어제 파일 블록을 그대로 이어받는다.
    for lawd in lawd_codes:
        prev_list_data = _load_json(Path(out_dir) / f"list_{lawd}.json")
        if not isinstance(prev_list_data, dict) or not prev_list_data.get("available"):
            continue
        keep = {cid: b for cid, b in (prev_list_data.get("complexes") or {}).items() if cid not in sources}
        if keep:
            list_files[lawd] = {
                "available": True,
                "generated_at": generated_at,
                "source": prev_list_data.get("source"),
                "collected_at": prev_list_data.get("collected_at"),
                "complexes": dict(keep),
            }
            for cid in keep:
                if cid in prev_index:
                    index_complexes[cid] = prev_index[cid]

    for cid, meta in sources.items():
        cid = str(cid)
        lawd = str(meta.get("lawd_cd") or "41463")
        payload = _load_json(Path(out_dir) / f"list_{lawd}.json")
        prev_list_block = ((payload.get("complexes") or {}).get(cid)
                           if isinstance(payload, dict) and payload.get("available") else None)

        if source == "none":
            # 실패 경로 강제 재현: 이전 스냅샷을 쓰지 않는다.
            continue

        records = records_by_complex.get(cid)
        if records is None:
            # 이 단지만 실패·스킵 → 어제 데이터 유지 + stale:true
            # 단, 같은 날 이미 PC Playwright 등으로 수집된 최신 데이터(as_of == today)가 있으면 stale로 덮지 않는다.
            if prev_list_block:
                reason = failures.get(cid) or skipped.get(cid) or "수집 실패"
                already_today = str(prev_list_block.get("as_of") or "")[:10] == today
                keep_stale = False if already_today else True
                bucket = list_files.setdefault(lawd, {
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
                index_complexes[cid] = {
                    **(prev_index.get(cid) or {}),
                    "stale": keep_stale,
                    **({} if already_today else {"stale_reason": reason}),
                    "as_of": prev_list_block.get("as_of"),
                    "generated_at": generated_at,
                }
            continue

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
        bucket = list_files.setdefault(lawd, {
            "available": True, "generated_at": generated_at,
            "source": source_label or "manual_file", "collected_at": collected_at,
            "complexes": {},
        })
        bucket["complexes"][cid] = listed
        index_complexes[cid] = indexed

    available = any(b.get("complexes") for b in list_files.values())
    reason = None
    if not available:
        bits = [f"{cid}: {msg}" for cid, msg in {**skipped, **failures}.items()]
        reason = "; ".join(bits) if bits else "수집된 매물 없음"

    index_payload = (
        {
            "available": True,
            "generated_at": generated_at,
            "source": source_label or "previous",
            "collected_at": collected_at,
            "ref_date": ref_date,
            "unit_area": unit_area,
            "complexes": index_complexes,
        }
        if available else
        {"available": False, "reason": reason, "generated_at": generated_at, "ref_date": ref_date}
    )

    result = {
        "available": available,
        "source": source_label,
        "ref_date": ref_date,
        "counts": {cid: (index_complexes.get(cid) or {}).get("count") for cid in sources},
        "failures": failures,
        "skipped": skipped,
        "requests": requests_made,
    }

    if dry_run:
        result["dry_run"] = True
        result["index_complexes"] = {k: {kk: vv for kk, vv in v.items() if kk != "listings"}
                                     for k, v in index_complexes.items()}
        return result

    _write_json(Path(out_dir) / "listings_index.json", index_payload)
    written = ["listings_index.json"]
    for lawd in lawd_codes:
        if lawd in list_files:
            _write_json(Path(out_dir) / f"list_{lawd}.json",
                        {**list_files[lawd], "available": True})
        else:
            # 수집 실패·미지원이어도 파일은 남겨 UI가 '매물 정보 없음'을 바로 띄우게 한다.
            _write_json(Path(out_dir) / f"list_{lawd}.json", {
                "available": False,
                "reason": reason,
                "generated_at": generated_at,
            })
        written.append(f"list_{lawd}.json")
    result["written"] = written
    return result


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

    for cid_str, idx_block in (li.get("complexes") or {}).items():
        try:
            cid_int = int(cid_str)
        except (TypeError, ValueError):
            continue
        lawd = complex_lawd_map.get(cid_int) or "41463"
        if lawd not in list_cache:
            list_cache[lawd] = _load_json(out_dir / f"list_{lawd}.json") or {}
        block = ((list_cache[lawd].get("complexes") or {}).get(cid_str)) or {}
        target_price = targets_by_cid.get(cid_int)
        as_of = block.get("as_of") or (idx_block or {}).get("as_of")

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
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["available"]:
        detail = result.get("failures") or result.get("skipped")
        print(f"[Listings] 매물 없음/수집 실패 — 웹은 '매물 정보 없음'으로 표시됩니다. 사유: {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
