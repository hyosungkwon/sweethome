# SweetHome — 부동산 AI 실거래 분석 플랫폼

경기도 **성남시(수정·중원·분당구)** 및 **용인시(기흥·수지·처인구)** 아파트 실거래가를 자동 수집하고, **Prophet AI 시세 예측 · 뉴스 감성 분석 · 종합 투자 점수 · 대출/예산 시뮬레이션 · 텔레그램 알림**을 제공하는 풀스택 웹 플랫폼입니다.

- **라이브 (GitHub Pages)**: https://hyosungkwon.github.io/sweethome/
- **저장소**: https://github.com/hyosungkwon/sweethome
- **마스터 기획서**: [`ROADMAP.md`](ROADMAP.md) — 단계별 개발 이력 · 버그 수정 및 고도화 로드맵

---

## 주요 기능 (v1.27.1)

| 기능 | 경로 | 설명 |
|---|---|---|
| **서울 선행 · 거래절벽 · 관망 신호** | `/` | 대시보드 상단 카드 — 서울 핵심 6개 구(강남·서초·송파·마포·용산·성동) 실거래 3개월 거래량·가격 흐름, 기흥구 거래량 증감(거래절벽 단계)·평당/84㎡ 변화, 전세 하방 변수(전월세 실거래 또는 전세 뉴스)를 매일 07:00 자동 계산해 `market_pulse.json`으로 배포 · 관망/급매 대기 판단과 12/26 기한 D-day 표시 |
| **모바일 · PWA 지원** | 전 화면 | 모바일 하단 고정 탭바(5개) · 더보기 시트 · 풀스크린 상세 시트 · 라우트별 에러 바운더리 · 홈 화면 설치(`manifest.webmanifest` + `sw.js`) |
| **대시보드** | `/` | 전역 빠른 단지 검색, 데이터 신선도 배지, 저장된 내 조건 바로가기, 보유 현금·관심 단지·최대 매수 예산 요약, 추천 TOP 5, **최근 30일 급매 TOP 5**, 뉴스 하이라이트(`impact 4+`) |
| **지역탐색 & 내 조건 맞춤 필터** | `/explorer` | 성남·용인 전체 단지 검색 + URL 쿼리 DSL(`?lawd=&area=&priceMax=&ltv=auto&discountMin=&builtAfter=&walkMax=`) · 구별 LTV 자동 최대가 · 조건 저장/공유, 시·구·동 계층 탐색 |
| **단지 상세 · AI 예측 · 층별/전세 분석** | `/complex/:id` | 기흥역세권 6단지 메타 태그, **전세가율·갭 3-스탯 카드**, 평형별 실거래가 차트(해제 제외 · 직거래 토글 · 전세/예측 오버레이), **층수 구간별(저·중·고·로얄) 시세 및 같은 층 최근 5건**, 직전 3M 대비 할인율, 100점 종합 점수 |
| **등록 매물(호가) 분석** | `/`, `/complex/:id` | 기흥역세권 6단지 + 기흥구 84㎡ 확장 18단지(총 24단지) **전용 84㎡ 매매·전세·월세 호가**(네이버 부동산 → 수동 파일 폴백) 동시 수집 · 매매 4스탯·전일 대비·결정적 의견 · **전월세 호가(`RentBoard`)·호가 기준 전세가율·갭**(실거래 전세와 분리) · 대시보드 **기흥구 전세가율 보드(`#district-jeonse-board`)** · **호가 변동 이력(`listings_history.json`, 최근 60일) · 최근 7일 신규/인하/소멸/재등장 카드(`#listing-changes-card`) · 전세가율 14일 스파크라인** · 텔레그램 `LISTING_*`(인하 폭·재등장·등록일) + 단지별 전세 요약 1줄(전주 대비 전세가율 변화) |
| **24단지 통합 스크리너** | `/screener` | 기흥구 24단지 84㎡ 매매·전세·월세 호가 단일 표 비교 — 상단 요약 3칸(대상 단지·전세가율 중위·갭 중위), 정렬 6종(갭·전세가율·매매·월세 수익률)·필터 5종(전체·관심·전세 표본 충족·급매·인하), 390px 2~3줄 카드/640px+ 비교 표, 표본 3건 미만 `—` + 사유 표기, UTF-8 BOM 12컬럼 CSV 내보내기 |
| **즐겨찾기 & 서버리스 알림** | `/watchlist`, `/alerts` | 목표가 인라인 편집, 달성률 바, 4종 알림 조건, 정적 모드 `watch_targets.json` → `alerts.json` 자동 조건 충족 기록 |
| **대출 · 예산 · 손익분기 계산기** | `/simulator`, `/calculator`, `/hold-vs-buy` | 2026-07-01 규제(기흥 등 투기과열 LTV 40%/유주택 0%) · 시가별 대출한도 캡(6/4/2억) · 수도권 스트레스 DSR(+3.0%p) 반영, 3단계 예산 역산, **매수 vs 월세 손익분기(금리×기간 민감도)** |
| **매물(호실) 트래커** | `/deals` | 후보 동·호·층·향·호가·중개사·메모, 5종 체크리스트(등기부등본/전입세대/임대차/일조/하자) 진행률, 호가 변동 스파크라인, 층별 평균 대비 자동 비교, JSON 백업 통합 |
| **뉴스 감성 분석** | `/news` | 네이버·구글 RSS 자동 수집, 교통·개발·학군·규제 키워드 기반 호재/악재/중립 분류 및 영향도(`impact 4+`) 산출 |
| **단지 나란히 비교** | `/side-compare` | 최대 3개 단지·평형 시세·등락률·예측가·투자 점수·대출 시뮬레이션 1:1 비교 (모바일 첫 열 고정) |
| **구별 비교 & 36개월 거래량 히트맵** | `/compare` | 성남·용인 구별 평당가, 3개월/1년 등락률, 거래량 증감, 규제 유형 비교 + **6구 × 36개월(216셀) 거래량 히트맵** |
| **데이터 수집 현황** | `/analysis` | 구별 36개월(3년) 백필 진행률, 해제·직거래 집계 및 예측 가능 단지(12건+) 통계 |
| **3단계 온보딩 · 기기 동기화** | `내 정보` 모달 | 억/만원 토글·부부합산·금리 슬라이더 3단계 재무 프로필 위저드 + JSON 복사/다운로드/복원(`profile`+`watchlist`+`deals`) |
| **사용 매뉴얼** | `/manual` | 사용 가이드, 36개월 예측 신뢰도 안내, 원클릭 텔레그램 연동 테스트 |

---

## 기술 스택

- **Backend**: Python 3.11+ · FastAPI · SQLAlchemy · SQLite · APScheduler · Prophet · httpx · xmltodict
- **Frontend**: React 18 · Vite 6 · React Router 6 · Tailwind CSS 3 · Recharts

---

## 빠른 시작 (로컬 실행)

### 1. 저장소 클론 및 환경변수 설정

```bash
git clone https://github.com/hyosungkwon/sweethome.git
cd sweethome
copy backend\.env.example backend\.env
```

`backend/.env`를 열어 공공데이터포털에서 발급받은 `MOLIT_API_KEY`를 입력합니다. (텔레그램 알림을 쓰지 않는다면 `TELEGRAM_*` 항목은 비워두어도 됩니다.)

### 2. 원클릭 실행 (Windows)

```bat
start.bat
```

자동으로 Python 가상환경(`backend/venv`) 생성, 패키지 설치, 프론트엔드 의존성 설치 후 서버를 실행하고 브라우저를 엽니다.

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8001`
- Swagger API Docs: `http://localhost:8001/docs`

### 3. 수동 실행 (macOS / Linux / Windows)

```bash
# Backend
cd backend
python -m venv venv
# Windows: venv\Scripts\activate  |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8001 --reload

# Frontend (새 터미널)
cd frontend
npm install
npm run dev
```

### 4. 36개월(3년) 실거래가 초기 백필 (권장)

```bash
cd backend
python scripts/backfill_collect.py --months 36
```

중단해도 이미 수집된 `(구 코드, 월)` 조합은 자동 스킵되며, Rate Limit(429) 발생 시 자동 재시도합니다.

---

## 자동 실행 스케줄

### GitHub Actions 자동 스냅샷 갱신 (서버리스 · 모바일 라이브)
- **매일 07:00 KST (`.github/workflows/update-snapshot.yml`)**: 기존 JSON 스냅샷을 복원한 뒤 6개 구(용인 처인구 자동 백필 포함) 실거래 증분 수집 + RSS 뉴스 수집 → `frontend/public/data/*.json` 갱신 → GitHub Pages 자동 재배포
- **스케줄 실행 확인(2026-12-06)**: `--event schedule` 연속 4회 성공(`47205376598` · `47320268837` · `47472501504` · 최근 `47600758799`, 스냅샷 커밋 `a8b9bdc` → Pages `deploy.yml` `47601295861` 연쇄 배포 확인)
- 저장소 `Settings → Secrets and variables → Actions`에 `MOLIT_API_KEY` 시크릿을 등록하면 실거래가가 매일 자동 갱신됩니다. (미등록 시에도 RSS 뉴스는 자동 갱신)

