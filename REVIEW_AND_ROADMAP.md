# REVIEW_AND_ROADMAP.md — SweetHome 실측 리뷰 & Phase 12 로드맵

> **이 문서의 용도**: Gemini / Antigravity(`agy`)가 이 파일을 읽고 **위에서부터 순서대로** 실행하는 작업 지시서.
> 실행 규칙(보안·버전·검증·커밋)은 항상 `AGENTS.md`를 따른다. 이 문서와 `AGENTS.md`가 충돌하면 `AGENTS.md`가 우선한다.
>
> **리뷰 기준 시점**: `main@f2e06e3` — v1.6.0(`803cd3c`, 2026-12-03 04:08:36 KST) + 자동 스냅샷 갱신 커밋(`f2e06e3`, 04:17 KST)
> **라이브 배포 상태**: `https://hyosungkwon.github.io/sweethome/` = **v1.6.0 배포 완료** (2026-12-03 04:19 KST, deployment sha `f2e06e3`)
> 리뷰 시점(04:08)에는 라이브가 v1.3.0이었고, **12-0 배포 복구를 이 문서 작성 중에 실행해 v1.6.0 반영을 확인했다**(§12-0 결과).
> **리뷰 방법**: 저장소 전체 코드 정독 + `frontend/public/data/*.json` 실측 + 라이브 번들·GitHub Actions/Pages API 조회 + 모바일 스크린샷 대조
>
> **2026-12-03 갱신 (v1.6.1)**: 실거래 수집 기본 기간을 **24개월 → 36개월(3년)** 로 전환하고 **36개월 재수집을 완료**했다(6개 구 216/216, 실거래 61,988 → **95,640건**, 단지 1,069개, `main@4ffcd30`). 기흥역더퍼스트푸르지오(단지 1040)는 6건 → **99건**(2024-01~2026-11)으로 3년 시계열이 확보됐다. 기능 개선 필요사항(A 7건)·신규 기능 추천(B 8건)은 [`FEATURE_IDEAS_AND_IMPROVEMENTS.md`](FEATURE_IDEAS_AND_IMPROVEMENTS.md)에 정리했고, **12-3(의사결정 기능)은 이 문서 B 항목을 정본으로 따른다.** 아래 §1.2의 "데이터가 2026-07-03에서 멈췄다"는 진단은 04:44 KST 스냅샷 갱신으로 **해소됐다**(당시 기록으로만 남긴다). 단, 36개월 재수집 로그에서 국토부 API `numOfRows=1000` 상한에 걸려 잘린 (구·월) 5건이 확인되어 **A-5(페이지네이션)는 위험이 아니라 현재 진행형 누락**이다.

---

## 0. 3줄 요약 — 지금 가장 중요한 것

| 순위 | 문제 | 실측 근거 | 조치 |
|---|---|---|---|
| **P0-1** | ~~**v1.6.0 모바일 개편이 라이브에 배포되지 않았다.**~~ → **해결됨(04:19 KST)**. 리뷰 시점에 사용자가 보던 화면은 v1.3.0이라 사이드바가 고정되고 KPI가 글자 단위로 꺾였다. | 당시: 라이브 번들 `index-COfj6lSL.js` = `v1.3.0` / deployment `4a8c0a1` / `803cd3c` check-runs **0건** (GitHub webhook·Actions 장애). 현재: 라이브 번들 `index-pCkbbw4e.js` = `v1.6.0`, deployment `f2e06e3` | **12-0 완료** |
| **P0-2** | **스냅샷 데이터가 2026-07-03에서 멈춰 있다(153일 전).** 화면은 "2026-12-03 갱신"처럼 보이지만 실거래·뉴스 모두 5개월 전이며, 처인구는 0건, 예측은 3건뿐이다. | `meta.json`: `last_collected_at=2026-06-30 10:45`, `exported_at=2026-12-03 03:16` / 거래 최신일 `2026-07-03` / 뉴스 2026-06-29~07-03 / 처인구 24개월 중 0 / `predictions.json` 1,006바이트·3건 | **12-1** |
| **P0-3** | **기흥구 규제·LTV 상수가 틀렸다.** 앱은 기흥구를 "일반·LTV 70%"로 계산하지만, 2026-07-01부터 투기과열지구·조정대상지역에 지정돼 무주택 LTV 40%다. 9.7억 매수 시 대출이 **6.79억(앱) vs 3.88억(실제)** 로 2.9억 과대 계산된다. | `backend/services/region_rules.py` 41463 `type:일반, ltv_no_home:70` / `frontend/src/constants/regionRules.js` 동일 / 국토교통부 공고 제2026-883호(2026-07-01 투기과열지구 지정) | **12-2** |

> 이 도구는 실거주 매수(기흥역세권 84㎡, 9억 7천 급매 검토) 의사결정에 쓰이고 있으므로, 위 3건은 "개선"이 아니라 **오답 수정**으로 취급한다.

---

## 1. 현재 상태 진단 (v1.6.0 코드 기준)

### 1.1 배포·운영 상태 — 리뷰 시점엔 사이트가 뒤처져 있었고, 12-0에서 복구했다

| 항목 | 리뷰 시점(04:08) | 복구 후(04:19) | 판정 |
|---|---|---|---|
| 저장소 HEAD | `803cd3c` (v1.6.0) | `f2e06e3` (자동 스냅샷 커밋) | 정상 |
| 라이브 서빙 버전 | `v1.3.0` (`index-COfj6lSL.js`) | **`v1.6.0`** (`index-pCkbbw4e.js`) | ✅ 일치 |
| Pages 최신 deployment | `4a8c0a1` (03:22 KST) | **`f2e06e3`** (04:19 KST) | ✅ |
| Actions 실행 이력 | v1.6.0 푸시(`803cd3c`)에 대한 실행 **0건**, check-runs `total_count: 0` | `46950006972`(workflow_run)·`46950176454`(dispatch) 모두 success | ✅ |
| 워크플로 파일 문법 | `deploy.yml`, `update-snapshot.yml` YAML 파싱 정상 | — | 코드 문제 아님 |
| 외부 요인 | GitHub 상태: **"Incident with Webhooks and Actions"** (2026-12-02T16:26:01Z, `monitoring`) | 이벤트 전달 정상화(04:16 dispatch부터 실행 생성) | 원인 확정 |

**원인 판정**: 04:08 푸시 시점에 GitHub의 webhook/Actions 이벤트 전달이 지연·누락됐다. `deploy.yml`은 `push: branches:[main]` 트리거가 정상 정의되어 있고, 같은 파일이 03:18 푸시에서는 정상 실행됐으며, 04:16 수동 dispatch부터는 실행이 정상 생성됐다. **코드를 고칠 문제가 아니라 이벤트 전달 장애였다.**

**복구 기록**: 04:16 KST `Update Snapshot Data` 수동 실행(`46949817221`, 36초, success) → 같은 실행의 `workflow_run`으로 `Deploy`(`46950006972`)가 자동 실행되어 `f2e06e3`을 배포, 이어서 수동 dispatch한 `46950176454`도 success. 결과적으로 라이브는 v1.6.0으로 갱신됐다.

