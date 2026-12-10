"""지역탐색 동 매핑 회귀 테스트 (P0-1).

배경
----
2026-12-10 이전에는 `services/region_rules.py`의 SEED_REGIONS가 동 이름을 가나다순으로
정렬해 코드를 추정한 표였다. 실제 법정동코드와 달라서
  - 분당구 '정자동'을 고르면 코드 4113511000(실제 백현동)을 조회해 판교·백현동 단지가 보였고,
  - '백현동'을 고르면 코드 4113511200(실제 궁내동)을 조회해 '단지 없음'이 나왔으며,
  - 실제로 없는 동(기흥동·흥덕동·하지석동·설상동)이 목록에 섞여 있었다.

검증 항목
---------
1. 시드 동·읍면 코드가 행정안전부 행정표준코드(services/bjdong_codes.py)와 일치한다.
2. 배포 정적 데이터(`frontend/public/data/regions.json`)가 시드와 같은 코드·이름을 담는다.
3. 단지의 법정동코드가 실제 주소의 동과 맞는다(대표 단지 앵커 = 주소 동 일치).
4. 동별 단지 수가 기준선(fixtures/dong_complex_counts.json)보다 줄지 않는다.
   (= 단지가 다른 동으로 새거나 사라지지 않았다. 새 단지가 수집되면 수치는 늘어난다.)
5. 읍·면을 고르면 리 단위 코드로 저장된 단지까지 함께 조회된다(정자동·백현동 교차 오류 재발 방지).
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.bjdong_codes import (  # noqa: E402
    BJ_DONGS,
    BJ_DONG_SIGUNGU,
    canonical_region_code,
    dong_name,
    is_same_region,
)
from services.region_rules import SEED_REGIONS  # noqa: E402

DATA_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "data"
FIXTURES = Path(__file__).parent / "fixtures"

# 대표 단지 → 실제 주소상 법정동 (도로명주소/건축물대장 기준으로 확인한 값)
ANCHOR_COMPLEXES = [
    ("한솔마을(1단지)(청구)", "정자동", "4113510300"),   # 정자로, 정자동
    ("양지마을(5단지)(한양501-514)", "수내동", "4113510200"),
    ("샛별마을(삼부)", "분당동", "4113510100"),          # 수내로 201, 지번 분당동 39
    ("청솔마을(주공9단지)", "금곡동", "4113511100"),     # 미금로, 금곡동
    ("백현마을7단지(주공)", "백현동", "4113511000"),     # 판교역로, 백현동
    ("판교알파리움2단지", "백현동", "4113511000"),
    ("판교원마을1단지(파라곤)", "판교동", "4113510800"),  # 판교로 50, 지번 판교동 622
    ("봇들마을3단지(주공)", "삼평동", "4113510900"),
    ("무지개(6단지)(건영)", "구미동", "4113511400"),
    ("산운마을6단지(신동아파밀리에)", "운중동", "4113511500"),
    ("힐스테이트판교엘포레A6BL", "대장동", "4113511600"),
    ("기흥역더퍼스트푸르지오", "구갈동", "4146310200"),
    ("용인상하진흥더루벤스1단지", "상하동", "4146311700"),
    ("죽현마을아이파크", "보정동", "4146311800"),
    ("용인양지동문디이스트", "양지읍", "4146126200"),  # 리 코드 4146126221 → 양지읍
]


def _load_complexes() -> list[dict]:
    path = DATA_DIR / "complexes.json"
    if not path.exists():
        pytest.skip(f"정적 스냅샷이 없습니다: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_regions() -> list[dict]:
    path = DATA_DIR / "regions.json"
    if not path.exists():
        pytest.skip(f"정적 스냅샷이 없습니다: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def test_seed_regions_match_official_table():
    """시드의 (구, 동, 코드)가 행정표준코드 표와 1:1로 일치하고 중복이 없다."""
    assert len(SEED_REGIONS) == len(BJ_DONGS) == 86
    codes = [code for _, _, _, code in SEED_REGIONS]
    assert len(codes) == len(set(codes)), "시드에 중복된 법정동코드가 있습니다"

    for sido, sigungu, dong, code in SEED_REGIONS:
        assert sido == "경기도"
        assert code in BJ_DONGS, f"행정표준코드에 없는 코드: {code} {sigungu} {dong}"
        assert dong == BJ_DONGS[code], f"동 이름 불일치: {code} 시드={dong} 실제={BJ_DONGS[code]}"
        assert sigungu == BJ_DONG_SIGUNGU[code], f"구 불일치: {code} 시드={sigungu}"


def test_no_fabricated_dong_names():
    """과거 시드에 있던 실제로 없는 동이 다시 들어오지 않는다."""
    names = {dong for _, _, dong, _ in SEED_REGIONS}
    for fake in ("기흥동", "흥덕동", "하지석동", "설상동"):
        assert fake not in names, f"존재하지 않는 법정동이 시드에 있습니다: {fake}"
    # 실제로 코드가 없는 값(중원구 4113310200 등)도 사라져야 한다.
    codes = {code for _, _, _, code in SEED_REGIONS}
    assert "4113310200" not in codes
    assert "4146510800" not in codes


@pytest.mark.parametrize(
    "code,expected",
    [
        ("4113510100", "분당동"),
        ("4113510200", "수내동"),
        ("4113510300", "정자동"),
        ("4113510700", "야탑동"),
        ("4113510800", "판교동"),
        ("4113510900", "삼평동"),
        ("4113511000", "백현동"),
        ("4113511100", "금곡동"),
        ("4113511200", "궁내동"),
        ("4113511400", "구미동"),
        ("4113511500", "운중동"),
        ("4113511600", "대장동"),
        ("4146310100", "신갈동"),
        ("4146311600", "중동"),
        ("4146311700", "상하동"),
        ("4146311800", "보정동"),
        ("4146510100", "풍덕천동"),
        ("4146510700", "상현동"),
        ("4113313200", "중앙동"),
    ],
)
def test_known_dong_codes(code, expected):
    """인절미가 지적한 분당구 3개 동을 포함해 대표 코드를 고정한다."""
    assert dong_name(code) == expected


def test_regions_json_matches_seed():
    """배포되는 regions.json(정적 모드 지역탐색)이 시드와 같은 코드·이름을 담는다."""
    regions = _load_regions()
    assert {r["dong_code"]: r["dong"] for r in regions} == dict(BJ_DONGS)
    assert len(regions) == len(BJ_DONGS)
    for r in regions:
        assert r["sigungu"] == BJ_DONG_SIGUNGU[r["dong_code"]]
        assert r["sido"] == "경기도"


def test_complex_dong_codes_all_resolve():
    """모든 단지의 법정동코드가 동/읍면 단위로 해석된다(고아 단지 0건)."""
    complexes = _load_complexes()
    orphans = [c for c in complexes if canonical_region_code(c.get("dong_code")) is None]
    assert not orphans, f"지역으로 해석되지 않는 법정동코드: {orphans[:5]}"
    assert all(canonical_region_code(c["dong_code"]) in BJ_DONGS for c in complexes)


@pytest.mark.parametrize("name,dong,code", ANCHOR_COMPLEXES)
def test_anchor_complex_address_matches_dong(name, dong, code):
    """단지의 법정동코드가 실제 주소의 동과 일치한다(주소 동 일치 검사)."""
    complexes = {c["name"]: c for c in _load_complexes()}
    complex_row = complexes.get(name)
    if complex_row is None:
        pytest.skip(f"스냅샷에 단지가 없습니다: {name}")
    assert dong_name(complex_row["dong_code"]) == dong
    assert is_same_region(complex_row["dong_code"], code)


def test_dong_complex_counts_do_not_shrink():
    """동별 단지 수가 기준선보다 줄지 않는다(= 단지가 다른 동으로 새지 않았다)."""
    floors = json.loads((FIXTURES / "dong_complex_counts.json").read_text(encoding="utf-8"))
    counts = collections.Counter(
        canonical_region_code(c["dong_code"]) for c in _load_complexes()
    )
    problems = []
    for code, floor in floors.items():
        actual = counts.get(code, 0)
        if actual < floor:
            problems.append(f"{dong_name(code)}({code}) 기준 {floor} → 현재 {actual}")
    assert not problems, "동별 단지 수가 줄었습니다: " + "; ".join(problems)
    assert sum(counts.values()) == len(_load_complexes()), "단지가 중복·누락 없이 한 동에만 속해야 합니다"


def test_bundang_dong_selection_does_not_leak_other_dong():
    """인절미가 본 증상 재현: 정자동 선택 시 판교·백현동 단지가 섞이지 않고,
    백현동을 고르면 단지가 있다."""
    complexes = _load_complexes()

    def for_dong(code):
        return [c for c in complexes if is_same_region(c["dong_code"], code)]

    jeongja = for_dong("4113510300")
    assert jeongja, "정자동 단지가 비어 있습니다"
    assert not any(c["dong_code"] == "4113511000" for c in jeongja)
    assert not any(
        "백현" in c["name"] or "알파리움" in c["name"] or "판교퍼스트" in c["name"]
        for c in jeongja
    ), "정자동 목록에 백현동(판교) 단지가 섞였습니다"

    baekhyeon = for_dong("4113511000")
    assert baekhyeon, "백현동 단지가 비어 있습니다"
    assert any("백현마을" in c["name"] for c in baekhyeon)

    pangyo = for_dong("4113510800")
    assert pangyo, "판교동 단지가 비어 있습니다"


def test_ri_codes_roll_up_to_eupmyeon():
    """읍·면 코드로 조회하면 리 단위 코드 단지까지 같은 지역으로 묶인다."""
    assert canonical_region_code("4146125021") == "4146125000"  # 포곡읍 삼계리
    assert canonical_region_code("4146126221") == "4146126200"  # 양지읍 양지리
    # 2026-01-02 양지면→양지읍 승격 이전 코드도 현행 양지읍으로 해석된다.
    assert canonical_region_code("4146136000") == "4146126200"
    assert canonical_region_code("4146136021") == "4146126200"
    assert is_same_region("4146126221", "4146126200")