### 로컬 백엔드 스케줄 (로컬 서버 가동 시)

| 주기 | 작업 | 설명 |
|---|---|---|
| 매일 06:00 | 실거래가 수집 | 등록된 법정동 최신 실거래가 갱신 + 관심 단지 알림 체크 |
| 매일 07:00 | 뉴스 수집 | 네이버·구글 RSS 수집 및 영향도 4+ 뉴스 텔레그램 알림 |
| 매주 일 02:00 | AI 예측 배치 | 관심 단지 및 거래 12건+ 평형 Prophet 일괄 예측 |
| 매주 월 08:00 | 주간 리포트 | 관심 단지 TOP 3 · 목표가 근접 · 주간 호재 뉴스 텔레그램 발송 |

---

## 프로젝트 구조

```text
sweethome/
├── start.bat                  # Windows 원클릭 실행 스크립트
├── README.md                  # 프로젝트 소개 및 실행 가이드
├── ROADMAP.md                 # 마스터 기획서 · 버그 수정 및 고도화 계획
├── AGENTS.md                  # AI 에이전트 공통 작업 규칙
├── GEMINI.md                  # Gemini / Antigravity 작업 지침
├── backend/
│   ├── main.py                # FastAPI 앱 · 시드 · APScheduler
│   ├── database.py            # SQLite 연결
│   ├── models.py              # SQLAlchemy ORM 모델
│   ├── schemas.py             # Pydantic 스키마
│   ├── .env.example           # 환경변수 템플릿
│   ├── routers/               # API 엔드포인트 (11개 라우터)
│   ├── services/              # 국토부 API · Prophet · 뉴스 · 점수 · 대출 · 텔레그램
│   └── scripts/               # 36개월(3년) 백필 · 스냅샷 갱신 스크립트
└── frontend/
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx            # 레이아웃 · 사이드바 · 라우팅
        ├── api/client.js      # 백엔드 API 클라이언트
        ├── context/           # 개인 재무 프로필 컨텍스트
        ├── components/        # 모달 · 지역 선택기 · 단지 카드
        └── pages/             # 12개 화면 페이지
```

---

## 변경 이력

- **v1.27.0** (서울 선행 · 기흥구 거래절벽 · 전세 하방 · 관망 신호):
  - **통합 지표(`backend/services/market_pulse.py`, `frontend/public/data/market_pulse.json`)**: 세 신호를 매일 07:00 스냅샷에서 계산해 `market_pulse.json`(schema 1)으로 내보냅니다. ① 서울 선행 — 서울 핵심 6개 구 최근 3개월 거래량·평당가 변화(1순위: `seoul_leading.json` 실거래 집계, 2순위: 서울·강남권 기사 21일 방향), ② 기흥구 거래절벽 — 구별 비교와 동일 구간(d3~오늘 / d6~d3)의 거래량 증감률과 평당·84㎡ 중위 변화로 `거래절벽/급감/둔화/보합/활발` 판정, ③ 전세 하방 — 전월세 실거래가 있으면 전세 보증금 중위·전세가율, 없으면 전세·월세 기사 방향. 판단은 거래량·가격·서울 방향을 가중해 `관망(급매 대기)/관망/혼조/매수 검토`로 내리고 `config/market_pulse.json`의 목표가(9.2억)·기한(2026-12-26)으로 D-day 문구를 만듭니다. 데이터·키가 없어도 예외 없이 `available:false`로 폴백.
  - **서울 실거래 집계(`backend/scripts/collect_seoul_leading.py`, `update_snapshot.py`)**: 국토부 아파트매매 API로 강남·서초·송파·마포·용산·성동 6개 구의 최근 6개월을 조회해 구 단위 집계만 `seoul_leading.json`에 남깁니다(단지·거래는 DB 미적재). **6개 구를 한 번에 받으면 API 응답 지연으로 07:00 잡이 40분 넘게 걸려(2026-12-17 실측), 오래된 구부터 하루 2개씩 회전**합니다(`--seoul-max-districts`, 3일이면 6개 구 완성). 한 달이라도 실패하면 그 구의 이번 값은 버리고(부분 집계 금지) 기존 값을 유지하며, 호출당 15초 제한·재시도·연속 실패 시 중단으로 잡 시간을 묶습니다. 집계 구가 3개 미만이면 서울 신호는 뉴스 방향으로 대체합니다. `--seoul-months 0`으로 끄고, `MOLIT_API_KEY`가 없으면 파일을 쓰지 않습니다.
  - **뉴스 수집 확장(`services/news_analyzer.py`, `news_collector.py`)**: `강남3구·강남·서초·송파·마포·용산·성동·마용성·한강벨트·서울 아파트/집값/부동산`을 지역 토큰으로 추가(기존 성남·용인 표기가 우선)하고 수집 키워드에 `서울 아파트값·서울 전세·마용성 아파트`를 더했습니다. `서울경제` 같은 언론사 이름이 서울로 오인되지 않도록 구체 문구만 등록.
  - **대시보드 카드(`components/MarketPulseCard.jsx`, `api/marketPulse.js`, `Dashboard.jsx`)**: 요약 바 아래에 「🧭 서울 선행 · 기흥구 거래절벽 · 관망 신호」 카드 — 세 신호 1열(모바일)/3열(sm+), 기흥구 최근 6개월 막대, 관망 판단·D-day, 출처·기준일, `구별 비교 →`. 스냅샷이 없으면 카드를 그리지 않습니다.
  - **`meta.json` 요약(`market_pulse` 키)**: `level·headline·action·as_of·summary_lines`를 함께 남겨 07:20 NAS 브리핑과 외부 소비자가 같은 문장을 쓸 수 있게 했습니다.
  - **시장 신호 보정(v1.27.1)**: 서울 가격 변화는 **전용 60~85㎡ 동일 평형** 표본으로 계산하고(표본 20건 미만이면 전체 평형), 3개월에 ±20%를 넘는 값은 평형 믹스 이상치로 보고 가격·판단에서 뺍니다(2026-12-17 서초 -33.7% 사례).
  - **테스트(`backend/tests/test_market_pulse.py`)**: 거래절벽 판정·표본 부족·해제 제외, 서울 집계 우선/뉴스 폴백, 부분 수집 구 제외·3개 구 미만 가드, 전세 실거래·뉴스 폴백, D-day 문구·기한 경과, 빈 DB 폴백 — 18건 추가(총 165 passed).

- **v1.26.1** (안드로이드 뒤로가기 네비게이션 가드):
  - **히스토리 가드 & 단일 `popstate` 훅 (`frontend/src/hooks/useBackGuard.js`, `App.jsx`, 모달 6종)**: 앱 진입 시 가드 엔트리 1회 적재, 모달·바텀시트(`ProfileModal`·`MobileMoreSheet`·`ComplexDetailModal`·`WatchlistModal`·`ScoreInfoModal`·`CandidatePickerModal`) 열림 시 히스토리 1겹 적재로 뒤로가기 우선순위 `(1) 열린 모달 닫기 → (2) 하위 라우트/딥링크에서 홈 복귀 → (3) 홈 초기 상태에서 "한 번 더 누르면 나갑니다" 2초 토스트 후 재입력 시 이탈`을 구현했습니다. 250ms 디바운스·StrictMode/새로고침 중복 push 방지·`HashRouter`/`BrowserRouter` 공용 지원·하단 탭바 비가림 토스트(`pointer-events-none`) 적용.