**사용자 스크린샷과의 대조**: 첨부 스크린샷(2026-12-03 04:10 촬영, 폰 상단 시계 4:10)은 ① 왼쪽 사이드바가 고정 노출되고(`대시보드/지역탐색/즐겨찾기/대출계산/예산계산/뉴스/단지비교/구별비교/분석/알림이력`) ② 메인 영역이 화면의 40% 남짓으로 찌그러지고 ③ KPI 카드 텍스트가 한 글자씩 줄바꿈(`보유/현금`, `미...`, `내 정/보 등/록 필/요`)되는데, 이는 **v1.3.0의 레이아웃과 정확히 일치**한다. v1.6.0 코드에는 사이드바가 `hidden lg:flex`, 모바일 하단 탭바가 있어 이 증상이 재현되지 않는다(§1.4 참조).

---

### 1.2 데이터 신선도 — 153일 정지

`frontend/public/data/meta.json` 실측:

```json
{ "exported_at": "2026-12-03 03:16", "last_collected_at": "2026-06-30 10:45",
  "total_complexes": 868, "total_transactions": 52340, "total_news": 250 }
```

| 데이터 | 실측 최신 시점 | 오늘(2026-12-03)과의 차이 | 문제 |
|---|---|---|---|
| 실거래 (`tx_*.json`) | `2026-07-03` | **153일** | 최근 5개월 거래 전무 |
| 단지 최신가 (`complexes.json.recent_date`) | `2026-07-03` | 153일 | 대시보드·추천·점수가 7월 가격 기준 |
| 뉴스 (`news.json`) | `2026-06-29 ~ 2026-07-03` | 153일 | 12월 금리·규제 뉴스 반영 불가 |
| 예측 (`predictions.json`) | 2026-06-30 / 07-02 생성 | 153일 | `pred_target_date`가 `2027-03-01`로 고정된 구버전 산출물 |

**구별 수집 현황** (`meta.backfill_status.districts`):

| 코드 | 구 | 수집 개월 | 거래 건수 | tx 파일 |
|---|---|---|---|---|
| 41131 | 성남 수정구 | 24/24 | 3,194 | 있음 (132KB) |
| 41133 | 성남 중원구 | 24/24 | 3,397 | 있음 (139KB) |
| 41135 | 성남 분당구 | 24/24 | 10,555 | 있음 (438KB) |
| **41461** | **용인 처인구** | **0/24** | **0** | **없음** |
| 41463 | 용인 기흥구 | 24/24 | 16,985 | 있음 (658KB) |
| 41465 | 용인 수지구 | 24/24 | 18,209 | 있음 (729KB) |

- 처인구는 `regions.json`에 법정동 14개가 등록돼 있으나 거래가 0건이라 `Explorer`에서 "실거래 데이터가 아직 없습니다"만 나오고, `districts.json`의 41461 비교 행은 `avg_price_per_pyeong: null`, `deal_count_3m: 0`이다.
- 기흥구는 24개월 16,985건 = 월평균 708건. **월 최대 973건(2026-01)** 으로 API `numOfRows=1000` 한도에 27건 여유밖에 없다(§1.3-E).

**왜 갱신이 안 됐나 (코드 + 실행 로그 근거)**

1. `.github/workflows/update-snapshot.yml`은 `MOLIT_API_KEY: ${{ secrets.MOLIT_API_KEY }}`를 쓰는데, 시크릿이 없으면 `run_molit_incremental()`이 로그만 남기고 **조용히 0건 반환**한다(`update_snapshot.py` `api_key` 체크).
   **2026-12-03 04:16 KST 실행 로그(`46949817221`)에서 확인**: `env: MOLIT_API_KEY:` 값이 **빈 문자열**이고 `[MOLIT] MOLIT_API_KEY가 설정되지 않아 실거래 수집을 건너뜁니다.` 출력 → 시크릿 미등록 확정. 이 실행은 36초 만에 끝나 `f2e06e3`(districts/meta/news/regions 4개 파일 미세 변경)만 커밋했다.
2. `update_snapshot.py`에는 **예측 생성 단계가 아예 없다.** DB를 스냅샷에서 복원(hydrate)한 뒤 실거래·뉴스만 갱신하고 `export_static()`을 호출하므로, `predictions.json`은 7월 산출물 3건에서 영원히 늘지 않는다.
3. `export_static.py`의 `exported_at`은 **내보낸 시각**이고 `last_collected_at`은 **마지막 수집 로그 시각**이라, 화면(=`last_collected_at` 사용)에는 6월 30일로 표시되지만 대시보드 상단 배지는 "스냅샷 · …"만 보여 주고 **"데이터가 153일 전"이라는 경고가 없다.**

**파급 효과 (라이브 화면에서 확인)**

- 대시보드 "추천 단지 TOP 5" 3개 카드가 모두 `⏳ 관망 권장`, 점수 31/16/11. 이유: `predictions.json` 키(`36:37`, `183:296`, `342:889`)가 샘플 관심단지(`492:1085`, `154:266`, `322:614`)와 **하나도 겹치지 않아** A항목(35점)이 전부 0점이기 때문. 65점 만점으로 깔려 80점(매수 적극 검토) 도달이 구조적으로 불가능하다.
- "뉴스 하이라이트(impact 7+)"는 항상 "impact 7점 이상 뉴스가 없습니다" — 실측 impact 분포가 `0점 90건 / 3점 1건 / 4점 159건`, **최대 4.0**이라 7 이상이 존재할 수 없다(§1.3-D).

---

### 1.3 계산·도메인 결함 (우선순위순)

#### A. 기흥구 규제 상수 오류 — **P0 (오답)**

```python
# backend/services/region_rules.py (동일 내용이 frontend/src/constants/regionRules.js:54-65)
"41463": { "name": "용인시 기흥구", "type": "일반", "regulation_type": "일반",
           "ltv_no_home": 70, "ltv_1home": 60, "is_tohe": False }
```

**실제(공개 자료 확인)**:
- 국토교통부 공고 제2026-883호: 경기도 화성시 동탄구·**용인시 기흥구**·구리시를 **2026-07-01자 투기과열지구**로 지정.
- 국토교통부 보도자료(2026-06-30): 같은 3곳을 **조정대상지역**으로도 지정, **2026-07-05~2027-12-31 토지거래허가구역**.
- 금융위 가계부채 점검회의(2026-06-30) 보도: 규제지역 내 주담대 **LTV 70% → 40%** (생애최초·정책모기지 60~70%), 유주택자 대출 전면 제한, **시가 15억 이하 대출 한도 6억 원**, 전세대출 보유차주 3억 초과 아파트 구입 제한, 1억 초과 신용대출 보유차주 1년간 규제지역 구입 제한.

**영향(계산)**:

| 항목 | 앱 계산(70%) | 실제(40%) | 차이 |
|---|---|---|---|
| 9억 7,000만 원 매수 시 최대 대출 | 6억 7,900만 | 3억 8,800만 | **-2억 9,100만** |
| 필요 자기자본 | 2억 9,100만 | 5억 8,200만 | **+2억 9,100만** |
| 예산계산기 최대 매수가 (현금 4.5억, 부대비용 3.5% 반영) | **14억 4,900만** | **7억 2,500만** | **-7억 2,400만** |

연소득 2억 원 기준 DSR 40% 역산 대출은 5.1%·30년에서 약 12억 2,800만 원이라 **DSR은 구속조건이 아니고 LTV가 실제 상한**이다. 따라서 이 상수 하나가 사용자 의사결정의 핵심 숫자를 두 배 가까이 틀리게 만든다.

> 이 앱의 다른 5개 구(성남 3구, 수지, 처인) 규제값도 같은 시점 기준으로 재검증이 필요하다. 이 문서에서는 **확인된 기흥구만 단정**하고, 나머지는 12-2에서 근거와 함께 재확인하도록 지시한다.

