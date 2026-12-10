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

## 3. 완료된 고도화 (Phase 8 ~ 10)

### ✅ Phase 8 — 치명적 버그 수정 및 데이터 정합성 확보 (`v1.1.0`, 완료)
1. **주간 AI 예측 배치 `NameError` 수정** — `backend/main.py` `_prediction_batch()`에 `Transaction` import 추가
2. **용인시 처인구(`41461`) / 수지구(`41465`) 코드 및 LTV 규칙 통일** — 단일 상수 모듈 `backend/services/region_rules.py` 생성 및 전 백엔드/프론트엔드 통일, 처인구 14개 법정동 코드 `41461xxxxx` 교정
3. **구별 비교 뉴스 감성 점수 한글 매핑 & 평당가 포맷 수정** — `district_stats.py` 한글(`호재`/`악재`/`중립`) 매핑 및 최신 거래일 기준 폴백, `DistrictCompare.jsx` `fmtPyeong` 단위 버그 수정
4. **예측 목표일 동적화** — `predictor.py` `"2027-03-01"` 하드코딩 제거

### ✅ Phase 9 — 미완성 기능 마무리 (`v1.2.0`, 완료)
1. **예산계산기(`/calculator`) 정식 구현** — `Calculator.jsx` & `POST /api/simulator/budget` (안정/적정/최대 3단계 DSR 시나리오, 부대비용 3.5% 버퍼, 6개 구별 최대 매수 가능가 비교표, 내 정보 저장 연동)
2. **종합 투자 점수 100점 만점 체계 정비** — A(35) + B(20) + C(25) + D(20) = **100점 만점**으로 백엔드(`scorer.py`) 및 전 UI 모달·차트·매뉴얼 통일

### ✅ Phase 10 — GitHub Pages 라이브 배포 & 자동 스냅샷 파이프라인 (`v1.3.0`, 완료)
1. **정적 스냅샷 익스포터 (`backend/scripts/export_static.py`)** — 개인정보 제외, 868개 단지·52,340건 실거래·250건 최신 뉴스를 2.5MB 경량 JSON으로 추출
2. **프론트엔드 듀얼 모드 (`staticClient.js` + `client.js`)** — 로컬 실행 시 FastAPI 백엔드, GitHub Pages 배포 시 정적 JSON + `localStorage` + 클라이언트 실시간 계산으로 서버 없이 전 기능 동작
3. **GitHub Actions 자동 배포 (`.github/workflows/deploy.yml`)** — `main` 푸시 시 자동 빌드 및 `https://hyosungkwon.github.io/sweethome/` 배포

### ✅ Phase 11 — 모바일 반응형 전면 개편 · PWA · 자동 스냅샷 갱신 (`v1.6.0`, 완료)
1. **모바일 반응형 앱 셸 & 전 페이지 최적화** — 모바일 하단 고정 탭바(5개) + 상단 콤팩트 헤더 + 더보기 바텀시트 + 풀스크린 단지 상세 시트, 구별비교/예산계산/알림이력/수집현황 모바일 카드 뷰, 단지비교 첫 열 sticky 고정, 전 모달 스크롤/터치 타깃/iOS 확대 방지 정비
2. **프론트엔드 도메인 규칙 단일화 & 버그 수정** — `frontend/src/constants/regionRules.js` 단일화(`Watchlist.jsx` 처인구/수지구 LTV 뒤바뀜 수정), `Simulator.jsx` 정수 억 입력 버그 수정, 구버전 85점 문구·개인 경로 제거
3. **PWA · 전역 검색 · 예산 맞춤 필터 · 백업 동기화** — `manifest.webmanifest`/`icon-192,512.png`/`sw.js` 추가, `GET /api/complexes/search` 및 대시보드·지역탐색 전역 단지 검색 + "내 예산 이내만 보기" 필터, `ProfileModal` JSON 내보내기/복원(PC↔모바일 동기화)
4. **자동 스냅샷 갱신 워크플로우** — `backend/scripts/update_snapshot.py`(JSON 복원 → 용인 처인구 포함 6개 구 자동 백필/증분 수집 → RSS 뉴스 → 재익스포트) 및 `.github/workflows/update-snapshot.yml` 일간 스케줄 + GitHub Pages 연쇄 배포

---