- **v1.26.0** (수집 배치 구 단위 최적화 · P1/P2 보강):
  - **수집 배치 172회 → 12회 (`backend/services/molit.py`)**: 국토부 API가 시군구 단위 응답을 주는데도 동마다 호출해 같은 응답을 86개 동만큼(월 2개월 기준 172회) 다시 받던 것을 구 단위 1회(6개 구 × 2개월 = 12회)로 줄였습니다. 응답 항목의 `sggCd`+`umdCd`로 동별 저장하고, `CollectLog`는 기존처럼 동(법정동코드 10자리) 단위로 건수를 나눠 남깁니다(리 코드는 소속 읍면으로 집계). 한글 필드(구형) 응답만 동별 호출로 폴백. 회귀 테스트 6건(`test_collect_batch.py`).
  - **서비스워커 캐시 버스팅 (`frontend/public/sw.js`, `vite.config.js`, `main.jsx`)**: 캐시 이름에 빌드 식별자를 넣고(`stamp-service-worker` 플러그인이 `dist/sw.js`의 `__SW_BUILD__`를 커밋 해시/빌드 시각으로 치환), `sw.js` 등록은 `updateViaCache:'none'` + 새 워커 활성화 시 1회 새로고침 — 배포 후 옛 JS가 남는 시간을 줄였습니다.
  - **비교 카드 평형·거래일·표본 병기 (`/side-compare`, `routers/compare.py`, `api/staticClient.js`)**: 현재가 아래에 마지막 거래일·경과일(45일 초과 시 '최근 거래 아님'), 전용면적 ㎡·평(평형이 다르면 ⚠️), 표본(3개월/전체) 행을 추가했습니다. 응답에 `latest_deal_date`·`days_since_deal`·`sample_counts` 필드 추가, 회귀 테스트 3건(`test_compare_fields.py`).
  - **데이터 출처 표기 통일 (`components/DataSourceNote.jsx`, `utils/dataSource.js`)**: 데이터셋별 `출처 · 기준 · 다음 갱신 · 신고 지연`을 한 줄 형식으로 통일해 대시보드·수집현황·단지 상세(호가·전월세)에 적용, 기준일 경과에 따라 회색/노랑/빨강으로 구분.
  - **예측 카드 표본 표시 (`ComplexDetail.jsx`)**: 예측 문구에서 표본 거래 건수·개월을 뽑아 `표본 128건 · 36개월`로 상시 표시.
  - **모바일 가로 스크롤 힌트 (`index.css` `.h-scroll-hint`)**: 비교·구별 비교·총비용·손익분기·단지 상세 거래 표에 오른쪽 페이드 마스크 적용(640px 이상 해제).

- **v1.25.0** (작업 10-B — 호가 변동 이력 + 알리미 고도화):
  - **이력 & 감지 (`collect_listings.py`, `collect_listings_playwright.py`)**: `frontend/public/data/listings_history.json`(schema 1) 신설 — `listings_index.json`을 쓴 직후 같은 실행에서 as_of별 24단지 매매·전세·월세 요약·급매 수·호가 전세가율을 append(같은 as_of 덮어쓰기, 최근 60일 유지, 값 없으면 `null`, 실패 시 수집 결과 유지 + 경고 1줄). 기존 `first_seen`/`last_seen`/`status`/`days_on_market`만으로 `relisting`(14일 이내 소멸 후 재등장) 판정, 알림 항목에 `relisting`·`days_on_market`·`jeonse_ratio_pct`/`_prev_pct`/`_delta_pct` 추가(기존 키 유지). 과거 호가 추정 채우기 없음.
  - **알림 문구 (`notify_alerts.py`)**: `LISTING_PRICE_CUT` 줄에 `▼1,500만 (-1.4%) · 재등장 · 등록 12일`(값 없는 조각 생략), 전세 요약 줄에 `전세가율 60.9% (전주 58.2%, +2.7%p)`(직전 점 없으면 괄호 생략). 새 알림 유형·토픽 없음, `listing_id + 가격` 중복 방지 유지.
  - **대시보드 `#listing-changes-card` (`Dashboard.jsx`, `utils/listingChanges.js`, `api/listings.js`)**: 최근 7일 신규/인하/소멸/재등장 4칸, 가장 큰 인하 3건, 관심 단지 전세가율 14일 SVG 스파크라인(외부 라이브러리 없음), `스크리너에서 보기 →` 링크. 390px 넘침 0·44px 터치.
  - **테스트 (`backend/tests/test_listings_history.py`)**: append/덮어쓰기/60일 절단, 월세 0건 `null`, 재등장 14일 경계(10일 True·20일 False), 전세가율 변화 `null`/+3.0, 알림 조각 3케이스 — 총 8건.

- **v1.24.0** (작업 10-A — 기흥구 24단지 통합 스크리너 `/#/screener`):
  - **순수 데이터 변환 모듈 (`frontend/src/utils/screenerRows.js`)**: `listings_index.json` 단일 입력을 변환하는 `buildScreenerRows`·`sortRows`(6종)·`filterRows`(5종)·`toCsv`(UTF-8 BOM, 12컬럼) 순수 함수 구현. 전세/월세/실거래 표본 3건 미만은 0으로 채우지 않고 `null` + 사유 문구(`전세 호가 표본 부족(N건)`·`월세 호가 없음`·`실거래 3건 미만`), `gap_asking_manwon`·`jeonse_ratio_asking_pct` JSON 단일 소스 우선, 월세 수익률은 보증금 제외 연환산(`median_monthly_rent×12/median_asking×100`, 월세 3건 이상) 기준 적용.
  - **스크리너 화면 & 진입 링크 (`frontend/src/pages/Screener.jsx`, `App.jsx`, `Dashboard.jsx`, `Explorer.jsx`)**: 상단 요약 3칸(24단지·전세가율 중위·갭 중위), 44px 터치 정렬 6종·필터 5종, 390px 2~3줄 카드형 / 640px 이상 비교 표(sticky 미사용), 정적 `watchlist` 연동 즐겨찾기 별(호출 실패 시 `watch:true` 6단지 폴백·별 숨김), 클릭 시 `#/complex/<id>` 이동, 브라우저 CSV 내보내기 및 빈 상태 문구 구현. 하단 탭(`NAV_ITEMS`)은 5개 그대로 유지하고 대시보드 `#district-jeonse-board` 헤더(`24단지 표로 보기 →`)와 지역탐색 지역 카드 하단(`단지 표로 보기 →`)에 진입 링크 추가.
  - **계약 테스트 & 검증 (`backend/tests/test_listings_screener_contract.py`)**: 24단지 필수 키·표본 부족 `null` 계약·전세가율/갭 재계산 일치(±1만원, 표본 충족 단지 7곳)·`as_of` 날짜 형식·`watch` bool·월세 입력값 검증 5건 추가.

- **v1.23.0** (작업 9 완료 9-1~9-7 — 네이버 매매·전세·월세 호가 동시 수집 · 기흥구 18단지 확장(총 24단지) · `list_<lawd>_rent.json`/`list_<lawd>_b.json` 분할 · 텔레그램 전세 요약 · `RentBoard` & `#district-jeonse-board` · PC 러너 `PT20M` 재등록):
  - **9-1 · 9-2 데이터 계약 & 동시 수집 파이프라인 (`config/listing_sources.json`, `backend/scripts/collect_listings.py`, `collect_listings_playwright.py`)**: `config/listing_sources.json` 스키마 v2(`trade_types` A1/B1/B2 · `request_policy` 연속 3단지 차단 중단 · `watch`/`pages`) 도입. Playwright 단일 세션에서 매매(A1) 진입 후 전세(B1)·월세(B2)를 순차 수집하고(401/403 시 해당 유형만 1회 재진입, 429/캡차 우회 금지), 매매(`asking_price`, `list_<lawd>.json`/`list_<lawd>_b.json`)와 전월세(`deposit`+`monthly_rent`, `list_<lawd>_rent.json`)를 별도 파일·필드로 완전 분리했습니다. 표본 3건 미만 시 `jeonse_ratio_asking_pct`/`gap_asking_manwon`은 `null`(추정 금지), 삭제 후 재등록 매물의 `listing_id` 중복 방지 및 `enabled:false` 단지 실패 집계 제외를 반영했습니다.
  - **9-3 텔레그램 전세 요약 1줄 (`backend/scripts/notify_alerts.py`)**: 기존 매물 알림 첫 줄 아래에 단지별 전세 호가·`전세가율(호가)`·`갭(호가)` 요약(최대 3단지 + `외 N단지`, 표본 3건 미만 시 `전세 호가 표본 부족(N건)`, `meta.total_rents == 0`이면 `(호가 기준)` 유지)을 추가했습니다(신규 알림 유형 미추가).
  - **9-4 웹 UI (`frontend/src/api/listings.js`, `frontend/src/pages/ComplexDetail.jsx`, `frontend/src/pages/Dashboard.jsx`)**: `listings_index.json`의 `listings_file`/`rent_listings_file` 계약 연동, 단지 상세 `ListingBoard` 아래 `RentBoard`(전세/월세 토글·4스탯·호가 기준 각주·390px 2줄 카드형·실거래 전세 카드와 완전 분리) 신설, 대시보드 `#district-jeonse-board`(전세가율 낮은 순 · 24단지 기본 8행 + 더 보기 · `listings_index.json` 단일 로드) 추가.
  - **9-5 기흥구 확장 18단지 선정·검증 매핑 (`backend/scripts/select_expansion_complexes.py`, `config/listing_expansion_candidates.json`, `config/listing_sources.json`)**: 최근 12개월 완료 거래(해제·직거래·기존 6단지 제외) 84㎡ 거래량 상위 20개 후보를 추출해 도로명주소·준공연도·세대수·전용면적 대조로 **18단지**를 `enabled:true`(`watch:false`)로 검증 매핑하고, 네이버 검색 미확인 2건(`79` 금화마을4단지주공그린빌 · `45` 휴먼시아물푸레마을3단지)은 자동 매칭 금지 원칙에 따라 `enabled:false`로 보류했습니다. 첫 전체 실수집 **24/24(확장 18/18) 성공 · 실패 0건 · 112요청(≤160) · `partial=false`**(`list_41463.json` 139.3KB · `list_41463_b.json` 170.9KB · `list_41463_rent.json` 44.2KB · `listings_index.json` 27.6KB) 및 2회차 `--dry-run` `prev_*` 채워짐을 확인했습니다.
  - **9-6 PC 러너·스케줄러 (`scripts/run_listings_pc.ps1`, `scripts/register_listings_task.ps1`)**: `--trade-types sale,jeonse,monthly --sync-meta`·신규 3개 JSON 선택 스테이징·실패 시에도 `logs/listings_pc.log`에 전월세 유형별 성공/실패 1줄 요약을 기록하도록 보강하고, `SweetHome_Daily_Listings_0705` 작업의 `ExecutionTimeLimit`을 `PT20M`으로 상향해 재등록했습니다.
  - **9-7 테스트·검증 (`backend/tests/test_listings_rent.py`)**: 전월세 파싱·병합·월세 인하·표본 부족·부분 실패 격리·3연속 차단 중단·250KB 상한·텔레그램 요약·재등록 중복 방지·확장 후보 선정·요청 예산 계약 등 18건 포함 `pytest` **84건 전건 통과**, `npm run build` 성공, `npx impeccable detect`(정적 + 390×844 `/`·`/#/complex/1040`·`/#/complex/84` + 1280×800 `/`) **5대상 전건 exit 0** · 390px 넘침 0px 확인.