#### B. 대출 심사 모델이 규제를 일부만 반영 — P1
`backend/services/simulator.py`, `frontend/src/api/staticClient.js:simulateLocal`, `backend/services/scorer.py:_get_affordability` **3곳에 같은 공식이 중복**되어 있고, 셋 다 다음이 빠져 있다.
- **대출 한도 캡**(시가 15억 이하 6억 / 15~25억 4억 / 25억 초과 2억)
- **스트레스 DSR**(수도권 +3.0%p 금리 가산 심사)
- 유주택자 LTV 0%(대출 전면 제한) — 현재 `ltv_1home: 60`으로 계산되어 1주택자도 대출이 가능한 것처럼 보인다.

#### C. "추천 단지 TOP 5"가 시장 추천이 아니라 내 즐겨찾기 순위 — P1
- `backend/routers/recommend.py:get_top_recommend` → `db.query(Watchlist).filter(is_active==1)`만 순회.
- `frontend/src/api/staticClient.js:getTopRecommend` → `staticApi.getWatchlist()`만 순회.
- 결과: 즐겨찾기 3개면 "TOP 5"에 3개만 뜨고, 첫 방문자는 샘플 3단지만 본다. 868개 단지 전체에서 "내 예산·조건에 맞는 후보"를 뽑는 기능은 없다. **사용자의 실제 질문("기흥역세권 84㎡ 중 어디가 나은가")에는 답하지 못하는 구조.**

#### D. 뉴스 impact 임계값 불일치 — P2
- `backend/main.py:102`, `:158`, `frontend/src/pages/Dashboard.jsx`(impact 7+ 필터) → `>= 7`.
- `backend/services/news_analyzer.py` impact = `min(10, 카테고리 가중치 합 × 2)`, 카테고리 가중치는 1.5~2.5라 **한 카테고리만 걸리면 3~5점**, 두 카테고리가 동시에 걸려야 7점 이상이 된다. 현재 250건 중 0건.
- 결과: 대시보드 하이라이트·텔레그램 고영향 알림이 사실상 죽어 있다.

#### E. 국토부 API 페이지네이션 없음 — P1 (데이터 누락 위험)
`backend/services/molit.py:fetch_raw`는 `numOfRows=1000, pageNo=1` 고정이고 `totalCount`를 읽고도 다음 페이지를 요청하지 않는다. 기흥구 2026-01이 973건으로 한도 직전이다. 월 1,000건을 넘는 달(향후 급등장·신고 폭증)에는 **초과분이 조용히 사라진다.** `backfill_collect.py`도 같은 함수를 쓴다.

#### F. `predictor.py`가 임포트만으로 Windows 전용 경로를 만든다 — P2 (이식성)
```python
_safe_tmp = r'C:\Temp\sweethome'
_os.makedirs(_safe_tmp, exist_ok=True)      # Linux/macOS에서 'C:\Temp\sweethome' 라는 이름의 디렉터리 생성
_os.environ['TEMP'] = _safe_tmp             # 전역 환경변수 오염
_tempfile.tempdir = _safe_tmp
```
Windows 인코딩 우회 목적이지만 플랫폼 가드가 없다. GitHub Actions(Linux)나 macOS 로컬에서 백엔드를 띄우면 작업 디렉터리에 이상한 폴더가 생긴다.

#### G. 정적 모드에서 "알림"의 의미가 비어 있음 — P2
- `staticClient.getAlertLogs()` → `[]` 고정, `testTelegram()` → 항상 실패 안내.
- `AlertLog` 빈 상태 문구는 "즐겨찾기 등록 후 조건 충족 시 자동 발송됩니다"인데, 정적 모드에서는 **절대 발송되지 않는다**(상단 배너로만 안내). 사용자가 "알림이 걸려 있다"고 오해할 수 있다.
- `Watchlist`의 목표가·4종 알림 조건은 저장만 되고 평가 주체가 없다.

#### H. 기간 필터가 "최신 거래일" 기준이라 정지 데이터를 최근처럼 보여 준다 — P2
`staticClient.filterTxs`는 `list[0].deal_date`(최신 거래)를 기준으로 3/6/12개월을 자른다. 데이터가 153일 멈춰 있으면 "최근 3개월"이 실제로는 2026-04~07 구간인데 화면에는 최근처럼 보인다. §1.2의 신선도 배지와 함께 고쳐야 한다.

---

### 1.4 모바일·UX — v1.6.0 코드가 문제를 실제로 고쳤고, 04:19 배포로 라이브에 반영됐다

스크린샷의 3대 증상과 v1.6.0 코드 대조:

| 스크린샷 증상(v1.3.0) | v1.6.0 코드 상태 | 판정 |
|---|---|---|
| 사이드바가 모바일에서 고정 폭 차지 | `App.jsx` `<aside className="hidden lg:flex w-56 …">` + 하단 고정 탭바(5개, `lg:hidden`) + 더보기 바텀시트 | 해결 |
| 상단 배너·`내 정보` 버튼 세로 꺾임 | 헤더 `h-[52px]`, `flex-shrink-0`, 모바일은 로고+`내 정보`만 | 해결 |
| KPI 텍스트 글자 단위 줄바꿈·잘림 | `grid grid-cols-2 md:grid-cols-4`, `text-base sm:text-lg truncate`, `line-clamp-1` | 해결 |
| 추천 카드 단지명 `신...` 잘림 | `line-clamp-1` + 카드 1열(`grid-cols-1 md:grid-cols-2 lg:grid-cols-3`) | 해결 |
| 사이드바 하단 `사용 매뉴얼` 잘림 | 더보기 시트 내 별도 항목으로 이동 | 해결 |

**남은 모바일 리스크(코드에서 확인된 것)** — 12-0 배포 후 실기기에서 확인할 체크리스트:

1. `DistrictCompare.jsx:104` — 구별 카드 하단 `grid grid-cols-3`(3열)에 "3개월/1년/거래량" 라벨과 수치가 들어간다. 360px 폭에서 라벨이 2줄로 꺾이며 카드 높이가 들쭉날쭉해질 수 있음.
2. `ComplexCompare.jsx:444` — `table min-w-[460px]` + `overflow-x-auto`는 의도된 가로 스크롤이나, 첫 열 sticky와 그림자 처리 확인 필요.
3. `ComplexDetail.jsx:404` — `ResponsiveContainer height={260}` 고정. 360px에서 x축 날짜 라벨이 겹칠 수 있음(`interval="preserveStartEnd"` 등 확인).
4. `Analysis.jsx:250` — `max-w-[180px] truncate` 테이블 셀. 모바일 카드 뷰로 전환되는지 실제 렌더 확인.
5. `App.jsx` — `h-[100dvh]` + 하단 탭바 `pb-safe` + 콘텐츠 `pb-24`. iOS Safari 주소창 축소/확대 시 하단 60px 탭바와 콘텐츠가 겹치는지 확인.
6. `index.css` — `input, select, textarea { font-size: 16px }`로 iOS 확대는 막았지만, `text-[11px]` 라벨(탭바·뱃지)은 터치 타깃 44px 기준에 못 미치는 곳이 있을 수 있음.
7. **PWA 캐시** — 기존 방문자는 `sw.js`(network-first) 때문에 보통 새로고침이면 최신을 받지만, 홈 화면에 설치한 경우 첫 실행에서 구버전이 잠깐 보일 수 있다. 배포 후 "앱 닫고 다시 열기" 안내가 필요.