### ✅ Phase 11.1 — 3년치(36개월) 수집 전환 · 개선/신규기능 문서화 (`v1.6.1`, 완료)
1. **수집 기간 기본값 24개월 → 36개월(3년)** — `backend/services/region_rules.py`의 `DEFAULT_BACKFILL_MONTHS = 36` 단일 상수를 `update_snapshot.py`·`backfill_collect.py`·`export_static.py`·`routers/admin.py`가 공통 참조, `.github/workflows/update-snapshot.yml` 입력 기본값도 36
2. **수집현황 UI·매뉴얼 정합** — `Analysis.jsx`의 24개월 고정 문구를 `EXPECTED_MONTHS = 36` 기준으로 교체, 매뉴얼 기간 안내 갱신
3. **개선·신규기능 문서** — [`FEATURE_IDEAS_AND_IMPROVEMENTS.md`](FEATURE_IDEAS_AND_IMPROVEMENTS.md) 신규(개선 A 7건·신규 기능 B 8건, 실거주 매수 의사결정 특화), `REVIEW_AND_ROADMAP.md` §7과 이 문서 §4에서 연결
4. **36개월 재수집 완료** — 6개 구 216/216(100%), 실거래 61,988 → **95,640건**(+33,652), 단지 1,069개, API 오류 0건. 기흥역더퍼스트푸르지오 6 → 99건(2024-01~2026-11)

---

## 4. 향후 확장 아이디어 (Phase 12+) — 상세 실행 계획은 [`REVIEW_AND_ROADMAP.md`](REVIEW_AND_ROADMAP.md) 참조

> 2026-12-03 v1.6.0 실측 리뷰에서 확인된 **배포 상태·데이터 신선도·규제 상수 오류**와 Phase 12(12-0~12-4) 단계별 작업 지시서를 `REVIEW_AND_ROADMAP.md`에 정리했습니다. 다음 작업은 이 문서의 순서를 따릅니다.
>
> v1.6.1에서 36개월(3년) 수집으로 전환하며, **기능 개선 7건·신규 기능 8건**을 [`FEATURE_IDEAS_AND_IMPROVEMENTS.md`](FEATURE_IDEAS_AND_IMPROVEMENTS.md)에 정리했습니다. 12-3(매수 의사결정 기능)은 이 문서 B 항목을 정본으로 봅니다.