- **v1.22.0** (작업 8 — `npx impeccable detect` 기반 UI 품질·접근성 · 모바일 표·차트 가독성 전면 개선):
  - **정적·브라우저 스캔 전 라우트 primary 0건 달성 (`index.css`, `App.jsx`, `Dashboard.jsx`, `ComplexDetail.jsx`, `Analysis.jsx`, `Simulator.jsx`, `CompareCost.jsx`, `Explorer.jsx`, `LivingCheckCard.jsx`, `ComplexCard.jsx`)**: `npx impeccable detect` 기준선(`frontend/src/` 3건 · 390px 5개 라우트 총 165건 · 1280px `/` 50건)의 `gray-on-color`·`low-contrast`·`undersized-ui-text`·`tiny-text`·`side-tab`·`nested-cards` 위반을 예외 추가 없이 전건 **0건(exit 0)**으로 해소했습니다.
  - **모바일 호가표·차트·터치 타깃 최적화**: 390px에서 가로 넘침 0px 유지, 호가표 2줄 카드형 + `tabular-nums`·`whitespace-nowrap` 및 정렬(`호가순`/`갭순`) 토글 추가, Recharts X/Y축 틱 11px·`#9ca3af`·`minTickGap={28}`·높이 260px·범례 줄깨짐 방지, 필터칩·정렬·탭바 44px 터치 타깃, 매물 로딩/오류/미수집/오래됨 상태 문구 구분. 계산식(`simulator.py`/`regionRules.js`)은 변경하지 않았습니다.

- **v1.21.3** (작업 7 — 24시간 PC 07:05 호가 스케줄러 수정·등록 · Actions 스케줄 지연 표기 · KST 시각 정합):
  - **PC 호가 수집 러너 PowerShell 5.1 오류 수정 & 재시도 보강 (`scripts/run_listings_pc.ps1`, `scripts/register_listings_task.ps1`)**: Windows PowerShell 5.1에서 `$ErrorActionPreference = "Stop"`과 `git pull/push ... 2>&1` 조합 시 git의 정상 stderr 출력(`From https://...`)이 `NativeCommandError`로 스크립트를 즉시 중단시키던 치명 버그를 `Invoke-Native` 헬퍼로 수정했습니다. 24시간 메인 PC에 `SweetHome_Daily_Listings_0705`(매일 07:05, `WakeToRun=True`, 실패 시 15분 뒤 1회 재시도 `-RestartCount 1 -RestartInterval 15m`)를 등록하고 실수집·푸시 1회를 완료했습니다.
  - **07:00 스케줄 지연 정직 표기 & KST 정합 (`Dashboard.jsx`, `marketAnalytics.js`, `staticClient.js`, `notify_alerts.py`, `export_static.py`, `collect_listings.py`, `.github/workflows/update-snapshot.yml`)**: `meta.json`의 `exported_at`과 예정 시각(07:00) 차이가 60분을 초과하면 대시보드 상단 신선도 줄에 `예정 07:00 → 실제 HH:MM (지연)` 배지를 자동 표시(07:00~08:00 범위는 자동 미표시)하고, 텔레그램 알림 첫 줄에 `[웹·07:00] 생성 HH:MM`을 1회만 표시합니다. `export_static.py`·`collect_listings.py`·`update-snapshot.yml`에 KST(`Asia/Seoul`) 기준 시각을 명시해 GitHub Actions UTC 기록으로 인한 9시간 오차를 제거했습니다.

- **v1.21.2** (버그 수정 — 매물 층 구간 표기(`저/37층`·`중/38층`·`고/46층`)를 총층으로 오인):
  - **층수 파서 (`backend/scripts/collect_listings.py`)**: 네이버 `해당층/총층`이 `저/37층`·`중(13~24층) / 37층`·`고/38층`처럼 층 구간으로 올 때 뒤 숫자(총층)를 `floor`로 저장해 단지 상세·텔레그램에 `102동 37층`이 뜨던 오류를 수정했습니다. 구간 표기는 `floor: null` + `floor_label: "저층"/"중층"/"고층"`로 저장하고, `8/37층`·`37/37층` 같은 실제 층 표기는 기존처럼 `floor` 숫자로 구분합니다. 괄호 안 구간 안내 숫자(`저(1~12층)`)도 층으로 오인하지 않습니다.
  - **표시·알림 (`backend/services/listing_analysis.py`, `backend/scripts/notify_alerts.py`, `frontend/src/pages/ComplexDetail.jsx`)**: 매물 문장·텔레그램 본문·단지 상세 표/모바일에 `102동 저층`처럼 구간명을 표시하고 `null층`/총층 오표기가 나오지 않게 했습니다. 동일 호실 묶기·중복 방지 키도 `floor_label`을 포함해 저층·중층 매물이 한 줄로 합쳐지지 않습니다.
  - **오늘 데이터 정정 (`backend/scripts/repair_listing_floor_labels.py`, `docs/floor-label-repairs-2026-12-07.json`)**: 이미 저장된 2026-12-07 스냅샷에서 구간 표기였던 매물 40건(기흥역더퍼스트푸르지오 14·파크푸르지오 3·롯데캐슬 레이시티 18·더샵 5)의 `floor`를 각 매물 네이버 페이지에서 확인한 구간으로 정정하고 문장·알림 10건을 다시 생성했습니다.
  - **검증**: `pytest backend/tests/test_listings.py` 34건 통과 · `npm run build` 성공

- **v1.21.1** (버그 수정 — 대시보드 `listingsIndex is not defined` 로 화면 표시 불가):
  - **대시보드 기흥 6단지 호가 보드 오류 (`frontend/src/pages/Dashboard.jsx`)**: v1.21.0에서 추가한 호가 보드가 상태 변수 `listingIndex`(`useState`)를 `listingsIndex`로 잘못 참조해, 대시보드 진입 즉시 `ReferenceError: listingsIndex is not defined`로 "화면을 표시할 수 없습니다" 오류 화면이 떴습니다. 참조 6곳을 실제 상태명 `listingIndex`로 정정(보드·기존 `ComplexDetailModal` `listing` prop 모두 동일 상태 사용)
  - **점검**: 프론트 `src/` 전체를 ESLint `no-undef`(espree·JSX)로 검사해 **미정의 식별자 0건**, `npm run build` 통과 확인