**온보딩(내 정보)**: 현재는 대시보드 상단 파란 배너 + `내 정보` 모달(자기자본/연소득/기존 월납입/보유/투자목적/금리/기간) 1장 구성. 문제는 ① 7개 항목을 한 화면에 다 요구해 이탈이 쉽고 ② 첫 입력 후 "무엇이 좋아졌는지" 피드백이 없고 ③ `MoneyInput`이 "3.0"(억) 또는 "30000"(만원) 두 단위를 섞어 받아 혼동된다. 12-3-G에서 3단계 위저드로 개선한다.

---

### 1.5 성능 — 첫 화면에서 1.6MB를 받는다

| 파일 | 크기 | 첫 대시보드에서 로드? |
|---|---|---|
| `complexes.json` | 350.7KB | ✅ 항상 |
| `news.json` | 151.6KB | ✅ 항상 |
| `meta.json` | 9.0KB | ✅ 항상 |
| `tx_41463.json` | 658KB | ✅ 샘플 관심단지(기흥) 하이드레이트 시 |
| `tx_41135.json` | 438KB | ⚪ 분당 단지 포함 시 |
| `tx_41465.json` | 729KB | ⚪ 수지 단지 포함 시 |
| 합계(전체) | **2.6MB** | 관심단지 3개만 있어도 **약 1.2MB+** |

`staticClient`는 `Map` 캐시로 세션 내 재요청은 막지만, 대시보드는 관심단지 최신가를 알기 위해 **구 단위 tx 파일 전체**를 받아야 한다. `latest.json`(complex_id → 최신가·일자·최근 거래 3건) 같은 경량 인덱스 하나면 이 1.2MB가 수 KB로 줄어든다.

---

### 1.6 정적 모드 vs 로컬 모드 기능 격차

| 기능 | 로컬(FastAPI) | GitHub Pages(정적) | 비고 |
|---|---|---|---|
| 실거래 조회·차트 | ✅ DB | ✅ JSON | 동일 |
| Prophet 예측 | ✅ 서버 | ⚠️ 브라우저 선형추세 근사(`runPrediction`) + 스냅샷 3건 | 서버 예측 결과를 스냅샷에 넣지 않음 |
| 100점 점수 | ✅ scorer.py | ✅ staticClient 계산 | 로직 이중 구현(불일치 위험) |
| 대출/예산 계산 | ✅ simulator.py | ✅ simulateLocal | 로직 이중 구현 |
| 관심단지 | ✅ DB | ✅ localStorage | 👍 |
| 텔레그램 알림 | ✅ APScheduler | ❌ | 대체 없음 |
| 알림 이력 | ✅ DB | ❌ 빈 배열 | 문구 오해 소지 |
| 뉴스 수집 | ✅ RSS | ❌ 스냅샷만 | |
| 실거래 즉시 수집 | ✅ API | ❌ (안내 메시지) | 의도된 제한 |
| 다중 기기 동기화 | — | ⚠️ JSON 내보내기/복원(수동) | 계정 없음 |

> **설계 판단**: "서버 없이 전 기능"이라는 목표는 달성했지만, **예측·알림** 두 축이 비어 있어 "AI 분석 플랫폼"이라는 이름값을 못 한다. 12-1(예측 배치)·12-3(서버리스 알림)이 이 구멍을 메운다.

---

## 2. Phase 12 실행 계획

각 단계는 **독립 커밋**으로 끝낸다. `AGENTS.md` 규칙에 따라 버전·README 변경 이력·ROADMAP 상태를 함께 갱신하고, 완료 보고에 `버전 / 검증 결과 / 커밋 해시`를 남긴다.

| 단계 | 이름 | 우선순위 | 예상 규모 | 선행 조건 |
|---|---|---|---|---|
| **12-0** | 배포 복구·검증 | P0 | 10분 | ✅ **완료 (04:19)** |
| **12-1** | 데이터 파이프라인(신선도·예측·처인구) | P0 | 반나절 | **사용자의 `MOLIT_API_KEY` 시크릿 등록** |
| **12-2** | 규제·대출 정확성 | P0 | 반나절 | 없음 |
| **12-3** | 매수 의사결정 기능 (전세가율·손익분기·층·매물) | P1 | 1~2일 | 12-1(전월세 데이터) |
| **12-4** | 성능·안정성·테스트 | P2 | 반나절 | 12-1 |

---

### 12-0. 배포 복구 및 검증 (P0) — ✅ **완료 (2026-12-03 04:19 KST)**

**결과**
- `gh workflow run "Deploy SweetHome to GitHub Pages" --ref main` 실행 → run `46950176454` **success**.
- 그 전에 04:16 KST `Update Snapshot Data`(`46949817221`)가 실행되며 `workflow_run` 트리거로 `Deploy`(`46950006972`)도 **success** (`f2e06e3` 배포).
- 라이브 확인: 번들 `index-pCkbbw4e.js`, 버전 문자열 `v1.6.0`, 헤더 `v1.6.0 · Live Demo`, 사이드바 `hidden lg:flex`, 하단 탭바 `lg:hidden` 5개(홈/탐색/관심/예산/더보기), 헤더 높이 48px.
- 모바일 DOM 구조 검증은 완료. **실기기 픽셀 확인(360×800)은 사용자 폰에서 1회 확인 권장**(기존 방문자는 PWA 캐시 때문에 앱을 닫았다 다시 열 것).

**아래는 원래 계획(참고용, 이미 수행됨)**

**목적**: `803cd3c`(v1.6.0)를 라이브에 올려, 사용자가 보는 모바일 화면을 실제로 고친다.

**작업**

1. GitHub 상태 확인 — https://www.githubstatus.com/ 에서 "Incident with Webhooks and Actions"가 resolved 인지 확인.
2. 수동 배포 실행:
   ```bash
   gh workflow run "Deploy SweetHome to GitHub Pages" -R hyosungkwon/sweethome --ref main
   ```
   (`gh`는 이미 인증돼 있다. UI로 하려면 Actions → Deploy SweetHome to GitHub Pages → Run workflow.)
3. 2분 내 실행 생성 확인:
   ```bash
   gh run list -R hyosungkwon/sweethome -L 3
   ```
4. 실행이 안 생기면: ① 장애 지속 가능성 → 10분 후 재시도, ② `git commit --allow-empty -m "chore: redeploy v1.6.0" && git push` 로 push 트리거 재시도, ③ 그래도 안 되면 Actions UI에서 이전 성공 실행의 "Re-run all jobs"(단, 이전 실행은 v1.3.0 커밋이므로 새 커밋을 체크아웃하지 않음 → 반드시 ①·② 우선).
5. 성공 후 라이브 검증:
   ```bash
   curl -s https://hyosungkwon.github.io/sweethome/ | grep -o 'assets/[^"]*\.js'
   curl -s https://hyosungkwon.github.io/sweethome/assets/<새해시>.js | grep -o 'v1\.[0-9]\.[0-9]' | sort -u
   ```
   → `v1.6.0`이 나와야 한다.
6. 실기기(또는 DevTools 360×800) 확인: 하단 탭바 5개 노출, 사이드바 없음, KPI 카드 2×2, 추천 카드 텍스트 잘림 없음, 더보기 시트 열림, 단지 상세 풀스크린.

**수용 기준**
- [x] 라이브 번들 버전 문자열이 `v1.6.0`
- [x] Pages deployment의 sha가 `803cd3c` 이상 (`f2e06e3`)
- [ ] 모바일 360px에서 가로 스크롤 없음(`document.documentElement.scrollWidth <= innerWidth`) — 실기기 확인 남음
- [ ] 위 7개 모바일 리스크 체크리스트 결과를 표로 보고 — 실기기 확인 남음