- ~~GitHub Repository Secret에 `MOLIT_API_KEY` 등록 후 `Update Snapshot Data` 수동 실행~~ → **완료 (36개월 95,640건 확보)**
- **✅ Phase 12-2 (`v1.7.0`, 완료)**: 기흥구 등 규제지역 LTV 40%/유주택 0% 정정 · 시가별 대출한도 캡(6/4/2억) · 수도권 스트레스 DSR(+3.0%p) · 회귀 테스트(`test_simulator.py`) 및 프론트/백엔드 1:1 패리티 확보
- **✅ A-5 · A-4 (`v1.7.1`, 완료)**: 국토부 API `totalCount` 기반 자동 페이지네이션(월 1,000건 초과 누락 방지), 해제 신고(`cdealType`)·직거래(`dealingGbn`) 파싱·마이그레이션·기본 제외 필터 및 단지 상세 토글 구현
- **✅ Phase 12-1 / A-1 · A-2 · A-6 (`v1.8.0`, 완료)**: 경량 시세 예측 배치(`predictor_light.py`, `predictions.json` 250건+), `meta.json` 신선도 메타 및 대시보드 배지, 36개월 신뢰도 등급 단일 상수화, 뉴스 하이라이트 임계값 `4+` 통일, 워크플로 `backfill_months=36` 및 `$GITHUB_STEP_SUMMARY` 요약 추가
- **✅ B-2 · B-3 (`v1.9.0`, 완료)**: 직전 3개월 중위가 대비 급매 탐지·할인율 배지(`bargains.json`, 대시보드 급매 TOP 5, 탐색/상세 할인율) 및 층수 구간별(저/중/고/로얄) 시세·같은 층 최근 5건 조회 구현
- **✅ B-1 (`v1.10.0`, 완료)**: 전월세 실거래 모델(`Rent`)·수집기(`molit_rent.py`, `collect_rent.py`)·`GET /api/prices/{id}/rent`·전세가율/갭/갭매수 필요현금 3-스탯 카드 및 전세 추이 차트 오버레이 구현(미수집 시 추정 금지 명시)
- **✅ B-5 · B-4 (`v1.11.0`, 완료)**: 기흥역세권 6단지 메타 큐레이션(`complex_profiles.json`) 및 URL 쿼리 DSL 기반 내 조건 맞춤 필터(구·면적·최대가·LTV자동·할인율·준공연도·역도보·전세가율·저장/공유) 구현
- **✅ B-6 · B-7 · B-8 · 12-3-F · 12-3-G (`v1.12.0`, 완료)**: 36개월 거래량 히트맵(216셀), 매수 vs 보유 손익분기(`/hold-vs-buy`), 매물(호실) 트래커(`/deals` + JSON 백업 통합), 서버리스 알림(`watch_targets.json` → `alerts.json`), 내 정보 3단계 온보딩 위저드 구현
- **✅ Phase 12-4 / A-7 (`v1.13.0`, 완료)**: 경량 인덱스(`latest.json`, `search_index.json`), 라우트별 `ErrorBoundary`, `predictor.py` 플랫폼 가드, `test_scorer.py`·`test_export_static.py` 및 `.github/workflows/ci.yml` CI 파이프라인 구축
- **✅ Phase 13-0 / A-1 · A-4 (`v1.13.1`~`v1.13.2`, 완료)**: 실거래 면적 정밀도 정규화(`area_key`) 및 1회성 중복 정리(`68,392`행, 중복 0건), UTC 날짜 밀림·`fetchJson` 실패 캐시·`filterTxs` 직거래 기본값·`molit_enabled`·`zero_tx_yms` 복원·당월 제외 진행률 등 코드 소결함 7건 수정 및 회귀 테스트 추가
- **✅ Phase 13-1 / A-2 · A-3 (`v1.14.0`, 완료)**: AI 예측 100% 커버리지(`1,387/1,387`)·옛 예측 자동 정리·구별 `pred_<lawd>.json` 및 단지별 `complex_tx/<cid>.json` 분할·200건+ 차트 월별 중위 축약 및 20px 모바일 터치 타깃·5분 주기 `meta.exported_at` 캐시 무효화 구현
- **✅ Phase 13-2 / B-1 (`v1.15.0`, 완료)**: 후보 단지 총부대비용 통합 비교 시뮬레이터(`/compare-cost`, `POST /api/simulator/compare-cost`) — 실제 지방세법 취득세 3구간·공인중개사법 중개보수+VAT·원리금/원금균등·10년 총비용·월세 대비 손익분기 민감도·URL 공유 및 Python/JS 패리티 검증 구현
- **✅ Phase 13-3 / B-2 · B-4 (`v1.16.0`, 완료)**: 매물 트래커 12항목 임장 체크리스트·세입자 만기 D-day 경고·같은 층 최근 5건/월원리금 자동 비교·사진(≤1MB)·`deals_v2` 백업 호환, 기흥역세권 6단지 통학/출퇴근 프로필 확장·2028-03 초등 입학 D-day·단지별 실거주 체크카드(`/complex/:id`, `/side-compare`) 및 개인 메모 백업 구현
- **✅ Phase 13-4 / B-3 (`v1.17.0`, 완료)**: 매일 07:00 KST 스냅샷 갱신 연동 텔레그램 자동 알림 발송(`notify_alerts.py`, `alerts.json` `tx_id`/`floor`/`discount_pct`, Actions Cache 7일 중복 방지, `send_test_alert` 수동 테스트, 발송 실패 시 워크플로 성공 유지) 구현
- **✅ 작업 5 A단계 (`v1.18.0`~`v1.18.1`, 완료)**: 기흥역세권 6단지 84㎡ 등록 매물(호가) 수집·정규화·의견 템플릿·웹 UI·텔레그램 `LISTING_*` 알림 및 `periodMonths`/`fmtPrice` 버그 수정 · 앱 표시 버전 단일 소스화
- **✅ 작업 1~4 + 작업 5 워크플로 (`v1.19.0`, 완료)**: 텔레그램 채널 역할 분리(`[웹·07:00]` vs `[NAS·07:15]`, `n8n/sweethome-alert-v2.json`, `watch_targets.json` 5단지 통합), 전월세 3개월 중위가 갭·B-1 부대비용 정본 통합·6개월 미만 미표시 가드, 07:00 스케줄 실행 확인(`run 47600758799` → `deploy 47601295861`), 워크플로 `skip_listings` 입력 및 텔레그램·매물 요약 관측성 강화
- **✅ 작업 5 PC Playwright 실수집 연동 (`v1.20.0`~`v1.21.0`, 완료)**: 로컬 Windows PC Playwright(Chromium) 기반 기흥역세권 6단지 84㎡ 네이버 호가 수집기(`collect_listings_playwright.py`) · 자동 `git pull/push` + 지연 0분 텔레그램 발송 러너(`scripts/run_listings_pc.ps1`) · 매일 07:05 작업 스케줄러(`SweetHome_Daily_Listings_0705`, `WakeToRun`) 등록 · 텔레그램 실발송 1통 및 중복 차단 0건 검증 · 대시보드 6단지 현재 호가 보드 및 단지 상세 동일 호실 묶기/`stale` 경고 UI 완료
- **✅ 작업 7 · 작업 8 (`v1.21.3`~`v1.22.0`, 완료)**: 24시간 PC 07:05 스케줄러 PowerShell 5.1 버그 수정·재등록 및 실수집 마감 · 07:00 스케줄 지연 정직 표기 · `npx impeccable detect` 전 라우트 primary 0건 및 390px 모바일 호가표/차트 가독성 개선
- **✅ 작업 9 완료 9-1~9-7 (`v1.23.0`, 완료)**: 기흥역세권 6단지(`watch:true`) + 기흥구 84㎡ 거래량 상위 확장 **18단지**(`watch:false`, 총 24단지 · 미확인 2건 `79`·`45` 비활성 보류) 네이버 매매·전세·월세 호가 동시 수집 · `select_expansion_complexes.py` 후보 선정 · `list_<lawd>_rent.json`/`list_<lawd>_b.json` 분할 · 호가 기준 전세가율·갭(`jeonse_ratio_asking_pct`/`gap_asking_manwon`, 표본 3건 미만 `null`) · 텔레그램 매물 알림 전세 요약 1줄 · 단지 상세 `RentBoard` 및 대시보드 `#district-jeonse-board`(24단지) · PC 스케줄러 `PT20M` 재등록 및 실수집 24/24 성공 · 단위 테스트 18건(`pytest` 84건) 통과
- **✅ 작업 10-A (`v1.24.0`, 완료)**: 기흥구 24단지 통합 스크리너(`/#/screener`, `screenerRows.js`·`Screener.jsx`) — 상단 요약 3칸·정렬 6종·필터 5종(44px)·390px 2~3줄 카드/640px+ 비교 표·정적 watchlist 별·표본 3건 미만 `—` + 사유·BOM 포함 12컬럼 CSV 내보내기, 대시보드 `#district-jeonse-board` 및 지역탐색 지역 카드 진입 링크(하단 탭 5개 유지), 계약 테스트 `test_listings_screener_contract.py` 5건 추가
- **✅ 작업 10-B (`v1.25.0`, 완료)**: 호가 변동 이력 `listings_history.json`(schema 1 · as_of 덮어쓰기 · 최근 60일 · 값 없으면 `null`, 수집 직후 같은 실행에서 append) · 기존 필드만으로 `relisting`(14일 이내 재등장) 감지 · 텔레그램 `LISTING_PRICE_CUT` 인하 폭·재등장·등록일 조각 및 전세 요약 전주 대비 전세가율 변화(새 알림 유형 없음) · 대시보드 `#listing-changes-card`(최근 7일 4칸·가장 큰 인하 3건·전세가율 14일 SVG 스파크라인·스크리너 링크) · `test_listings_history.py` 8건(`pytest` 97건)
- **✅ 최적화 · P1/P2 보강 (`v1.26.0`, 완료)**: 실거래 수집 배치를 동 단위(86개 동 × 2개월 = 172회)에서 **구 단위 1회(6개 구 × 2개월 = 12회)**로 축소 — 응답 항목 `sggCd`+`umdCd`로 동별 저장, `CollectLog` 동 단위 건수 유지(리 코드는 읍면 집계), 한글 필드 응답만 동별 폴백, `test_collect_batch.py` 6건 · 서비스워커 빌드별 캐시 버스팅(`stamp-service-worker` + `updateViaCache:'none'` + 새 워커 활성화 1회 새로고침) · 비교 카드 평형(㎡·평)·마지막 거래일 경과·표본(3개월/전체) 병기(`sample_counts`, `test_compare_fields.py` 3건) · 데이터 출처·기준·다음 갱신·신고 지연 공통 표기(`DataSourceNote`, `dataSource.js`) · 예측 카드 표본 건수 표시 · 모바일 가로 스크롤 페이드 힌트(`.h-scroll-hint`)
