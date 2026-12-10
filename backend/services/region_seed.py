"""법정동 시드 동기화 — 표준 법정동 코드표로 Region 테이블을 맞춘다.

기존 DB에는 가나다순으로 추정해 넣은 잘못된 코드(예: 정자동=4113511000)와
실제로 없는 동(기흥동·흥덕동·하지석동)이 남아 있을 수 있다. 이 모듈은
`services/bjdong_codes.py`(행정안전부 행정표준코드)를 기준으로

1. 대상 6개 구에 속하지만 표준 표에 없는 코드 행을 지우고,
2. 표준 표의 동·읍면 86개를 없으면 넣고, 있으면 이름·구를 바로잡는다.

단지(Complex)의 dong_code는 국토부 실거래 응답의 법정동코드 그대로 두고 건드리지 않는다.
표시 단계에서 `bjdong_codes.canonical_region_code()`가 리 코드·폐지 코드를 동/읍면으로 올린다.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from models import Region
from services.bjdong_codes import BJ_DONGS, BJ_DONG_SIGUNGU, LAWD_SIGUNGU, LEGACY_ALIASES


def sync_regions(db: Session) -> dict[str, int]:
    """Region 테이블을 표준 법정동 코드표에 맞춘다(멱등)."""
    removed: list[str] = []
    added = 0
    fixed = 0

    rows = db.query(Region).all()
    for r in rows:
        code = (r.dong_code or "").strip()
        if code[:5] in LAWD_SIGUNGU and code not in BJ_DONGS:
            # 표준 표에 없는 코드(잘못된 시드, 폐지된 양지면 코드 등)는 지운다.
            db.delete(r)
            removed.append(code)

    existing = {
        (r.dong_code or "").strip(): r
        for r in db.query(Region).all()
        if (r.dong_code or "").strip() not in removed
    }
    for code, dong in BJ_DONGS.items():
        sigungu = BJ_DONG_SIGUNGU[code]
        row = existing.get(code)
        if row is None:
            db.add(Region(sido="경기도", sigungu=sigungu, dong=dong, dong_code=code))
            added += 1
            continue
        if row.dong != dong or row.sigungu != sigungu or row.sido != "경기도":
            row.dong, row.sigungu, row.sido = dong, sigungu, "경기도"
            fixed += 1

    db.commit()
    return {"removed": len(removed), "added": added, "fixed": fixed}


def region_code_aliases() -> dict[str, str]:
    """폐지·개칭 코드 → 현행 코드 (조회 편의용)."""
    return dict(LEGACY_ALIASES)