**커밋**: 코드 변경 없음(문서만 있으면 `docs:`). 배포만 수행.

---

### 12-1. 데이터 파이프라인 — 신선도·예측·처인구 (P0)

#### 12-1-A. 국토부 API 페이지네이션 (누락 방지)
- 파일: `backend/services/molit.py`
- `fetch_raw()`를 `totalCount` 기반 루프로 변경: `pageNo=1..ceil(totalCount/1000)`, 최대 10페이지, 각 페이지 사이 `asyncio.sleep(0.15)`, `items` 병합. `debug`에 `pages` 추가.
- `save_transactions()`는 그대로 사용.
- **검증**: `python -c`로 기흥구 `2026-01`, `2025-09` 재조회 시 파싱 건수 ≥ 기존(973/952) 확인. 스냅샷과 비교해 누락 0건.

#### 12-1-B. 신선도 메타·경고 UI
- 파일: `backend/scripts/export_static.py`, `frontend/src/App.jsx`, `frontend/src/pages/Dashboard.jsx`, `frontend/src/api/staticClient.js`, `backend/routers/regions.py`(또는 `admin.py`)의 `/collect/status`
- `export_static`이 `meta`에 추가:
  ```json
  "data_latest_deal_date": "YYYY-MM-DD",   // max(Transaction.deal_date)
  "data_latest_news_date": "YYYY-MM-DD",   // max(News.published_at)
  "data_stale_days": 153,
  "molit_enabled": false                    // 시크릿 유무를 알 수 있으면 표시
  ```
- 프론트: 헤더(또는 대시보드 제목 아래)에 `데이터 기준 2026-07-03 · 153일 전` 배지. `stale_days <= 3` 초록, `<= 30` 회색, `> 30` **빨강** + "갱신이 멈췄습니다 — Update Snapshot Data 실행 필요" 링크(저장소 Actions 페이지).
- 대시보드 "추천/관심" 카드 상단에도 작은 경고 1줄(모바일에서 접히지 않게 `text-[11px]`).
- **검증**: `meta.json`에 필드 존재, 라이브에서 153일이 빨간색으로 표시.

#### 12-1-C. 예측 배치 — `predictions.json`을 3건 → 200건+
- 파일: `backend/scripts/update_snapshot.py`, `backend/services/predictor.py`, `backend/scripts/export_static.py`
- `update_snapshot.py`에 `--predict-top N`(기본 200) 단계 추가:
  1. `Transaction`을 `(complex_id, unit_type_id)`로 그룹핑해 건수 12건 이상인 조합을 거래량 내림차순으로 N개 선택.
  2. **경량 모델**(CI 필수): 월평균가 선형회귀 + 월별 계절지수(12개월 이동평균 대비) + 잔차 표준편차로 80% 구간. `confidence`는 월 수 기준(`>=25 보통, >=49 높음`, 그 외 낮음) — **현재 `staticClient.runPrediction`의 로직을 파이썬으로 옮기면 된다.**
  3. 선택: `requirements-snapshot.txt`에 `numpy`를 추가해 Prophet 대신 numpy로 구현(설치 3초). Prophet은 `--use-prophet` 옵션으로 남긴다(로컬 전용).
  4. `pred_target_date`는 **실행일 + 12개월의 1일**로 매번 갱신(하드코딩 금지).
- `export_static.sample_watchlist`: 예측이 존재하는 단지·평형을 우선 선택하도록 변경(현재는 거래량 순이라 예측 키와 어긋남).
- **검증**: dispatch 후 `predictions.json` 크기 > 50KB, `created_at`이 실행일, 대시보드 TOP5에 "12개월 예측" 숫자 표시.

#### 12-1-D. 처인구 백필
- **사용자 작업(필수)**: 저장소 → Settings → Secrets and variables → Actions → New repository secret → `MOLIT_API_KEY` 등록. (공공데이터포털 "국토교통부_아파트매매 실거래자료" 활용신청 키)
- 그 뒤:
  ```bash
  gh workflow run "Update Snapshot Data" -R hyosungkwon/sweethome \
    -f backfill_months=24 -f recent_months=2 -f skip_molit=false -f skip_news=false
  ```
- **검증**: `frontend/public/data/tx_41461.json` 생성, `meta.backfill_status.districts[41461].months_collected == 24`, `districts.json` 41461의 `avg_price_per_pyeong`·`price_change_3m` 값 존재, Explorer에서 처인구 동 선택 시 단지 목록 표시.

#### 12-1-E. 뉴스 impact 임계값 정합
- 파일: `backend/main.py`(2곳), `frontend/src/pages/Dashboard.jsx`, `backend/services/telegram.py`(표기)
- 상수 `NEWS_HIGHLIGHT_MIN_IMPACT = 4`(백엔드 `services/news_analyzer.py`에 정의, 프론트는 `constants`에 동일 값)로 통일. 또는 "상위 3건" 로직으로 대체. README/매뉴얼의 "impact 7+" 문구도 함께 수정.
- **검증**: 대시보드 하이라이트에 3건 노출, 텔레그램 주간 리포트 모의 실행 시 고영향 뉴스 0건이 아님.

#### 12-1-F. 파이프라인 관측성
- `.github/workflows/update-snapshot.yml` 마지막에 `if: always()` 단계로 `meta.json`의 `last_collected_at`·`total_transactions`·`data_stale_days`를 `$GITHUB_STEP_SUMMARY`에 출력. 실패 시에도 어떤 단계에서 멈췄는지 보이게.
- **검증**: 실행 요약 페이지에 표 출력.

**수용 기준**
- [ ] `last_collected_at`이 실행 당일, `data_stale_days <= 1`
- [ ] 6개 구 24/24, 처인구 거래 > 0
- [ ] `predictions.json` 200건 이상, `pred_target_date`가 실행일 기준 12개월 뒤
- [ ] 대시보드에 신선도 배지·예측가·뉴스 하이라이트 정상 노출
- [ ] 이전 5.2만 건 대비 거래 건수 감소 없음(중복·페이지 누락 회귀 확인)

**커밋**: `feat(v1.7.0): 데이터 신선도·예측 배치·처인구 백필 (Phase 12-1)`

---

### 12-2. 규제·대출 정확성 (P0)

#### 12-2-A. 규제 상수 정정 — 단일 소스
- 파일: `backend/services/region_rules.py`, `frontend/src/constants/regionRules.js`(1:1 유지)
- `41463` 수정:
  ```python
  "41463": {
      "name": "용인시 기흥구", "short_name": "용인 기흥구", "sigungu": "기흥구",
      "type": "투기과열", "regulation_type": "투기과열지구·조정대상지역",
      "ltv_no_home": 40, "ltv_1home": 0, "is_tohe": True,
      "effective_from": "2026-07-01", "tohe_until": "2027-12-31",
      "source": "국토교통부 공고 제2026-883호 / 보도자료 2026-06-30",
  }
  ```
- `ltv_1home: 0`이면 `simulate()`에서 `required_cash = price`가 되어 "대출 불가"가 자연스럽게 표현되는지 확인(0으로 나누기 없음).
- 나머지 5개 구: 2026-12-03 기준 규제지역 지정 현황을 **공식 출처(국토부 공고·조정대상지역 현황)**로 재확인하고, 값이 다르면 근거 URL과 `effective_from`을 함께 갱신. **근거를 찾지 못한 구는 현재 값을 유지하고 `verified: false`로 표시**한다(추측 금지).
- UI 표기: 예산계산기·시뮬레이터 결과에 `규제 기준일 2026-07-01 · 기흥구 LTV 40%` 배지.