- **v1.21.0** (작업 6-3 텔레그램 실발송 완료 · 대시보드 기흥 6단지 호가 보드 · 단지 상세 동일 호실 묶기 & `stale` 경고):
  - **작업 6-3 실발송 1통 검증 완료 (2026-12-07 00:57 KST)**: 로컬 PC `backend/.env` 연동 후 `notify_alerts.py`로 `[웹·07:00]` 매물 급매 1통 실발송 성공(15건 기록 · 동일 호실 중복 묶기 후 고유 급매 4건 표시) 및 2회차 실행 중복 발송 0건(`state/alert_sent.json` 7일 보관) 확인
  - **대시보드 기흥역세권 6단지 현재 호가(84㎡) 보드 (`Dashboard.jsx`)**: 대시보드에서 추가 네트워크 요청 없이 `listings_index.json`만으로 6개 단지의 최저 호가·실거래 3개월 중위 대비 갭·급매 수·신규/인하 변동을 갭 오름차순으로 한눈에 비교하고 탭 즉시 상세 모달 열기
  - **단지 상세 호가표 UX 고도화 (`ComplexDetail.jsx`, `api/listings.js`)**: 다중 중개사가 중복 등록한 동일 `(동·층·전용·호가)` 매물을 1행으로 합치고 중개사 수를 표시하는 **동일 호실 묶기 토글(기본 ON)** 추가, `stale: true` 시 **"⚠️ 오래된 데이터"** 경고 배지 및 사유 표시, `naver_land_browser` 출처 라벨(`네이버 부동산 매물 (PC 브라우저)`) 보강

- **v1.20.1** (작업 6 운영 리허설 완료 · 매물 알림 지연 0분 연동 · 스케줄러 `WakeToRun` 보강):
  - **작업 6-3 — 매물 알림 지연 0분(선택지 ①) & 호실 중복 묶기 (`collect_listings.py`, `collect_listings_playwright.py`, `export_static.py`, `notify_alerts.py`, `run_listings_pc.ps1`)**: `build_listing_alerts`·`sync_listing_alerts` 단일 정본을 분리해 PC Playwright 수집 직후 `alerts.json`에 `LISTING_BARGAIN`/`LISTING_PRICE_CUT`을 즉시 반영하고, `run_listings_pc.ps1` 푸시 직후 `notify_alerts.py`를 호출해 **24시간 지연 → 지연 0분**으로 단축(`backend/.env` 자동 로드, 미설정 시 안전 생략). 텔레그램 본문에서 동일 `(단지, 동, 층, 호가)` 다중 중개사 중복 매물을 1줄로 묶어 5건 상한 슬롯에 고유 급매 호실만 표시하도록 개선
  - **작업 6-1 · 6-2 — 스케줄러 `WakeToRun` 보강 및 부분 실패 리허설 (`register_listings_task.ps1`)**: `SweetHome_Daily_Listings_0705`에 `WakeToRun=True` · `RunOnlyIfNetworkAvailable=True` · `StartWhenAvailable=True` 적용(Git Credential Manager 호환을 위해 상시 로그인 PC 기본값 `Interactive` 유지, 필요 시 `-LogonType S4U` 지원). 전체 6단지 2회차 `-DryRun -NoPush`(`prev_*` 채워짐·`new_count=0`) 및 1단지 오매핑 부분 실패 리허설(exit 0 · 실패 1단지만 `stale:true` + `stale_reason` · 나머지 5단지 정상 갱신 · `days_on_market=1`) 실측 통과

- **v1.20.0** (로컬 PC Playwright 네이버 호가 자동 수집 파이프라인 · Windows 07:05 스케줄러 연동):
  - **Playwright(Chromium) 호가 수집기 (`backend/scripts/collect_listings_playwright.py`, `collect_listings.py`)**: 24시간 운영 Windows PC에서 실제 Chromium 브라우저 세션(로그인 쿠키 미사용, CAPTCHA/429 감지 시 우회 없이 즉시 중단)으로 기흥역세권 6단지 84㎡ 네이버 호가를 수집·정규화해 `list_41463.json`·`listings_index.json`·`meta.json`을 갱신(`buildingName` 동 파싱·8자리 `articleConfirmYmd` 파싱 보강, 당일 수집분 `stale=False` 보호)
  - **자동 실행·푸시 & Windows 작업 스케줄러 (`scripts/run_listings_pc.ps1`, `scripts/register_listings_task.ps1`)**: 매일 아침 **07:05 KST**(`SweetHome_Daily_Listings_0705`) 자동 `git pull --rebase` → Playwright 6단지 수집 → 매물 스냅샷 3개 파일만 선택 커밋·푸시
  - **실수집 확인(2026-12-07)**: 기흥역세권 6단지 전부 성공(실패 0건 · 429 0건 · `1040`: 20건 최저 9.70억 / `17`: 20건 최저 11.20억 / `33`: 7건 최저 10.40억 / `37`: 18건 최저 9.80억 / `96`: 9건 최저 11.00억 / `36`: 10건 최저 13.00억 · 급매 15건)

- **v1.19.0** (작업 1~4 + 작업 5 워크플로 완료 — 텔레그램 중복 정리 · n8n v2 · 전월세 B-1 정본 통합 · 스케줄 검증 · 워크플로 관측성):
  - **작업 1 — 텔레그램 알림 중복 정리 (`watch_targets.json`, `n8n/sweethome-alert-v2.json`, `n8n/README.md`, `notify_alerts.py`)**: NAS 기존 감시 단지(`7` 기흥역롯데캐슬스카이 · `96` 기흥역더샵)를 `watch_targets.json` 단일 소스로 통합(`1040` 목표가 9.5억은 소유자 확정 전 `TODO(owner)` 메모 유지), NAS n8n v2 워크플로(목표가 판정 제거 · 신규 실거래 신고만 `[NAS·07:15]` 태그로 발송 · `watch_targets.json` HTTP 동적 로드 · 환경변수 참조로 시크릿 미포함) 버전 관리, 웹 발송 메시지 `[웹·07:00]` 출처 태그 추가
  - **작업 2 — 전월세·갭 계산 B-1 정본 통합 (`molit_rent.py`, `routers/prices.py`, `marketAnalytics.js`, `staticClient.js`, `ComplexDetail.jsx`, `collect_rent.py`)**: `갭 = 매매 3개월 중위가 − 전세 3개월 중위가`로 백엔드·프론트 통일, 중복 취득세/중개보수 공식을 제거하고 B-1 정본(`calc_acquisition_tax` + `calc_brokerage_fee`, 9.7억 기준 3,929만 원 Python/JS 1:1 패리티) 직접 위임, 전월세 수집 기간 6개월 미만 시 전세가율·갭 미표시(추정 금지) 가드 및 403 중단 `$GITHUB_STEP_SUMMARY` 기록 + 단위 테스트 추가
  - **작업 3 — 07:00 스케줄 실행 확인**: `update-snapshot.yml` `--event schedule` 4회 연속 성공(`47205376598`, `47320268837`, `47472501504`, `47600758799` → `deploy.yml` `47601295861`) 확인 및 문서 기록
  - **작업 4-3 · 작업 5(PC 전용 워크플로)**: `.github/workflows/update-snapshot.yml`에 `skip_listings` 입력 추가, `TELEGRAM_BOT_TOKEN` 미설정 시 `$GITHUB_STEP_SUMMARY`에 발송 생략 사유 명시(조용한 실패 제거), 실행 요약 표에 `등록 매물(호가)` 상태·실패 사유 행 추가

- **v1.18.1** (버그 수정 — 단지 상세 모달 `periodMonths is not defined` · 구별 비교 `fmtPrice is not defined`):
  - **단지 상세 모달 오류 (`frontend/src/api/staticClient.js`)**: `getPriceSummary()`가 `periodMonths(period)`를 호출하는데 `utils/marketAnalytics.js`에서 **import하지 않아** 정적 배포 모드에서 단지를 열면 `ReferenceError: periodMonths is not defined`가 나고 화면이 빨간 오류 모달로 덮였습니다. import 목록에 `periodMonths`를 추가해 기간 필터(`3m/6m/1y/2y/3y`)가 백엔드·`filterTxs()`와 동일하게 동작하도록 고쳤습니다
  - **구별 비교 히트맵 오류 (`frontend/src/pages/DistrictCompare.jsx`)**: 36개월 거래량 히트맵이 평균가를 `fmtPrice()`로 표시하려 했으나 이 파일에는 `fmt만()`(억/만 변환)만 정의되어 있어 `ReferenceError: fmtPrice is not defined`가 났습니다. 같은 파일의 `fmt만()`으로 정정(평균가 표기 의도 유지)
  - **점검**: 프론트 `src/` 전체를 esbuild로 파싱·AST 검사해 **미정의 식별자 0건 · 로컬 모듈 간 import/export 불일치 0건** 확인

