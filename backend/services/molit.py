import httpx
import xmltodict
import os
from datetime import date, timedelta
from sqlalchemy.orm import Session
from models import Complex, Transaction, UnitType, CollectLog, Region

API_URL = "http://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"


async def fetch_raw(dong_code: str, yyyymm: str) -> tuple[list[dict], dict]:
    """API 호출 후 (items, debug_info) 반환. 디버그/수집 공통 사용."""
    api_key = os.getenv("MOLIT_API_KEY", "")
    lawd_cd = dong_code[:5]
    params = {
        "serviceKey": api_key,
        "LAWD_CD": lawd_cd,
        "DEAL_YMD": yyyymm,
        "numOfRows": 1000,
        "pageNo": 1,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(API_URL, params=params)

    debug = {
        "http_status": resp.status_code,
        "lawd_cd": lawd_cd,
        "yyyymm": yyyymm,
        "url": str(resp.url),
    }

    resp.raise_for_status()

    parsed = xmltodict.parse(resp.text)
    response_root = parsed.get("response", {})
    header = response_root.get("header", {})
    body = response_root.get("body", {}) or {}

    result_code = header.get("resultCode", "")
    result_msg = header.get("resultMsg", "")
    total_count = body.get("totalCount", "0")

    debug["result_code"] = result_code
    debug["result_msg"] = result_msg
    debug["total_count"] = total_count

    if result_code and not result_code.lstrip("0") == "":
        raise ValueError(f"API 오류 [{result_code}]: {result_msg}")

    items = body.get("items") or {}
    raw = items.get("item", [])
    if isinstance(raw, dict):
        raw = [raw]

    debug["items_count"] = len(raw or [])
    return raw or [], debug


async def fetch_transactions(dong_code: str, yyyymm: str) -> list[dict]:
    items, debug = await fetch_raw(dong_code, yyyymm)
    print(f"[MOLIT] {debug['lawd_cd']} {debug['yyyymm']} → "
          f"HTTP {debug['http_status']} / code={debug['result_code']} / "
          f"total={debug['total_count']} / parsed={debug['items_count']}건")
    return items


# ─── 면적 그룹핑 ──────────────────────────────────────────────────────────────

def _cluster_unit_types(unit_types: list[UnitType]) -> list[list[UnitType]]:
    """±3㎡ 이내를 같은 클러스터로 묶는다 (anchor 기준)."""
    sorted_uts = sorted(unit_types, key=lambda u: u.exclusive_area)
    clusters: list[list[UnitType]] = []
    for ut in sorted_uts:
        placed = False
        for cluster in clusters:
            if abs(ut.exclusive_area - cluster[0].exclusive_area) <= 3.0:
                cluster.append(ut)
                placed = True
                break
        if not placed:
            clusters.append([ut])
    return clusters


def relabel_unit_types(db: Session, complex_id: int) -> None:
    """단지 내 unit_types를 클러스터링 후 '59A', '84B' 형식으로 재레이블링."""
    unit_types = (
        db.query(UnitType)
        .filter(UnitType.complex_id == complex_id)
        .all()
    )
    if not unit_types:
        return

    clusters = _cluster_unit_types(unit_types)

    # 각 클러스터의 대표 면적(중앙값 정수) 계산
    def base_num(cluster: list[UnitType]) -> int:
        areas = sorted(ut.exclusive_area for ut in cluster)
        return int(areas[len(areas) // 2])

    # 같은 base_num을 공유하는 클러스터 수 집계
    base_count: dict[int, int] = {}
    for cluster in clusters:
        b = base_num(cluster)
        base_count[b] = base_count.get(b, 0) + 1

    base_idx: dict[int, int] = {}
    for cluster in clusters:
        b = base_num(cluster)
        idx = base_idx.get(b, 0)
        label = f"{b}{chr(65 + idx)}" if base_count[b] > 1 else str(b)
        base_idx[b] = idx + 1
        for ut in cluster:
            ut.area_type = label


def find_or_create_unit_type(db: Session, complex_id: int, exclusive_area: float) -> UnitType:
    """기존 unit_type 중 ±3㎡ 이내가 있으면 반환, 없으면 생성 후 전체 재레이블."""
    existing = db.query(UnitType).filter(UnitType.complex_id == complex_id).all()
    for ut in existing:
        if abs(ut.exclusive_area - exclusive_area) <= 3.0:
            return ut

    ut = UnitType(
        complex_id=complex_id,
        exclusive_area=exclusive_area,
        area_type=str(int(exclusive_area)),
    )
    db.add(ut)
    db.flush()

    relabel_unit_types(db, complex_id)
    return ut


# ─── 저장 ────────────────────────────────────────────────────────────────────

def _parse_item(item: dict, fallback_dong_code: str) -> dict:
    """영문(신규) / 한글(구형) API 필드명 양쪽 지원."""
    if "aptNm" in item:
        sgg = (item.get("sggCd") or "").strip()
        umd = (item.get("umdCd") or "").strip()
        actual_code = (sgg + umd) if (len(sgg) == 5 and len(umd) == 5) else fallback_dong_code
        return {
            "apt_name":       (item.get("aptNm") or "").strip(),
            "price_raw":      (item.get("dealAmount") or "0").replace(",", "").strip(),
            "area_raw":       (item.get("excluUseAr") or "0").replace(",", "").strip(),
            "year":           (item.get("dealYear") or "").strip(),
            "month":          (item.get("dealMonth") or "").strip().zfill(2),
            "day":            (item.get("dealDay") or "").strip().zfill(2),
            "floor_raw":      item.get("floor"),
            "build_year_raw": item.get("buildYear"),
            "address":        (item.get("roadNm") or "").strip(),
            "dong_code":      actual_code,
        }
    return {
        "apt_name":       (item.get("아파트") or "").strip(),
        "price_raw":      (item.get("거래금액") or "0").replace(",", "").strip(),
        "area_raw":       (item.get("전용면적") or "0").replace(",", "").strip(),
        "year":           (item.get("년") or "").strip(),
        "month":          (item.get("월") or "").strip().zfill(2),
        "day":            (item.get("일") or "").strip().zfill(2),
        "floor_raw":      item.get("층"),
        "build_year_raw": item.get("건축년도"),
        "address":        (item.get("도로명") or "").strip(),
        "dong_code":      fallback_dong_code,
    }


def save_transactions(db: Session, dong_code: str, raw_items: list[dict]) -> int:
    saved = 0
    skipped_no_name = 0
    skipped_dup = 0
    complexes_touched: set[int] = set()

    if raw_items:
        fmt = "영문" if "aptNm" in raw_items[0] else "한글"
        print(f"[SAVE] 수신 {len(raw_items)}건, dong_code={dong_code}, 필드형식={fmt}")

    for item in raw_items:
        f = _parse_item(item, dong_code)

        if not f["apt_name"]:
            skipped_no_name += 1
            continue

        actual_code = f["dong_code"]
        complex_obj = (
            db.query(Complex)
            .filter(Complex.name == f["apt_name"], Complex.dong_code == actual_code)
            .first()
        )
        if not complex_obj:
            try:
                build_year = int(f["build_year_raw"]) if f["build_year_raw"] else None
            except (ValueError, TypeError):
                build_year = None
            complex_obj = Complex(
                name=f["apt_name"],
                dong_code=actual_code,
                address=f["address"],
                build_year=build_year,
            )
            db.add(complex_obj)
            db.flush()

        try:
            exclusive_area = float(f["area_raw"])
        except ValueError:
            exclusive_area = 0.0

        unit_type = find_or_create_unit_type(db, complex_obj.id, exclusive_area)
        complexes_touched.add(complex_obj.id)

        try:
            price = int(f["price_raw"])
        except ValueError:
            price = 0

        year, month, day = f["year"], f["month"], f["day"]
        deal_date = f"{year}-{month}-{day}" if year else None

        try:
            floor = int(f["floor_raw"]) if f["floor_raw"] else None
        except (ValueError, TypeError):
            floor = None

        exists = (
            db.query(Transaction)
            .filter(
                Transaction.complex_id == complex_obj.id,
                Transaction.deal_date == deal_date,
                Transaction.price == price,
                Transaction.floor == floor,
                Transaction.area == exclusive_area,
            )
            .first()
        )
        if exists:
            skipped_dup += 1
            continue

        db.add(Transaction(
            complex_id=complex_obj.id,
            unit_type_id=unit_type.id,
            price=price,
            floor=floor,
            deal_date=deal_date,
            area=exclusive_area,
        ))
        saved += 1

    print(f"[SAVE] 완료 → 신규={saved}, 중복={skipped_dup}, 이름없음={skipped_no_name}")

    for cid in complexes_touched:
        relabel_unit_types(db, cid)

    db.commit()
    return saved


async def collect_dong(db: Session, dong_code: str, months: int = 3) -> int:
    today = date.today()
    total = 0
    for i in range(months):
        month_offset = today.month - i
        year = today.year
        while month_offset <= 0:
            month_offset += 12
            year -= 1
        yyyymm = f"{year}{str(month_offset).zfill(2)}"
        raw = await fetch_transactions(dong_code, yyyymm)
        total += save_transactions(db, dong_code, raw)
    return total


# ─── 배치: 전체 동 자동 수집 (APScheduler 에서 호출) ─────────────────────────

async def collect_all_dongs() -> None:
    from database import SessionLocal

    db = SessionLocal()
    try:
        regions = db.query(Region).all()
        today = date.today()
        first_of_month = today.replace(day=1)
        last_month_last = first_of_month - timedelta(days=1)

        yyyymms = [
            f"{today.year}{str(today.month).zfill(2)}",
            f"{last_month_last.year}{str(last_month_last.month).zfill(2)}",
        ]

        print(f"[Batch] 전체 수집 시작: {len(regions)}개 동, 대상월={yyyymms}")

        for region in regions:
            dong_code = region.dong_code
            total = 0
            status = "ok"
            error_msg = None
            try:
                for yyyymm in yyyymms:
                    raw = await fetch_transactions(dong_code, yyyymm)
                    total += save_transactions(db, dong_code, raw)
            except Exception as e:
                status = "error"
                error_msg = str(e)[:500]
                print(f"[Batch] {dong_code} 오류: {e}")

            db.add(CollectLog(
                dong_code=dong_code,
                count=total,
                status=status,
                error_msg=error_msg,
            ))
            db.commit()

        print(f"[Batch] 전체 수집 완료")
    finally:
        db.close()