#### 12-2-B. 대출 한도·스트레스 DSR
- 파일: `backend/services/simulator.py`(정본), `frontend/src/api/staticClient.js`(동일 구현), `backend/services/scorer.py`
- 공통 함수 추가:
  ```python
  def loan_cap(price: int) -> int:        # 만원
      if price <= 150000: return 60000
      if price <= 250000: return 40000
      return 20000
  ```
  `max_loan = min(ltv_limit, dsr_limit, loan_cap(price))`
- 스트레스 DSR: `stress_rate = interest_rate + 3.0`(수도권) 로 DSR 심사, 실제 납입은 `interest_rate`로 표시. UI에 "심사 DSR(스트레스 +3.0%p)"와 "실제 월 납입"을 분리 표기.
- `binding_factor`에 `LIMIT` 추가.
- **3곳 중복 해소**: 계산식은 `simulator.py` 한 곳에 두고, 프론트는 `regionRules.js`에 동일 로직을 두되 **상호 참조 주석 + 회귀 테스트 표**로 일치를 강제한다(정적 배포에는 파이썬을 못 쓰므로 완전 단일화는 불가).

#### 12-2-C. 회귀 테스트(수기 표라도 필수)
`backend/tests/test_simulator.py`(없으면 생성, pytest 추가) 또는 `scripts/verify_rules.py`:

| 케이스 | 입력 | 기대 |
|---|---|---|
| 기흥 9.7억 무주택 | price 97,000 / cash 45,000 / income 20,000 / 5.1% / 30년 | LTV 40% → 대출 **38,800**, 필요현금 **58,200**, DSR 한도 미구속 |
| 기흥 9.7억 1주택 | is_no_home=false | LTV 0% → 대출 **0** |
| 분당 15억 | price 150,000 | 대출 ≤ **60,000**(한도 캡) |
| 분당 20억 | price 200,000 | 대출 ≤ **40,000** |
| 처인 5억 무주택 | — | LTV 80%(규제 재확인 후) |

프론트·백엔드 두 구현이 같은 입력에 같은 출력을 내는지 위 표로 대조한다.

**수용 기준**
- [ ] 앱 예산계산기에서 기흥구 선택 시 "LTV 40%" 표기, 최대 매수가가 7억대
- [ ] 9.7억 시나리오 필요현금 5억 8,200만 원(+취득세) 표시
- [ ] 1주택 선택 시 대출 0 안내
- [ ] 위 5케이스 통과 로그를 완료 보고에 첨부

**커밋**: `fix(v1.7.1): 기흥구 규제·LTV 40% 및 대출한도·스트레스 DSR 반영 (Phase 12-2)`

---

### 12-3. 매수 의사결정 기능 (P1) — 기흥역세권 실수요 맞춤

> 12-1로 데이터가 살아난 뒤 진행한다. 각 기능은 독립 커밋·독립 페이지로 만들고, 실패해도 기존 화면을 깨지 않게 한다.

#### 12-3-A. 전세가율·갭 분석 (데이터 확장)
- `backend/services/molit.py`에 전월세 API(`RTMSDataSvcAptRent`) 수집 추가 → `Rent` 모델(complex_id, unit_type_id, deposit, monthly_rent, deal_date, floor, area), `collect_rent` 스크립트.
- `export_static`이 `rent_<lawd>.json` + `meta.json`의 `rent_latest_date` 출력.
- 파생 지표(단지·평형, 최근 6개월 중위값):
  - `jeonse_price`(월세 0건의 보증금 중위), `jeonse_ratio = jeonse / sale`, `gap = sale - jeonse`, `required_cash_for_gap = gap + 취득세 + 중개보수`
- 화면: 단지 상세 상단에 `전세가율 62% · 갭 3.6억 · 갭투자 필요현금 4.3억` 3-스탯 카드.
- **검증**: 기흥역더퍼스트푸르지오 84㎡에서 전세 6.8억 / 매매 9.7억 → 전세가율 70.1% 표시(2026-11-24 실거래 기준).

#### 12-3-B. 매수 vs 보유(월세/전세) 손익분기 계산기 — `/hold-vs-buy`
- 입력: 매매가, 자기자본, 대출금리, 예금금리, 현재 월세, 보증금, 기간(1~3년), 취득세율.
- 출력:
  - 즉시 매수 연간비용 = 대출이자 + (취득세+중개)상각 − 기대 시세차익(0 가정)
  - 유지 연간비용 = 월세×12 − 예금이자(세후 15.4%)
  - **손익분기 집값**(세전/세후) = 매매가 + (매수비용 − 유지비용) 누적
  - 금리 민감도 표(4.5/5.1/6.0%)와 기간별(1·2·3년)
- 구현: `backend/routers/simulator.py`에 `POST /api/simulator/hold-vs-buy`, `frontend/src/pages/HoldVsBuy.jsx`, 정적 모드는 `staticClient`에 동일 함수.
- **검증**: 2026-11-30 사용자가 직접 계산한 케이스(9.7억·자기자본 4.5억·대출 5.2억·5.1%·예금 3.5%·월세 170만·보증금 1억)로 2년 손익분기 **10억 670만 원(세전)** 재현. 오차 ±50만 원 이내.

#### 12-3-C. 층 클러스터 통계
- `Transaction.floor`가 이미 스냅샷에 있다(`[id, unit_type_id, deal_date, price, floor, area]`).
- 단지 상세에 `저층(1~3) / 중층(4~최상위20% 미만) / 로얄(상위 20%)` 3구간 평균가·거래량·전고점 대비, 그리고 "같은 층 최근 5건" 미니 테이블.
- **검증**: 더퍼스트푸르지오 84㎡ 8층 9.7억이 "저층 평균 대비 -N%" 로 표시.

#### 12-3-D. 매물(호실) 트래커 — `/deals`
- 목적: 사용자가 매일 아침 손으로 비교하는 "102동 803호 9.7억" 같은 후보를 앱에 등록·추적.
- 필드: 단지, 동, 호, 층, 향, 전용면적, 호가, 확인일, 중개사(선택), 메모, 체크리스트(등기부등본/전입세대/임대차/일조/하자), 상태(관심/협의/포기).
- 호가 변동 이력(수동 입력) → 스파크라인. localStorage 저장 + 기존 `ProfileModal` JSON 백업에 `deals` 포함.
- 정적 모드 전용(서버 불필요). `App.jsx` 더보기 시트에 추가.
- **검증**: 등록→수정→백업→복원 왕복.

#### 12-3-E. 단지 프로필 보강(수동 큐레이션)
- `frontend/public/data/complex_profiles.json` 신규:
  ```json
  { "17": { "station": "기흥역", "walk_min": 5, "lines": ["분당선","GTX-A"],
            "school": "신갈초", "parking": "1.2대/세대", "shape": "판상형",
            "note": "4~5베이 판상형, 84A/B/C" } }
  ```
- 1차 대상: 기흥역세권 6단지(더퍼스트푸르지오, 센트럴푸르지오, 파크푸르지오, 롯데캐슬레이시티, 더샵, 힐스테이트기흥). **공개 자료로 확인 가능한 값만** 채우고 나머지는 `null`.
- 화면: 단지 상세 상단 "역 5분·분당선/GTX-A·판상형" 태그, 없으면 "미등록".
- **검증**: 6단지 중 최소 3개 프로필 표시.

