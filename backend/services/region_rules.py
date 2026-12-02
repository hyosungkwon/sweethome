"""성남시·용인시 6개 구 행정표준코드(LAWD_CD) 및 대출 규제 단일 기준 모듈."""
from __future__ import annotations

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
        "type": "조정",
        "regulation_type": "조정지역",
        "ltv_no_home": 70,
        "ltv_1home": 50,
        "is_tohe": False,
    },
    "41133": {
        "name": "성남시 중원구",
        "short_name": "성남 중원구",
        "sigungu": "중원구",
        "type": "조정",
        "regulation_type": "조정지역",
        "ltv_no_home": 70,
        "ltv_1home": 50,
        "is_tohe": False,
    },
    "41135": {
        "name": "성남시 분당구",
        "short_name": "성남 분당구",
        "sigungu": "분당구",
        "type": "투기과열",
        "regulation_type": "투기과열",
        "ltv_no_home": 50,
        "ltv_1home": 30,
        "is_tohe": True,
    },
    "41461": {
        "name": "용인시 처인구",
        "short_name": "용인 처인구",
        "sigungu": "처인구",
        "type": "일반",
        "regulation_type": "일반",
        "ltv_no_home": 80,
        "ltv_1home": 70,
        "is_tohe": False,
    },
    "41463": {
        "name": "용인시 기흥구",
        "short_name": "용인 기흥구",
        "sigungu": "기흥구",
        "type": "일반",
        "regulation_type": "일반",
        "ltv_no_home": 70,
        "ltv_1home": 60,
        "is_tohe": False,
    },
    "41465": {
        "name": "용인시 수지구",
        "short_name": "용인 수지구",
        "sigungu": "수지구",
        "type": "조정",
        "regulation_type": "조정지역",
        "ltv_no_home": 70,
        "ltv_1home": 50,
        "is_tohe": False,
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
