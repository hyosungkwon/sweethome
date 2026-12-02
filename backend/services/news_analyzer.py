# 대시보드 뉴스 하이라이트 및 텔레그램 주요 뉴스 최소 영향도 점수 (프론트 NEWS_HIGHLIGHT_MIN_IMPACT 와 동일)
NEWS_HIGHLIGHT_MIN_IMPACT: float = 4.0

REGION_MAP: dict[str, str] = {
    "정자동": "성남시 분당구",
    "판교":   "성남시 분당구",
    "분당":   "성남시 분당구",
    "서현":   "성남시 분당구",
    "수내":   "성남시 분당구",
    "야탑":   "성남시 분당구",
    "이매":   "성남시 분당구",
    "정자":   "성남시 분당구",
    "수정구": "성남시 수정구",
    "태평동": "성남시 수정구",
    "중원구": "성남시 중원구",
    "성남":   "성남시",
    "수지":   "용인시 수지구",
    "죽전":   "용인시 수지구",
    "풍덕천": "용인시 수지구",
    "상현":   "용인시 수지구",
    "동천":   "용인시 수지구",
    "기흥":   "용인시 기흥구",
    "동백":   "용인시 기흥구",
    "신갈":   "용인시 기흥구",
    "흥덕":   "용인시 기흥구",
    "처인":   "용인시 처인구",
    "용인":   "용인시",
}

# 구체적 지역부터 우선 매칭
_REGION_PRIORITY = [
    "정자동", "판교", "분당", "서현", "수내", "야탑", "이매", "정자",
    "수정구", "태평동", "중원구",
    "성남",
    "수지", "죽전", "풍덕천", "상현", "동천",
    "기흥", "동백", "신갈", "흥덕",
    "처인",
    "용인",
]

POSITIVE_RULES: dict[str, tuple[list[str], float]] = {
    "교통":    (["GTX", "개통", "연장", "신설역", "착공 확정", "신분당선", "지하철", "역세권", "광역버스"], 2.0),
    "개발":    (["재건축", "재개발", "허가", "준공", "신도시", "도시개발", "리모델링"], 2.0),
    "학군":    (["신설 학교", "학원가", "특목고", "과학고", "외고", "자사고", "명문고", "학군"], 1.5),
    "규제완화": (["규제 해제", "토허제 해제", "규제완화", "투기과열 해제", "조정 해제"], 2.5),
}

NEGATIVE_RULES: dict[str, tuple[list[str], float]] = {
    "규제":  (["토허제 지정", "대출 규제", "규제 강화", "규제지역", "조정대상", "투기과열지구"], 2.0),
    "공급":  (["대규모 공급", "미분양", "입주 물량", "공급 과잉"], 1.5),
    "경제":  (["금리 인상", "경기 침체", "거래절벽", "집값 하락", "부동산 침체", "하락세"], 2.0),
}


def analyze(title: str, summary: str = "") -> dict:
    text = f"{title} {summary or ''}"

    pos_score = 0.0
    neg_score = 0.0
    pos_category: str | None = None
    neg_category: str | None = None

    for cat, (keywords, weight) in POSITIVE_RULES.items():
        for kw in keywords:
            if kw in text:
                pos_score += weight
                if pos_category is None:
                    pos_category = cat
                break  # 카테고리당 1회만 가산

    for cat, (keywords, weight) in NEGATIVE_RULES.items():
        for kw in keywords:
            if kw in text:
                neg_score += weight
                if neg_category is None:
                    neg_category = cat
                break

    if pos_score > neg_score:
        sentiment = "호재"
        category = pos_category
        impact_score = min(10.0, pos_score * 2)
    elif neg_score > pos_score:
        sentiment = "악재"
        category = neg_category
        impact_score = min(10.0, neg_score * 2)
    else:
        sentiment = "중립"
        category = pos_category or neg_category
        impact_score = min(10.0, max(pos_score, neg_score) * 2)

    return {
        "sentiment": sentiment,
        "category": category or "기타",
        "impact_score": round(impact_score, 1),
        "region": _extract_region(text),
    }


def _extract_region(text: str) -> str | None:
    for key in _REGION_PRIORITY:
        if key in text:
            return REGION_MAP.get(key)
    return None