#### 12-3-F. 서버리스 알림(정적 모드 대체)
- `watch_targets.json`(저장소 커밋, 사용자가 직접 편집 가능) 예:
  ```json
  [{ "complex_id": 17, "unit_type_label": "84", "target_price": 92000, "alert": ["BELOW_TARGET","NEW_LOW_52W"] }]
  ```
- `update_snapshot.py`가 매일 평가해 `alerts.json` 생성(최근 30일, 단지·조건·현재가·달성률).
- 프론트: 하단 탭바 "알림"에 빨간 점, `AlertLog`가 `alerts.json`을 읽어 표시(정적 모드에서도 "발송" 대신 "조건 충족 기록").
- **검증**: 목표가를 현재가 위로 두면 다음 실행에서 1건 생성.

#### 12-3-G. 내 정보 3단계 온보딩
- 파일: `frontend/src/components/ProfileModal.jsx`, `frontend/src/context/ProfileContext.jsx`, `Dashboard.jsx`
- 3단계 위저드: ① 자기자본(억/만원 토글, 기본 억) → ② 연소득(부부합산 체크박스) → ③ 대출 조건(금리 슬라이더 기본 5.0%, 기간 30년 기본, 무주택 기본 선택).
- 완료 시 결과 피드백: `이 조건으로 기흥구 84㎡는 최대 7억 2,500만 원까지 가능합니다` + `내 예산 단지 보기` 버튼.
- `MoneyInput`은 단위를 명시적으로 선택하게 하고 현재 값의 환산(`3.0억`)을 항상 옆에 표시.
- **검증**: 첫 방문 → 3단계 완료 → 대시보드 KPI 3개(보유현금·최대예산·예산적합)가 즉시 채워짐.

**커밋**: 기능별로 `feat(v1.8.0): ...`, 각 단계 README 기능표·매뉴얼 갱신.

---

### 12-4. 성능·안정성·테스트 (P2)

1. **경량 인덱스** `latest.json` — `{ "17": {"p": 97000, "d": "2026-11-20", "u": {"17": [97000,"2026-11-20"]}} }` 형태. 대시보드·관심단지 하이드레이트가 tx 파일 대신 이 파일 사용 → 초기 로딩 1.2MB → ~40KB. 단지 상세 진입 시에만 tx 파일 로드.
2. **검색 인덱스 분리** — `search_index.json`(id/name/address/dong_code/recent_price만, gzip ~120KB)로 전역 검색 응답 속도 개선.
3. **에러 바운더리** — `App.jsx`에 라우트별 `ErrorBoundary`(스냅샷 파일 누락 시 흰 화면 방지).
4. **빈 상태 정리** — 처인구·미수집 구·알림 없음 문구를 "데이터 없음 + 다음 갱신 안내"로 통일.
5. **`predictor.py` 플랫폼 가드** — `if sys.platform == 'win32':` 안으로 `C:\Temp` 설정 이동, `tempfile.tempdir` 복원.
6. **테스트** — `backend/tests/`에 `test_simulator.py`, `test_scorer.py`, `test_export_static.py`(스냅샷 스키마 검증), `.github/workflows/ci.yml`(push 시 `py_compile` + pytest + `npm run build`).
7. **문서** — README 기능표·매뉴얼을 Phase 12 결과에 맞춰 갱신, `ROADMAP.md` §3에 Phase 12 완료 항목 추가.

**커밋**: `perf(v1.8.1): 경량 인덱스·에러 바운더리·CI 테스트 (Phase 12-4)`

---

## 3. Gemini에게 그대로 주는 프롬프트

PC에서 `git pull --rebase` 후 Antigravity/Gemini CLI에 아래를 붙여넣는다.

**1단계 — 배포 복구만**
```text
AGENTS.md와 REVIEW_AND_ROADMAP.md를 먼저 읽어줘.
REVIEW_AND_ROADMAP.md의 12-0(배포 복구 및 검증)만 수행해줘.
코드는 건드리지 말고, 워크플로 실행 → 라이브 번들 버전 확인 → 모바일 체크리스트 7개 결과를 보고해줘.
```

**2단계 — 데이터 파이프라인**
```text
@REVIEW_AND_ROADMAP.md 12-1을 순서대로 진행해줘.
12-1-A(페이지네이션) → 12-1-B(신선도 배지) → 12-1-C(예측 배치) → 12-1-E(뉴스 임계값) → 12-1-F(관측성)까지.
12-1-D(처인구 백필)는 MOLIT_API_KEY 시크릿이 등록된 뒤에 실행하고, 등록 전이면 코드만 준비해두고 사용자에게 등록 절차를 안내해줘.
각 항목 끝에 검증 결과를 표로 남기고, 마지막에 버전·커밋 해시를 보고해줘.
```

**3단계 — 규제 정확성**
```text
@REVIEW_AND_ROADMAP.md 12-2를 진행해줘.
기흥구 41463을 투기과열·조정, LTV 40%/0, is_tohe true로 고치고, 대출한도 캡과 스트레스 DSR을 반영해줘.
12-2-C 회귀 테스트 5케이스를 반드시 통과시켜줘. 나머지 5개 구는 공식 출처로 확인되는 것만 고치고, 확인 안 되면 verified:false로 남겨줘.
```

**4단계 — 의사결정 기능**
```text
@REVIEW_AND_ROADMAP.md 12-3을 A→F 순서로 하나씩 진행해줘.
각 기능은 독립 커밋으로 만들고, 화면이 완성될 때마다 npm run build 통과를 확인해줘.
전세가율(12-3-A)과 손익분기(12-3-B)는 기흥역더퍼스트푸르지오 84㎡ 실제 수치로 검증 결과를 보여줘.
```

**금지 사항(모든 단계 공통)**
- `.env`, `database.db`, 실제 API 키·토큰을 커밋하지 않는다.
- `frontend/public/data/*.json`을 손으로 편집해 수치를 맞추지 않는다(반드시 스크립트로 생성).
- 기존 `README.md`의 기능 설명을 지우지 않는다(추가·수정만).
- 규제·금리 수치를 추측으로 넣지 않는다. 출처를 코드 주석에 남긴다.
- `git push --force` 금지.

---

## 4. 사용자만 할 수 있는 일 (Gemini가 대신 못 함)

| 항목 | 방법 | 이유 |
|---|---|---|
| `MOLIT_API_KEY` 시크릿 등록 | GitHub 저장소 → Settings → Secrets and variables → Actions → New repository secret | 공공데이터포털 키는 사용자 계정 자산 |
| 라이브 배포 승인(선택) | 위 12-0 명령 실행 또는 Actions UI | 공개 사이트 상태 변경 |
| 전월세 API 활용신청 | 공공데이터포털에서 "국토교통부_아파트전월세 실거래자료" 활용신청(같은 키로 사용 가능) | 12-3-A 선행 조건 |
| 단지 프로필 검수 | 12-3-E에서 자동 채운 역거리·학군이 실제와 맞는지 | 현장·주민 정보 |

---

