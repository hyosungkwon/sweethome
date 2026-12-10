"""성남시·용인시 6개 구 행정표준코드(LAWD_CD) 및 대출 규제 단일 기준 모듈."""
from __future__ import annotations

from services.bjdong_codes import BJ_DONGS, BJ_DONG_SIGUNGU

# 실거래 수집 기본 기간(개월). 36개월 = 3년치.
# 수집 스크립트·스냅샷 익스포터·수집 현황 API/UI가 모두 이 값을 기준으로 삼는다.
DEFAULT_BACKFILL_MONTHS = 36

# 행정표준코드(5자리 시군구 코드) 기준 정확한 매핑
# - 41131: 성남시 수정구
# - 41133: 성남시 중원구
# - 41135: 성남시 분당구
# - 41461: 용인시 처인구
# - 41463: 용인시 기흥구
# - 41465: 용인시 수지구
REGION_RULES: dict[str, dict] = {
    "41131": {
        "name": "성남시 수정구",
        "short_name": "성남 수정구",
        "sigungu": "수정구",
        "type": "투기과열",
        "regulation_type": "투기과열지구·조정대상지역",
        "ltv_no_home": 40,
        "ltv_1home": 0,
        "is_tohe": True,
        "effective_from": "2025-10-15",
        "source": "국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지",
        "verified": True,
    },
    "41133": {
        "name": "성남시 중원구",
        "short_name": "성남 중원구",
        "sigungu": "중원구",
        "type": "투기과열",
        "regulation_type": "투기과열지구·조정대상지역",
        "ltv_no_home": 40,
        "ltv_1home": 0,
        "is_tohe": True,
        "effective_from": "2025-10-15",
        "source": "국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지",
        "verified": True,
    },
    "41135": {
        "name": "성남시 분당구",
        "short_name": "성남 분당구",
        "sigungu": "분당구",
        "type": "투기과열",
        "regulation_type": "투기과열지구·조정대상지역",
        "ltv_no_home": 40,
        "ltv_1home": 0,
        "is_tohe": True,
        "effective_from": "2025-10-15",
        "source": "국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지",
        "verified": True,
    },
    "41461": {
        "name": "용인시 처인구",
        "short_name": "용인 처인구",
        "sigungu": "처인구",
        "type": "일반",
        "regulation_type": "일반",
        "ltv_no_home": 70,
        "ltv_1home": 60,
        "is_tohe": False,
        "effective_from": "2026-07-01",
        "source": "국토교통부 공고 제2026-883호 비규제 유지 / 금융위 비규제 일반 무주택 70%(생애최초 80%)",
        "verified": True,
    },
    "41463": {
        "name": "용인시 기흥구",
        "short_name": "용인 기흥구",
        "sigungu": "기흥구",
        "type": "투기과열",
        "regulation_type": "투기과열지구·조정대상지역",
        "ltv_no_home": 40,
        "ltv_1home": 0,
        "is_tohe": True,
        "effective_from": "2026-07-01",
        "tohe_until": "2027-12-31",
        "source": "국토교통부 공고 제2026-883호 / 보도자료 2026-06-30",
        "verified": True,
    },
    "41465": {
        "name": "용인시 수지구",
        "short_name": "용인 수지구",
        "sigungu": "수지구",
        "type": "투기과열",
        "regulation_type": "투기과열지구·조정대상지역",
        "ltv_no_home": 40,
        "ltv_1home": 0,
        "is_tohe": True,
        "effective_from": "2025-10-15",
        "source": "국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지",
        "verified": True,
    },
}

DEFAULT_RULE: dict = {
    "name": "기타",
    "short_name": "기타",
    "sigungu": "",
    "type": "일반",
    "regulation_type": "일반",
    "ltv_no_home": 70,
    "ltv_1home": 60,
    "is_tohe": False,
    "effective_from": "2026-07-01",
    "source": "비규제지역 기본 기준",
    "verified": False,
}

# 하위 호환용 딕셔너리
REGION_LTV: dict[str, dict[str, int]] = {
    code: {"ltv_no_home": info["ltv_no_home"], "ltv_1home": info["ltv_1home"]}
    for code, info in REGION_RULES.items()
}

REGULATION_NAME: dict[str, str] = {
    code: info["regulation_type"]
    for code, info in REGION_RULES.items()
}

DISTRICTS: list[tuple[str, str, str]] = [
    (code, info["short_name"], info["regulation_type"])
    for code, info in REGION_RULES.items()
]

DISTRICT_LIST: list[tuple[str, str]] = [
    (code, info["short_name"])
    for code, info in REGION_RULES.items()
]


def get_rule(dong_or_lawd_code: str | None) -> dict:
    """10자리 법정동 코드 또는 5자리 시군구 코드로 규칙 조회."""
    code = (dong_or_lawd_code or "")[:5]
    return REGION_RULES.get(code, DEFAULT_RULE)


SEED_REGIONS: list[tuple[str, str, str, str]] = [
    # 법정동 코드표(services/bjdong_codes.py)에서 파생한다.
    # 2026-12 이전에는 가나다순으로 코드를 추정한 표를 손으로 적어 두었고, 실제 법정동코드와
    # 달라 지역탐색에서 정자동→백현동(판교) 단지 표시, 백현동→단지 없음 같은 오류가 났다.
    # 지금은 행정안전부 행정표준코드 기준 표 한 곳에서만 생성한다(동·읍면 86개).
    ("경기도", BJ_DONG_SIGUNGU[code], dong, code)
    for code, dong in BJ_DONGS.items()
]