- **v1.18.0** (작업 5 — 등록 매물(호가) 수집·실거래 대비 분석):
  - **매물 수집 파이프라인 (`backend/scripts/collect_listings.py`, `import_listings.py`, `backend/services/listing_analysis.py`, `config/listing_sources.json`)**: 기흥역세권 6단지 84㎡ 매매 매물을 네이버 부동산(비공식) → 수동 파일(`listings_manual.json`) 순으로 수집·정규화, 어제 스냅샷과 비교해 `신규/하락/상승/유지/삭제`·`prev_asking_price`·`days_on_market` 계산, `listings_index.json`·`list_<lawd>.json` 생성. 수집이 막히면 `available:false`(이전 데이터는 `stale:true` 유지)로 내보내 **빌드·배포는 실패시키지 않는다**
  - **호가 vs 실거래 분석 의견 (5-3 결정적 템플릿)**: 실거래 3개월 중위(해제·직거래 제외, 84㎡대)·`next_floor_tx`(같은 층 최근 거래)와 비교해 6규칙 중 첫 문장만 생성. 표본 3건 미만이면 중위·갭·급매 판정은 `null`(추정 금지)
  - **웹 UI (`ComplexDetail.jsx`, `Dashboard.jsx`, `api/listings.js`)**: 단지 상세에 "현재 등록 매물 · 호가 변동" 4스탯 + 의견 박스 + 급매 토글 + 표(모바일 카드형), 관심단지 카드에 `신규 N · 인하 M · 🔥 급매 N` 배지(대시보드는 `listings_index.json`만 로드)
  - **텔레그램 (`notify_alerts.py`, `export_static.py`)**: `LISTING_BARGAIN`(목표가 이하·급매 신규/하락)·`LISTING_PRICE_CUT`(1,000만 원 이상 인하) 추가, 매물별 중복 방지 키(`LISTING_*:listing:{listing_id}`), 한 통 최대 5건 + "외 N건", 상태 파일이 사라져도 24시간 내 발송분은 시드해 재발송 차단
  - **07:00 파이프라인 (`update_snapshot.py`)**: 실거래 적재 뒤·`export_static` 앞에 매물 스텝(`--listings-source`, `--skip-listings`) 추가, 실패해도 계속 진행. `meta.json`에 `listings_available`·`listings_as_of`·`listings_source` 추가
  - **소결함 2건 (작업 4)**: `backend/main.py` `/` 안내 문구를 `app.version` 참조로 바꿔 버전 불일치 제거, 상태 파일 소실 시 재발송 문제 수정
  - **문서·테스트**: `docs/listings-source.md`(출처·요청 상한·수동 파일 형식·미큐레이션 상태), `backend/tests/test_listings.py` 27건(파서·병합·상태 전이·표본 부족·실패 경로·6규칙·알림 5건 상한·재발송 차단)

- **v1.17.0** (Phase 13-4 / B-3 — 07:00 스냅샷 갱신 연동 텔레그램 자동 알림 발송):
  - **텔레그램 급매·목표가 발송기 (`backend/scripts/notify_alerts.py`, `export_static.py`)**: `alerts.json`에 `tx_id`·`floor`·`discount_pct`를 추가하고, `BELOW_TARGET`·`DISCOUNT_5`·`NEW_LOW_52W` 신규 충족 건을 1통의 HTML 요약 메시지(단지·평형·가격·거래일/층·목표가/3M 중위 대비 할인율·라이브 링크)로 묶어 텔레그램 발송 (`--dry-run` / `--test` 지원)
  - **7일 중복 방지 & 워크플로 무중단 연동 (`.github/workflows/update-snapshot.yml`)**: `state/alert_sent.json`을 Actions Cache(`actions/cache/restore`·`save`)로 7일간 유지해 동일 `(tx_id, alert_type)` 중복 발송 차단, `TELEGRAM_BOT_TOKEN`·`TELEGRAM_CHAT_ID` 미설정 또는 발송 실패 시에도 워크플로 성공 유지(`continue-on-error: true`), 수동 테스트 입력(`send_test_alert`) 추가
  - **회귀 테스트 (`backend/tests/test_notify_alerts.py`)**: 메시지 포맷·2회차 중복 0건·7일 만료 정리·오류 시 상태 미기록 검증

- **v1.16.0** (Phase 13-3 / B-2 · B-4 — 매물 임장 12항목 트래커 · 실거주 체크카드 & 생활권 메모):
  - **매물(호실) 임장 트래커 확장 (`Deals.jsx`, `ProfileContext.jsx`)**: 체크리스트 5 → **12항목** 확장(근저당·전입/확정일자·세입자 만기·관리비·주차·일조/소음·누수/하자·통학로·재건축·층간소음·공용부분·입주가능일), 세입자 만기/재확인일 **7일 이내 D-day 경고 배너**, 호실 상세 필드(근저당·관리비·주차·중개사 연락처·로컬 사진 ≤1MB), 4-스탯 자동 비교 카드(층구간 평균 대비 · **같은 층 최근 5건 중위가 대비** · 전세가율/갭 · 예상 월 원리금), `deals_v2` 스키마 백업 호환
  - **실거주 체크카드 & 개인 메모 (`complex_profiles.json`, `LivingCheckCard.jsx`, `ComplexDetail.jsx`, `ComplexCompare.jsx`)**: 기흥역세권 6단지 초등 도보 통학 시간·기흥역 지하철 출퇴근(판교 28분 / 강남 53분, 출처·기준 명시, 미확인 항목 `null` 미등록) 확장, **2028년 3월 초등 입학 D-day 개월 수**, 3단계(`✅/⚠️/❌`) 체크카드 + 단지별 자유 메모/태그(`sweethome_complex_notes_v1`, 백업 포함), `/complex/:id` 하단 및 `/side-compare` 3단지 나란히 비교 연동

- **v1.15.0** (Phase 13-2 / B-1 — 후보 단지 비교표 + 총부대비용 통합 시뮬레이터):
  - **지방세법 취득세 · 공인중개사법 중개보수 정본 (`simulator.py`, `regionRules.js`, `POST /api/simulator/compare-cost`)**: 6억 이하 1% / 6~9억 2/3 구간 / 9억 초과 3%+교육세 0.3%+농특세 0.2%(3.5%) 실제 세율표 및 조정대상 2주택 중과(9.0%), 매매가 구간별 중개보수 상한요율(0.4~0.7%)+VAT 10% 백엔드·프론트 1:1 정본 구현
  - **총부대비용 통합 비교 화면 (`/compare-cost`, `CompareCost.jsx`, `App.jsx`, `ProfileContext.jsx`)**: 후보 2~3개 단지의 LTV·한도캡·최대 대출·필요 자기자본·취득세·중개보수·등기/이사·**총투입현금 및 부족분**·월 원리금(원리금균등/원금균등 · 20/30/40년)·10년 총비용 vs 월세 10년 순비용·금리×기간 손익분기 민감도·AI 12개월 예측가를 한 표에서 비교, URL 쿼리 공유 및 `내 정보` 백업 통합
  - **회귀 테스트 & CI 패리티 (`test_simulator.py`, `ci.yml`)**: 취득세 3구간 테스트 및 기흥 1040 9.7억 기준치(대출 3억 8,800만 · 필요현금 5억 8,200만 · 취득세 3,395만 · 중개보수 533.5만 · 월 원리금 210.7만) Python/JS 양쪽 고정 검증

- **v1.14.0** (Phase 13-1 / A-2 · A-3 — AI 예측 100% 커버리지 · 구별/단지별 JSON 분할 · 차트 UX & 캐시 무효화):
  - **AI 예측 100% 확대 및 옛 예측 정리 (`predictor_light.py`, `update_snapshot.py`, `export_static.py`, `update-snapshot.yml`)**: `--predict-top 0`(전체 자격 조합) 기본값 전환 → 6개 구 자격 조합 **1,387/1,387건(100%)** 전수 예측 생성, 기흥역세권 6단지·`watch_targets.json` 우선 포함을 상한과 분리, 이번 배치 대상 외 옛 예측(stale) 자동 삭제
  - **구별 예측 분할 & 단지별 실거래 분할 (`export_static.py`, `staticClient.js`, `Analysis.jsx`)**: `pred_<lawd>.json`(26~153KB) + `complex_tx/<cid>.json`(평균 2.8KB, 기흥 1040 4.3KB) 분할 출력 및 `latest.json`에 `pred_12m`·`confidence` 요약 탑재 → 단지 상세 최초 로딩 ~140KB로 대폭 축소. `meta.json.prediction_coverage` 및 `/analysis` 구별 예측 커버리지 추가, 자격 미달 단지(12건 미만)에 실제 거래 건수 안내 표시
  - **모바일 차트 UX & 캐시 무효화 (`ComplexDetail.jsx`, `staticClient.js`)**: 200건 초과 구간에서 월별 중위가 라인 + 최근 50건 개별 점 자동 축약(전체 점 전환 토글 · 툴팁 중위/최저/최고/건수), 20px 터치 타깃, `"36개월 실거래 불러오는 중..."` 로딩 표시, 5분 주기 `meta.json.exported_at` 변경 감지 시 메모리 캐시 자동 무효화

