# ROADMAP.md — SweetHome 마스터 기획서 및 작업 로드맵

> 이 문서는 **SweetHome** 프로젝트의 전체 방향, 구현 현황, 확인된 이슈, 단계별 작업 계획을 기록하는 단일 기준 문서입니다.

---

## 1. 프로젝트 비전

- **대상 지역**: 경기도 성남시(수정·중원·분당구) · 용인시(기흥·수지·처인구) → 추후 수도권 전역 확장 가능 구조
- **핵심 가치**:
  1. 누구나 GitHub에서 클론해 자신의 API 키로 로컬에서 전체 기능(자동 수집·Prophet 예측·텔레그램 알림)을 실행할 수 있다.
  2. 설치 없이도 **GitHub Pages 라이브 데모**(`https://hyosungkwon.github.io/sweethome/`)에서 매일 자동 갱신되는 정적 스냅샷 데이터로 시세·비교·예산/대출 계산·관심 단지 관리를 바로 체험할 수 있다.

---

## 2. 구현 완료 현황 (Phase 1 ~ 7)

| Phase | 주요 구현 내용 | 상태 |
|---|---|---|
| Phase 1 | FastAPI + SQLite + React/Vite 기반 구축, 국토부 실거래가 API 수집, 지역/단지 탐색 | 완료 |
| Phase 2 | 평형 자동 클러스터링(`±3㎡`), 실거래가 시계열 차트, 즐겨찾기(Watchlist), 대출 시뮬레이터 | 완료 |
| Phase 3 | 텔레그램 봇 알림(목표가 이하/급락/신저가/거래량 급증) + 알림 이력 | 완료 |
| Phase 4 | 네이버·구글 RSS 부동산 뉴스 수집 및 키워드 기반 감성·영향도 분석 | 완료 |
| Phase 5 | Prophet 시계열 AI 가격 예측 (3·6·12개월 + 신뢰구간 + Windows Python 3.14 호환 패치) | 완료 |
| Phase 6 | 종합 투자 점수 엔진, 개인 재무 프로필(`ProfileContext`), 대시보드 추천 TOP 5 | 완료 |
| Phase 7 | 24개월 백필 스크립트, 수집 현황 대시보드, 구별 비교, 단지 1:1~3 비교, 사용 매뉴얼, 텔레그램 진단 | 완료 |

---

## 3. 다음 작업 로드맵 (Phase 8 ~ 10)

### Phase 8 — 치명적 버그 수정 및 데이터 정합성 확보 (`v1.1.0`)
1. **주간 AI 예측 배치 `NameError` 수정**
   - `backend/main.py` `_prediction_batch()`에 `Transaction` 모델 import 누락 수정
2. **용인시 처인구(`41461`) / 수지구(`41465`) 코드 및 LTV 규칙 통일**
   - `backend/main.py`: 처인구 법정동 시드 코드를 `41461xxxxx`로 정상화 (기존 `41465...` 오타 수정)
   - `backend/scripts/backfill_collect.py` & `backend/routers/admin.py` & `backend/services/district_stats.py`: `41461`(용인 처인구)와 `41465`(용인 수지구)를 6개 구로 정확히 분리
   - `backend/services/simulator.py` & `backend/services/scorer.py` & `backend/routers/compare.py`: 구 코드별 이름·규제·LTV 규칙을 단일 상수 모듈(`backend/services/region_rules.py`)로 통합해 파일 간 충돌 제거
   - `backend/main.py`: API에서 실제 수신되는 미등록 법정동 누락 방지(또는 마이그레이션 보정)
3. **구별 비교 뉴스 감성 점수 한글 매핑 수정**
   - `backend/services/district_stats.py`: `{"호재": 1, "악재": -1, "중립": 0}`으로 수정 (기존 영문 키로 인해 항상 `0.0` 반환되던 버그 해결)
4. **기타 정합성 보완**
   - `backend/services/predictor.py`: 하드코딩된 `"2027-03-01"` 목표일을 동적(+12개월 또는 설정 가능)으로 개선
   - `backend/main.py`: 루트 헬스체크 메시지 버전 동기화

### Phase 9 — 미완성 기능 마무리 (`v1.2.0`)
1. **예산계산기(`/calculator`) 정식 구현**
   - `frontend/src/pages/Calculator.jsx` 플레이스홀더 교체
   - 보유 현금, 연소득, 기존 월 상환액, 무주택 여부, 금리/만기, 희망 지역(LTV 자동 반영)을 입력하면 **LTV 한도·DSR 40% 한도·최대 대출 가능액·최대 매수 가능 주택 가격·월 상환액·안전/적정/최대 시나리오 3단계**를 즉시 계산
   - `ProfileContext`("내 정보")와 양방향 연동 및 예산 내 추천 단지 탐색 연결
2. **종합 투자 점수 100점 만점 체계 정비**
   - 현재 A(30)+B(20)+C(20)+D(15) = **85점 만점**인 구조를 **100점 만점**으로 재조정 (예: 거래 유동성/신뢰도 점수 E 15점 추가 또는 A~D 가중치 100점 스케일링)하고, 백엔드(`scorer.py`)·대시보드 모달(`Dashboard.jsx`)·매뉴얼(`Manual.jsx`)의 기준 표기를 완전히 일치시킴

### Phase 10 — GitHub Pages 라이브 배포 & 자동 스냅샷 파이프라인 (`v1.3.0`)
1. **정적 스냅샷 익스포터 (`backend/scripts/export_static.py`)**
   - SQLite DB의 지역·단지·시세 요약·월별 추이·예측·뉴스·구별 통계를 경량 JSON 번들로 `frontend/public/data/`에 내보내기
2. **프론트엔드 듀얼 모드 API 클라이언트 (`frontend/src/api/client.js`)**
   - 로컬 개발 시(`VITE_API_MODE=api`): FastAPI 백엔드(`http://localhost:8001/api`) 사용
   - GitHub Pages 배포 시(`VITE_API_MODE=static`): `public/data/*.json` 정적 데이터 조회 + 브라우저 내 클라이언트 계산(대출/예산 시뮬레이터, 투자 점수, 즐겨찾기 `localStorage`)으로 백엔드 없이 모든 핵심 화면 정상 동작
   - HashRouter 또는 GitHub Pages SPA 404 폴백 + `base: '/sweethome/'` Vite 설정
3. **GitHub Actions 자동화 (`.github/workflows/deploy.yml`)**
   - `main` 푸시 시 Vite 프로덕션 빌드 및 GitHub Pages 자동 배포
   - (선택) GitHub Secrets에 `MOLIT_API_KEY` 등록 시 매일 스케줄로 최신 실거래·뉴스 수집 → 정적 JSON 갱신 → Pages 재배포