## 5. 검증 명령 치트시트
```bash
# 1) 백엔드 문법
cd backend && python -m py_compile main.py scripts/*.py services/*.py routers/*.py

# 2) 규제·대출 회귀 (12-2)
python - <<'EOF'
import sys; sys.path.insert(0,'backend')
from services.simulator import simulate
r = simulate(property_price=97000, cash=45000, annual_income=20000,
             existing_monthly=0, is_no_home=True, interest_rate=5.1,
             loan_period=30, region_code='41463')
print(r)   # ltv_pct 40, max_loan 38800, required_cash 58200 기대
EOF

# 3) 스냅샷 신선도
python - <<'EOF'
import json, datetime
m = json.load(open('frontend/public/data/meta.json'))
print(m['last_collected_at'], m['data_stale_days'] if 'data_stale_days' in m else 'NO FIELD')
print('preds', len(json.load(open('frontend/public/data/predictions.json'))))
EOF

# 4) 프론트 빌드
cd frontend && npm run build

# 5) 배포 확인
curl -s https://hyosungkwon.github.io/sweethome/ | grep -o 'assets/[^"]*\.js'
gh run list -R hyosungkwon/sweethome -L 3

# 6) 스냅샷 회귀(거래 건수 감소 금지)
python - <<'EOF'
import json, glob
print(sum(len(v) for f in glob.glob('frontend/public/data/tx_*.json')
          for v in json.load(open(f)).values()))
EOF
```

---

## 6. 결정이 필요한 사항 (Gemini는 임의 결정 금지, 사용자 확인)

1. **예측 모델**: CI에서 경량 선형+계절(권장, 3초) vs Prophet(정확도↑, 설치·실행 5~10분). → 기본 경량, 필요 시 로컬 Prophet.
2. **전월세 수집 범위**: 6개 구 전체 vs 기흥구만. → API 호출량 고려해 기흥·수지·분당 우선 권장.
3. **매물 트래커 저장**: localStorage(간단, 기기별) vs 저장소 파일(공유, 커밋 필요). → localStorage + JSON 백업 권장.
4. **알림 채널**: 정적 모드는 `alerts.json`(앱 내 표시)만 가능. 카카오톡/이메일 푸시는 외부 서비스 가입 필요.
5. **나머지 5개 구 규제값**: 공식 지정 현황 확인 후 확정. 확정 전에는 `verified:false`로 두고 UI에 "확인 필요" 표시.

---

## 7. 기능 개선 필요사항 & 신규 기능 추천 (정본: `FEATURE_IDEAS_AND_IMPROVEMENTS.md`)

> 36개월(3년) 수집 전환(`v1.6.1`)에 맞춰 개선 7건·신규 기능 8건을 정리한 문서다. **12-3(의사결정 기능)의 실행 항목은 이 문서 B를 기준으로 하며, 아래 목록과 겹치면 B 문서가 우선한다.**

| 구분 | 항목 | 우선순위 | 한 줄 요약 |
|---|---|---|---|
| A-1 | 36개월 수집·현황 UI 정합성 | P0 | 기간 필터 기준일·진행률 집계·매뉴얼 문구를 36개월 기준으로 통일 |
| A-2 | 정적 스냅샷 예측 생성 | P0 | `update_snapshot.py`에 경량 예측 배치 추가 → `predictions.json` 3건 → 200건+ |
| A-3 | 기흥구 LTV 40%·대출한도·스트레스 DSR | P0 | 9.7억 매수 시 대출 6.79억 → 3.88억으로 정정 |
| A-4 | 해제 신고·직거래 필터링 | P0 | `cdealType`·`dealingGbn` 파싱 → 시세 왜곡 방지 |
| A-5 | 국토부 API 페이지네이션 | P1 | 1,000건 초과 월 누락 방지 — **이번 재수집에서 5개 (구·월) 잘림 확인** |
| A-6 | 뉴스 impact 임계값 불일치 | P2 | `7+` → `4+`(실측 최대 4.0) |
| A-7 | 성능·계산 중복·CI 테스트 | P2 | `latest.json` 경량 인덱스, 계산 정본 1곳화, pytest |
| B-1 | 전세가율·갭 분석 | P1 | 전월세 API 연동, 갭 매수 필요현금까지 |
| B-2 | 급매 탐지·할인율 배지 | P1 | 직전 3개월 중위가 대비 -N% 배지 |
| B-3 | 층수 구간별 시세 | P1 | 저/중/고층+로얄층 평균·프리미엄 |
| B-4 | 내 조건 맞춤 필터 | P1 | 현금·LTV·면적·층·할인율을 URL로 재현 |
| B-5 | 단지 메타 보강 | P1 | 1,042개 전부 `total_units` 없음 → 세대수·역거리·향 |
| B-6 | 전고점 회복률·거래량 히트맵 | P2 | 36개월 시계열 시각화 |
| B-7 | 매수 vs 보유 손익분기 | P2 | 월세 170만 케이스 재현 검증 |
| B-8 | 매물(호실) 트래커 | P2 | 102동 803호 후보·체크리스트 관리 |

**실행 순서 권장**: A-3 → A-5/A-4 → A-1/A-2 → B-2 → B-3 → B-1(사용자 전월세 API 승인 후) → B-5 → B-4 → 나머지.

---

## 부록 A. 이 리뷰에서 실제로 확인한 값 (재현 가능)

| 파일/대상 | 확인값 | 확인 방법 |
|---|---|---|
| `frontend/public/data/meta.json` | `exported_at 2026-12-03 03:16`, `last_collected_at 2026-06-30 10:45`, 868단지/52,340건/250뉴스 | 파일 직접 |
| `complexes.json` | 최대 `recent_date 2026-07-03`, 350.7KB, 868개(수지253·기흥237·분당194·중원93·수정91) | Python 집계 |
| `predictions.json` | 1,006B, 키 `36:37`(보통, pred_12m 149,460, 2026-06-30), `183:296`(보통, 120,535, 2026-07-02), `342:889`(불가) | 파일 직접 |
| `meta.sample_watchlist` | `492:1085`, `154:266`, `322:614` — predictions 키와 불일치 | 파일 직접 |
| `news.json` | 250건, 2026-06-29~07-03, impact `0(90)/3(1)/4(159)`, 최대 4.0 | Python 집계 |
| `tx_*.json` 월 최대 건수 | 분당 952(2025-09), 기흥 973(2026-01), 수지 950(2025-06) | Python 집계 |
| 라이브 번들 | 리뷰 시점 `/sweethome/assets/index-COfj6lSL.js` → `v1.3.0` → 복구 후 `index-pCkbbw4e.js` → `v1.6.0` | curl |
| Pages deployment | 리뷰 시점 `8234324781`(`4a8c0a1`, 03:22 KST) → 복구 후 `f2e06e3`(04:19 KST) | GitHub API |
| `803cd3c` | push 2026-12-02T19:08:38Z, check-runs 0 | GitHub API |
| 스냅샷 워크플로 실행 | `46949817221` (04:16 KST, 36s, success) — 로그에 `MOLIT_API_KEY:` 빈 값, `[MOLIT] … 건너뜁니다`, `[Hydrate] 예측 3건` | `gh run view --log` |
| GitHub 장애 | "Incident with Webhooks and Actions", 2026-12-02T16:26:01Z, monitoring | githubstatus.com API |
| `region_rules.py` 41463 | `일반 / ltv_no_home 70 / ltv_1home 60 / is_tohe False` | 파일 직접 |
| 기흥구 규제 | 2026-07-01 투기과열지구·조정대상지역, 07-05~2027-12-31 토허구역, 무주택 LTV 40%, 15억 이하 대출한도 6억 | 국토부 공고 2026-883, 보도자료 2026-06-30, 금융위 점검회의 보도 |
| 모바일 스크린샷 | 2026-12-03 04:10 촬영, v1.3.0 레이아웃과 일치 | 첨부 이미지 대조 |

---

*작성: 2026-12-03 · 기준 커밋 `803cd3c`→`f2e06e3` · 다음 갱신: Phase 12-1 완료 후*