- **v1.13.2** (Phase 13-0 / A-4 — v1.13.0 코드 소결함 7건 수정 및 회귀 테스트):
  - **정적 클라이언트 안정화 (`marketAnalytics.js`, `staticClient.js`)**: `cutoffDateStr()`·`shiftDaysStr()` 순수 로컬 달력 연산으로 전환(UTC 변환 1일 밀림 제거), `fetchJson()` 실패 Promise 캐시 즉시 제거(일시 오류 영구 캐싱 방지), `filterTxs()` 기본값 `includeDirect=false`로 백엔드 정합
  - **수집 현황·관측성 정합 (`export_static.py`, `admin.py`, `update_snapshot.py`, `Analysis.jsx`, `update-snapshot.yml`)**: `molit_enabled`를 API 키 또는 최근 3일 이내 수집 이력 기준으로 판정(`data_source` 메타 추가), 36개월 백필 분모에서 당월(신고 대기) 제외(직전 35개월 완료 기준 + `current_month_pending` 배지), `zero_tx_yms` hydrate 복원, Actions `$GITHUB_STEP_SUMMARY`에 고유 거래 수·전월세·예측 커버리지·0건 월 추가
  - **회귀 테스트 (`test_export_static.py`, `ci.yml`)**: `zero_tx_yms` 왕복·당월 제외·`molit_enabled` pytest 테스트 및 `cutoffDateStr`·`filterTxs` CI JS 패리티 검증 추가

- **v1.13.1** (Phase 13-0 / A-1 — 거래 중복 적재 수정 및 스냅샷 정리):
  - **중복 판정 정규화 (`molit.py`)**: `save_transactions()`가 전용면적을 **소수 2자리 기준**(`area_key` = `round(x, 2)`, 비교 창 ±0.0055㎡)으로 판정한다 — 스냅샷 복원값(84.92)과 API 원값(84.9231), 반내림 경계(133.29 vs 133.295)를 같은 거래로 본다. 정확 일치 비교로 매 재수집마다 전 거래가 중복 INSERT되던 원인 제거. 해제 신고는 면적 정밀도가 달라도 기존 유효 행을 해제로 전환하고, 같은 응답에 정상·해제가 함께 오면 **해제 우선**(유효 행 미저장)으로 해제 거래가 되살아나지 않게 한다
  - **스냅샷 정밀도 (`export_static.py`)**: 거래·전월세 면적을 `round(x, 2)` → `round(x, 4)`로 내보내 왕복 손실 제거(표시 반올림은 프론트 `toFixed(1)`). `meta.total_transactions_unique` 추가로 행 수와 고유 거래 수를 함께 노출
  - **1회성 정리 (`scripts/dedupe_transactions.py`)**: `(단지, 계약일, 가격, 층, 면적 2자리)` 기준 중복 행을 가장 오래된 1건으로 병합(해제는 OR 병합) — 스냅샷 128,064행 → **68,392행**(유효 124,507 → 64,835 · 해제 3,557), `data` 용량 7.0MB → 4.4MB
  - **회귀 테스트 (`test_export_static.py`)**: export → hydrate → 재수집 왕복 시 신규 0건, 과거 2자리 스냅샷 재수집 0건, 해제 전환, `dedupe_transactions()` 병합, 스냅샷 중복률 0.1% 이하 검증

- **v1.13.0** (Phase 12-4 / A-7 — 경량 인덱스 `latest.json`·`search_index.json` · 에러 바운더리 · 회귀 테스트 & CI):
  - **초기 로딩 최적화 (`export_static.py`, `staticClient.js`, `Explorer.jsx`)**: `latest.json`·`search_index.json` 경량 인덱스 분리 생성 → 대시보드·관심단지·전역 검색 시 대용량 구별 `tx_*.json` 다운로드 제거 (단지 상세 진입 시에만 로드)
  - **안정성 (`ErrorBoundary.jsx`, `App.jsx`)**: 라우트별 에러 바운더리 적용으로 스냅샷 캐시 불일치/오류 시 복구 화면 제공
  - **자동화 테스트 & CI (`test_scorer.py`, `test_export_static.py`, `.github/workflows/ci.yml`)**: 백엔드 5개 테스트 스위트(`test_simulator`, `test_molit`, `test_rent`, `test_hold_vs_buy`, `test_scorer`, `test_export_static`), 프론트 JS 패리티 검증 및 `npm run build` CI 파이프라인 구축

- **v1.12.0** (Phase 12-3 / B-6 · B-7 · B-8 · 12-3-F · 12-3-G — 거래량 히트맵 · 손익분기 · 매물 트래커 · 서버리스 알림 · 3단계 온보딩):
  - **36개월 거래량 히트맵 (`district_stats.py`, `DistrictCompare.jsx`)**: 6개 구 × 36개월 = 216셀 거래량·평균가 히트맵 및 셀 탭 상세 조회
  - **매수 vs 보유(월세) 손익분기 계산기 (`/hold-vs-buy`, `POST /api/simulator/hold-vs-buy`, `HoldVsBuy.jsx`)**: 취득·중개비용 포함/제외 및 세전/세후 손익분기 집값, 금리(4.5/5.1/6.0%) × 기간(1/2/3년) 민감도 표 (`test_hold_vs_buy.py`로 기흥 9.7억 2년 10억 670만±50만 검증 통과)
  - **매물(호실) 트래커 (`/deals`, `Deals.jsx`, `ProfileContext.jsx`)**: 동·호·층·향·호가·중개사·메모·5종 체크리스트(등기부등본/전입세대/임대차/일조/하자)·상태 필터·호가 변동 스파크라인·층별 평균 자동 비교, `내 정보` JSON 백업/복원에 `deals` 통합
  - **서버리스 알림 & 3단계 온보딩 (`watch_targets.json`, `export_static.py`, `AlertLog.jsx`, `ProfileModal.jsx`)**: 정적 배포용 `alerts.json` 자동 평가, 억/만원 토글·부부합산·금리 슬라이더·기흥구 예상 최대가 피드백 3단계 프로필 위저드

- **v1.11.0** (Phase 12-3 / B-5 단지 메타 보강 · B-4 내 조건 맞춤 필터 URL DSL):
  - **기흥역세권 6단지 메타 큐레이션 (`complex_profiles.json`, `ComplexDetail.jsx`, `ComplexCard.jsx`)**: 더퍼스트푸르지오·센트럴푸르지오·파크푸르지오·롯데캐슬레이시티·더샵·힐스테이트기흥 6개 단지의 역 도보시간·노선·세대수·입주월·배정 초등학교·주차대수(출처 표기, 미확인 `null`) 및 상세/카드 태그 표시
  - **내 조건 맞춤 필터 (`Explorer.jsx`, `Dashboard.jsx`)**: URL 쿼리 DSL(`?lawd=&area=&priceMax=&ltv=auto&discountMin=&builtAfter=&walkMax=&jeonseMin=&sort=`) 양방향 동기화, 구별 LTV·한도캡·스트레스DSR 반영 최대 매수가 칩, 조건 배지·URL 공유·localStorage 조건 저장 및 대시보드 "내 조건 저장됨" 바로가기 카드

- **v1.10.0** (Phase 12-3 / B-1 — 전세가율 & 갭(매매−전세) 동시 분석):
  - **전월세 실거래 수집·모델 (`models.py::Rent`, `molit_rent.py`, `scripts/collect_rent.py`, `update_snapshot.py`)**: 국토부 `RTMSDataSvcAptRent` 페이지네이션 수집기 및 `update_snapshot.py --rent-months` 연동, `rent_<lawd>.json` 스냅샷 익스포트
  - **전세가율·갭 파생 지표 (`GET /api/prices/{id}/rent`, `ComplexDetail.jsx`)**: 최근 6개월 전세 중위가·전세가율·갭·취득세/중개보수 포함 갭 매수 필요현금·월세 환산보증금 3-스탯 카드 및 시세 차트 전세 라인 오버레이 (미수집 시 추정 없이 `전세 실거래 없음` 명시)

- **v1.9.0** (Phase 12-3 / B-2 급매 탐지 배지 · B-3 층수 구간별 시세 분리):
  - **급매 탐지 & 할인율 배지 (`market_analytics.py`, `marketAnalytics.js`, `export_static.py`, `Dashboard.jsx`, `ComplexCard.jsx`, `ComplexDetail.jsx`)**: 동일 단지·평형 직전 3개월 중위가(표본 3건+) 대비 할인율(`🔥 급매 ≥5%` / `저렴 ≥2%` / `신고가 ≤-5%`) 산출, 대시보드 최근 30일 급매 TOP 5(구별 필터) · 탐색 카드 배지 · 단지 상세 실거래 테이블 할인율 열 추가
  - **층수 구간별 시세 분리 (`GET /api/prices/{id}/floors`, `ComplexDetail.jsx`)**: 저층(1~5층) · 중층(6~15층) · 고층(16층+) · 로얄층(상위 20%) 구간별 중위/평균/최저가 및 고층 프리미엄 산출, 같은 층 최근 5건 미니 조회 테이블 제공

