# SweetHome — 부동산 AI 실거래 분석 플랫폼

경기도 **성남시(수정·중원·분당구)** 및 **용인시(기흥·수지·처인구)** 아파트 실거래가를 자동 수집하고, **Prophet AI 시세 예측 · 뉴스 감성 분석 · 종합 투자 점수 · 대출/예산 시뮬레이션 · 텔레그램 알림**을 제공하는 풀스택 웹 플랫폼입니다.

- **라이브 (GitHub Pages)**: https://hyosungkwon.github.io/sweethome/
- **저장소**: https://github.com/hyosungkwon/sweethome
- **마스터 기획서**: [`ROADMAP.md`](ROADMAP.md) — 단계별 개발 이력 · 버그 수정 및 고도화 로드맵

---

## 주요 기능 (v1.3.0)

| 기능 | 경로 | 설명 |
|---|---|---|
| **대시보드** | `/` | 보유 현금·관심 단지·이달 알림 요약, 추천 TOP 5 원형 게이지, 목표가 달성률 모니터링, 주요 호재 뉴스 하이라이트 |
| **지역탐색** | `/explorer` | 시·구·동 계층 선택, 국토부 실거래가 즉시 수집(1~24개월), 단지명 실시간 검색 |
| **단지 상세 & AI 예측** | `/complex/:id` | 평형별 실거래가 차트(전고점/최저가 표시), Prophet 3·6·12개월 시세 예측 및 신뢰구간 오버레이, 종합 투자 점수 레이더 |
| **즐겨찾기 & 알림** | `/watchlist` | 목표가 인라인 편집, 달성률 바, 4종 알림 조건(`목표가 이하`/`5% 급락`/`52주 신저가`/`거래량 급증`) |
| **대출 시뮬레이터** | `/simulator` | 지역별 LTV·DSR 40% 규제 자동 반영, 원리금균등 월 납입금 및 부족 현금 계산 |
| **예산 계산기** | `/calculator` | 보유 현금·연소득·금리 기반 3단계(안정/적정/최대) 예산 역산 및 성남·용인 6개 구별 최대 매수 가능가 비교 |
| **뉴스 감성 분석** | `/news` | 네이버·구글 RSS 자동 수집, 교통·개발·학군·규제 키워드 기반 호재/악재/중립 분류 및 영향도(impact) 산출 |
| **단지 나란히 비교** | `/side-compare` | 최대 3개 단지·평형 시세·등락률·예측가·투자 점수·대출 시뮬레이션 1:1 비교 |
| **구별 시장 비교** | `/compare` | 성남·용인 구별 평당가, 3개월/1년 등락률, 거래량 증감, 규제 유형 비교 |
| **데이터 수집 현황** | `/analysis` | 구별 24개월 백필 진행률 및 Prophet 예측 가능 단지(12건+) 통계 |
| **알림 이력 & 매뉴얼** | `/alerts`, `/manual` | 텔레그램 발송 이력, 사용 가이드, 원클릭 텔레그램 연동 테스트 |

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

### 4. 24개월 실거래가 초기 백필 (권장)

```bash
cd backend
python scripts/backfill_collect.py --months 24
```

중단해도 이미 수집된 `(구 코드, 월)` 조합은 자동 스킵되며, Rate Limit(429) 발생 시 자동 재시도합니다.

---

## 자동 실행 스케줄 (백엔드 가동 시)

| 주기 | 작업 | 설명 |
|---|---|---|
| 매일 06:00 | 실거래가 수집 | 등록된 법정동 최신 실거래가 갱신 + 관심 단지 알림 체크 |
| 매일 07:00 | 뉴스 수집 | 네이버·구글 RSS 수집 및 영향도 7+ 뉴스 텔레그램 알림 |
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
│   └── scripts/               # 24개월 백필 스크립트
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

- **v1.3.0** (Phase 10): **GitHub Pages 라이브 배포 지원** — 정적 JSON 스냅샷 익스포터(`backend/scripts/export_static.py`), 성남·용인 실거래 5.2만건 공개 스냅샷 포함, 듀얼 모드 API 클라이언트(`staticClient.js` · `localStorage` 즐겨찾기/프로필 · 브라우저 내 대출/예산/점수/선형추세 근사 예측), GitHub Actions Pages 자동 배포 워크플로우(`.github/workflows/deploy.yml`)
- **v1.2.0** (Phase 9): 예산 계산기(`/calculator`) 정식 구현(3단계 DSR 시나리오 · 부대비용 3.5% 버퍼 · 6개 구별 최대 매수가 비교표 · `POST /api/simulator/budget`), 종합 투자 점수 **100점 만점** 체계 정비(A 35 + B 20 + C 25 + D 20), `Simulator.jsx` 용인 구 코드 오타 수정
- **v1.1.0** (Phase 8): 치명적 버그 수정 및 지역 코드·규제 규칙 통일 — `_prediction_batch` `Transaction` import 누락 수정, 용인 처인구(`41461`)/수지구(`41465`) 코드·LTV 단일 모듈(`region_rules.py`) 통일, 구별 비교 뉴스 한글 감성 매핑 및 평당가 포맷(`fmtPyeong`) 수정, `predictor.py` 목표일 동적화
- **v1.0.0**: 초기 공개 저장소 구성 (Phase 7 기반 코드 정리, 민감정보 분리, 문서/환경변수 템플릿 완비)