- **v1.8.0** (Phase 12-1 / A-1 · A-2 · A-6 — 36개월 정합 · 신선도 배지 · 경량 예측 배치 250건 · 뉴스 임계값 `4+`):
  - **경량 시세 예측 배치 (`predictor_light.py`, `update_snapshot.py`)**: 월별 중위가 선형회귀 + 12개월 계절지수 + 80% 신뢰구간 경량 예측 배치(`--predict-top 250`) 추가 → 정적 스냅샷 `predictions.json` 3건 → **250건+** 자동 생성(기흥역세권 6단지 우선 포함), `sample_watchlist` 예측 존재 단지 우선 선별
  - **36개월 정합성 & 신선도 배지 (`export_static.py`, `admin.py`, `Dashboard.jsx`, `App.jsx`, `Manual.jsx`)**: 예측 신뢰도 구간을 36개월 기준(`≥30개월 높음 / 18~29 보통 / 12~17 낮음`)으로 단일 상수화, `meta.json`에 `data_latest_deal_date`·`data_stale_days`·`data_latest_news_date` 추가 및 대시보드/헤더 신선도 배지 표시, `CollectLog.count > 0` 기준 진행률 정교화
  - **뉴스 임계값 정합 & 파이프라인 관측성 (`news_analyzer.py`, `update-snapshot.yml`)**: `NEWS_HIGHLIGHT_MIN_IMPACT = 4` 백엔드·프론트 통일, 워크플로 `backfill_months` 기본값 `36` 정정 및 `$GITHUB_STEP_SUMMARY` 실행 요약 표 자동 출력

- **v1.7.1** (A-5 페이지네이션 · A-4 해제 신고·직거래 필터링 · `predictor.py` 플랫폼 가드):
  - **국토부 API 자동 페이지네이션 (`molit.py`)**: `totalCount` 기반 `pageNo=1..min(max_pages, ceil(totalCount/1000))` 다중 페이지 순차 조회·병합 구현(월 1,000건 초과 누락 방지), `update_snapshot.py`·`backfill_collect.py` `--max-pages` 옵션 지원
  - **해제 신고·직거래 파싱 및 필터링 (`models.py`, `molit.py`, `prices.py`, `export_static.py`, `ComplexDetail.jsx`)**: `cdealType`/`cdealDay`/`dealingGbn`/`aptDong`/`jibun`/`buyerGbn` 컬럼 및 자동 마이그레이션 추가, 모든 시세·통계·예측에서 해제 건 기본 제외, 단지 상세 `직거래 포함/제외` 토글(기본 제외) 및 제외 건수 캡션 표시
  - **이식성 & 중복 제거**: `predictor.py` `C:\Temp` 우회를 `sys.platform == 'win32'` 가드로 제한, `compare.py` 대출 계산 중복을 `simulator.py` 단일 정본으로 통합

- **v1.7.0** (Phase 12-2 / A-3 — 규제·LTV 40% 정정 · 시가별 대출한도 캡 · 스트레스 DSR):
  - **규제 상수 정정 (`region_rules.py` ↔ `regionRules.js` 1:1 동기화)**: 용인 기흥구(`41463`, 2026-07-01 지정)·성남 3구·용인 수지구 투기과열·조정대상지역(`LTV 40% / 유주택 0%`, 토지거래허가구역) 및 용인 처인구 비규제(`LTV 70% / 유주택 60%`) 공식 공고 근거·기준일(`effective_from`, `source`, `verified`) 반영
  - **대출 심사 정교화**: 시가별 주담대 한도 캡(15억 이하 6억 / 15~25억 4억 / 25억 초과 2억) 및 수도권 스트레스 DSR(+3.0%p) 가산 심사 적용, `simulator.py`↔`scorer.py` 및 `regionRules.js`↔`staticClient.js` 계산 중복 제거
  - **UI & 회귀 테스트**: 시뮬레이터·예산계산기에 규제 기준일·LTV·한도캡 배지 및 심사 DSR/실제 월납입 분리 표시, `backend/tests/test_simulator.py` 7개 회귀 테스트 및 JS 1:1 패리티 검증 통과

- **v1.6.1** (3년치(36개월) 수집 전환 · 수집현황 정합 · 개선/신규기능 문서화):
  - **수집 기간 기본값 24개월 → 36개월(3년)**: `backend/services/region_rules.py`에 단일 상수 `DEFAULT_BACKFILL_MONTHS = 36`을 두고, `update_snapshot.py`·`backfill_collect.py`·`export_static.py`·`routers/admin.py`가 모두 이 값을 참조하도록 통일 (값 변경 시 한 곳만 수정)
  - **워크플로 입력 기본값 36**: `.github/workflows/update-snapshot.yml`의 `backfill_months` 기본값·설명 갱신
  - **수집현황 UI 36개월 정합**: `Analysis.jsx`의 "24개월" 고정 문구를 36개월(3년)로 수정, 매뉴얼의 기간 안내 갱신
  - **문서**: `FEATURE_IDEAS_AND_IMPROVEMENTS.md`(기능 개선 필요사항 + 실거주 매수 의사결정 신규 기능 추천) 신규, `REVIEW_AND_ROADMAP.md`·`ROADMAP.md` 연결
  - **36개월 재수집 결과(2026-12-03 05:22 KST)**: 6개 구 216/216(100%) · 실거래 **61,988 → 95,640건** · 단지 1,042 → 1,069개 · API 오류 0건(기흥 18,292 → 28,133건, 수지 19,710 → 31,296건)

- **v1.6.0** (Phase 11 — 모바일 전면 개편 · PWA · 자동 스냅샷 파이프라인):
  - **모바일 반응형 UI 전면 개편**: 데스크톱 고정 사이드바를 모바일에서 숨기고 하단 고정 탭바(5개) + 상단 콤팩트 헤더 + 더보기 바텀시트 + 풀스크린 단지 상세 시트로 전환, 전 페이지(지역탐색·구별비교·단지비교·예산계산·수집현황·알림이력·모달) 모바일 카드/스크롤 최적화
  - **모바일 앱화(PWA) · 핵심 동선 고도화**: 홈 화면 설치(`manifest.webmanifest`, `icon-192/512.png`, `sw.js`), 대시보드/지역탐색 전역 단지 검색(`/api/complexes/search`) 및 "내 예산 이내만 보기" 필터, `내 정보` 모달 프로필·관심단지 JSON 백업/복원 동기화
  - **버그 수정 & 규칙 단일화**: `frontend/src/constants/regionRules.js` 단일화(즐겨찾기 용인 처인구/수지구 LTV 뒤바뀜 수정), `Simulator.jsx` 정수 억 단위 입력 버그 수정, 구버전 점수 문구·로컬 경로 제거
  - **자동 스냅샷 갱신 파이프라인**: `backend/scripts/update_snapshot.py`(기존 JSON 복원 → 처인구 포함 6개 구 증분/백필 수집 → RSS 뉴스 → 재익스포트) 및 `.github/workflows/update-snapshot.yml` 일간 스케줄 + Pages 연쇄 자동 배포
- **v1.3.0** (Phase 10): **GitHub Pages 라이브 배포 지원** — 정적 JSON 스냅샷 익스포터(`backend/scripts/export_static.py`), 성남·용인 실거래 5.2만건 공개 스냅샷 포함, 듀얼 모드 API 클라이언트(`staticClient.js` · `localStorage` 즐겨찾기/프로필 · 브라우저 내 대출/예산/점수/선형추세 근사 예측), GitHub Actions Pages 자동 배포 워크플로우(`.github/workflows/deploy.yml`)
- **v1.2.0** (Phase 9): 예산 계산기(`/calculator`) 정식 구현(3단계 DSR 시나리오 · 부대비용 3.5% 버퍼 · 6개 구별 최대 매수가 비교표 · `POST /api/simulator/budget`), 종합 투자 점수 **100점 만점** 체계 정비(A 35 + B 20 + C 25 + D 20), `Simulator.jsx` 용인 구 코드 오타 수정
- **v1.1.0** (Phase 8): 치명적 버그 수정 및 지역 코드·규제 규칙 통일 — `_prediction_batch` `Transaction` import 누락 수정, 용인 처인구(`41461`)/수지구(`41465`) 코드·LTV 단일 모듈(`region_rules.py`) 통일, 구별 비교 뉴스 한글 감성 매핑 및 평당가 포맷(`fmtPyeong`) 수정, `predictor.py` 목표일 동적화
- **v1.0.0**: 초기 공개 저장소 구성 (Phase 7 기반 코드 정리, 민감정보 분리, 문서/환경변수 템플릿 완비)
