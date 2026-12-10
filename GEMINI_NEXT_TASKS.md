# GEMINI_NEXT_TASKS.md — SweetHome 다음 작업 지시서

> **읽는 사람**: PC에서 Antigravity(`agy`) / Gemini CLI로 이 저장소를 구현하는 작업자.
> **먼저 읽을 것**: `AGENTS.md`(버전·검증·보안 규칙, 충돌 시 이 문서보다 우선) → `README.md` → `PHASE13_NEXT_PLAN.md`(Phase 13 실행 계획, **A-1~B-4 전부 완료**) → 이 문서.
> **작성 기준**: 2026-12-10 06:20 KST · `v1.23.0` · 라이브 <https://hyosungkwon.github.io/sweethome/>
> **갱신(2026-12-10)**: 작업 9 전체(**9-1~9-7**: 6단지+기흥구 확장 18단지 총 24단지 네이버 매매·전세·월세 호가 동시 수집 · `select_expansion_complexes.py` · `list_<lawd>_rent.json`/`list_<lawd>_b.json` 분할 · 텔레그램 전세 요약 1줄 · `RentBoard` & `#district-jeonse-board` · PC 러너 `PT20M` 재등록 · 실수집 24/24 성공)를 **`v1.23.0`**으로 완료했다. (후보 20건 중 네이버 검색 미확인 2건 `79` 금화마을4단지주공그린빌 · `45` 휴먼시아물푸레마을3단지는 자동 매칭 금지 원칙에 따라 `enabled:false` 보류)
> **작업 순서**: **작업 1~9 완료 → 지금은 작업 10(10-A → 10-B)**. 작업마다 `git pull --rebase` → `pytest` → `npm run build` → 커밋 → `git push origin main`.
> **PC에서 붙여넣을 한 줄**: `D:\Hyosung\sweethome 폴더에서 git pull 후 GEMINI_NEXT_TASKS.md 작업 10-A(24단지 통합 스크리너)를 구현하고 pytest·npm run build·impeccable 0건·390px 넘침 0을 통과해 v1.24.0으로 push해줘`
> **주의**: `.github/workflows/*.yml` 은 **PC에서만** 푸시할 수 있다(Pickle 403). 작업 9는 **워크플로를 고치지 않는다**(PC 러너와 config·코드만).

---

## 🧮 작업 10. 24단지 통합 스크리너 + 호가 변동 이력·알리미 고도화 (2026-12-10 신설 · **P0 · 지금 할 작업**)

> **왜 필요한가**: 작업 9로 24단지의 매매·전세·월세 호가가 매일 쌓이는데, **한눈에 비교할 화면이 없다**. 대시보드 `#district-jeonse-board`는 24단지를 카드로 보여 주지만 정렬·필터가 없고, `ComplexCompare`는 3단지만, `DistrictCompare`는 지역(구) 단위다. 사용자는 “기흥구에서 **갭이 가장 작고 전세가율이 높은 단지**, 이번 주 **호가가 내려간 단지**”를 매일 손으로 찾는다. 그리고 호가는 매일 바뀌는데 **변동 이력이 남지 않아** “이 단지가 올랐는지 내렸는지”를 말할 수 없다.
>
> **시간 상한(반드시 지킬 것)**: 10-A·10-B는 **각각 10~20분** 안에 끝나야 한다(pc-runner 제한 30분). 시간이 모자라면 **정렬 옵션·차트를 먼저 줄이고**(데이터·계약·테스트·문서는 유지) 남긴 항목을 §10-남은 일에 적고 커밋한다. **테스트와 검증은 줄이지 않는다.**

### 10-0. 무엇을 만들고 무엇을 만들지 않는가 (경계)

| 구분 | 만든다 | 만들지 않는다 |
|---|---|---|
| 화면 | `/#/screener` 라우트(새 페이지 1개) + 대시보드·지역탐색에서 **링크만** | **모바일 탭바 5개 유지** — 탭 추가 금지 |
| 지표 | 매매 호가 중위 · 전세 호가 중위 · 갭(호가) · 전세가율(호가) · 월세 중위/월세 수익률 · 실거래 3개월 중위 · 호가-실거래 괴리 · 신규/인하/소멸/급매 | 실거래 전세 API(403) 호출 변경 · 84㎡ 외 평형 · 오피스텔·상가·분양권 · 6개 구 확장 |
| 이력 | `listings_history.json` — **하루 1점, 최근 60일**, 단지별 매매/전세/월세 중위·건수 | 매물 단위 전체 스냅샷 저장(용량) — 매물 단위는 기존 `list_<lawd>_b/rent.json`의 `first_seen`/`prev_*`로 충분 |
| 알림 | 기존 `LISTING_PRICE_CUT`·전세 요약 **문구 고도화**(인하 폭·재등장·등록일·전세가율 변화) | **새 알림 유형 추가 금지**(`LISTING_JEONSE_SHIFT` 등) — 전세가율 변화는 기존 줄에 1줄로 붙인다 |
| 계산 | `전세가율(호가)`·`갭(호가)`를 **호가 끼리만** 계산 | 호가와 실거래를 한 숫자로 섞기(필드·라벨 분리 유지) · 표본 3건 미만 추정 |

**역할 분담(그대로)**: 코드·테스트·수집 스크립트 = PC Gemini · **`.github/workflows/*.yml` 수정 금지** · 호가 실수집은 기존 `collect_listings_playwright.py`만 사용(403/429 우회·자동 이름 매칭 금지).

---

### 10-A. [P0] 24단지 통합 스크리너 — `#/screener` (v1.24.0 · **✅ 완료**)

**목표 한 줄**: “기흥구 24단지를 **매매가·갭·전세가율·월세 수익률**로 한 화면에서 정렬하고 거르는” 표를 만든다. **새 계산은 없다** — `listings_index.json`의 이미 계산된 값을 읽어 정렬·표시만 한다.

**데이터 계약(그대로 쓸 것 — 서버·스크립트 변경 없음)**
- 입력: `frontend/public/data/listings_index.json` 하나.
  - 단지: `complexes[id]` → `complex_name` · `median_asking` · `count` · `tx_median_3m` · `tx_median_3m_count` · `ask_gap_pct` · `bargain_count` · `new_count` · `cut_count` · `removed_count` · `as_of` · `watch` · `jeonse_ratio_asking_pct` · `gap_asking_manwon`
  - 전세: `rent.jeonse{count, median_deposit}` · 월세: `rent.monthly{count, median_deposit, median_monthly_rent}`
- **파생 규칙(스크리너 전용 · JSON에 저장하지 않는다)**
  1. `jeonse_median = rent.jeonse.median_deposit` (count < 3이면 `null`)
  2. `gap_manwon = median_asking − jeonse_median` (둘 중 하나라도 `null`이면 `null`). **`gap_asking_manwon`이 있으면 그것을 우선**하고, 두 값이 100만원 넘게 다르면 `console.warn` 없이 **JSON 값**을 쓴다(단일 소스).
  3. `jeonse_ratio_pct` = `jeonse_ratio_asking_pct`(있으면) 아니면 `jeonse_median/median_asking×100` 반올림 0.1
  4. `monthly_yield_pct` = `median_monthly_rent×12 / median_asking × 100` (월세 `count ≥ 3`, 두 값 존재할 때만). **보증금은 수익률에 넣지 않는다**(주석으로 명시).
  5. **표본 부족은 `null`** + 사유 문구: `전세 호가 표본 부족(2건)` · `월세 호가 없음` · `실거래 3건 미만`

**구현**
- `frontend/src/utils/screenerRows.js` (신규 · 순수 함수 · React import 금지):
  ```js
  export function buildScreenerRows(listingsIndex, opts = {}) // → { rows, summary }
  export function sortRows(rows, sortKey)                      // 'asking_asc|asking_desc|gap_asc|gap_desc|ratio_desc|yield_desc'
  export function filterRows(rows, filter, favoriteIds)        // 'all|fav|jeonse_ok|bargain|cut'
  export function toCsv(rows)                                   // BOM 포함 UTF-8, 12컬럼
  ```
- `frontend/src/pages/Screener.jsx` (신규):
  - 상단 요약 3칸: `24단지` · `전세가율 중위 54.2%`(표본 있는 단지만) · `갭 중위 4.3억`
  - 정렬 세그(6개) + 필터 칩(5개) — 칩·버튼 최소 44px
  - **390px: 카드 리스트 2줄** — ① `기흥역더퍼스트푸르지오 ☆` ② `매매 11.0억 · 전세 6.7억 · 갭 4.3억 · 전세가율 60.9%` + 3번째 줄 `월세 25/120 · 수익률 1.3% · 급매 2` (없으면 그 항목 자체를 뺀다)
  - **640px 이상: 표** — 단지·매매·전세·갭·전세가율·월세·수익률·실거래 3개월·괴리·변동·기준일
  - 누르면 `#/complex/<id>`로 이동 · **즐겨찾기 별은 정적 watchlist(`api.getWatchlist()` / localStorage `sweethome_static_watchlist_v1`)를 쓴다**(`ProfileContext`에는 즐겨찾기가 없다 — 프로필은 예산·소득만 담당). watchlist 호출이 실패하면 `listings_index.json`의 `watch: true`(관심 6단지)만 표시하고 별은 숨긴다(콘솔 에러 0).
  - `[CSV 내보내기]` (브라우저 생성 · 서버 없음 · localStorage 저장 없음)
  - 빈 상태: `이 지역 단지 데이터가 아직 없습니다 — 07:05 수집 후 채워집니다.`
- `frontend/src/App.jsx`: `<Route path="/screener" element={<Screener />} />` 추가(**NAV_ITEMS에는 넣지 않는다**).
- 진입 링크 2곳: ① 대시보드 `#district-jeonse-board` 헤더 오른쪽 `24단지 표로 보기 →` ② `Explorer`의 지역 카드 하단 `단지 표로 보기`.
- sticky 첫 열/헤더는 만들지 않는다(모바일 가로 스크롤 금지 — 표는 640px 이상에서만, 그 이하 카드).

**테스트 `backend/tests/test_listings_screener_contract.py` (신규)**
- `listings_index.json` 로드 → **24단지 전부** `complex_name`·`median_asking`·`rent` 키 존재
- 전세 `count < 3`인 단지는 `rent.jeonse.median_deposit is None` 이거나 스크리너 규칙상 `null` 대상임을 확인(둘 중 하나 — 실제 데이터 기준으로 단정)
- `jeonse_ratio_asking_pct ≈ round(median_deposit/median_asking×100, 1)` (표본 있는 단지 3곳 이상)
- `gap_asking_manwon ≈ median_asking − median_deposit` (±1만원, 표본 있는 단지)
- `as_of`가 `YYYY-MM-DD` 형식 · `watch`는 bool

**수용 기준**
- [x] `/screener` 390×844·360×800·1280×800에서 **가로 넘침 0** · 콘솔 에러 0 (`v1.24.0`)
- [x] 정렬 6종·필터 5종이 실제로 행을 바꾼다(Playwright로 2종 이상 확인) · 표본 부족 단지가 `—`와 사유 문구로 표시 (`v1.24.0`, 정렬 6종·필터 5종 전건 확인)
- [x] `cd frontend && npm run build` 성공 · `npx impeccable detect frontend/src/` exit 0 · `npx impeccable detect --viewport 390x844 http://localhost:5173/#/screener` exit 0 · `1280x800` `/#/screener` exit 0 (`v1.24.0`)
- [x] `pytest -v backend/tests/` 전건(기존 84 + 신규 ≥4) (`v1.24.0`, 기존 84 + 신규 5 = 89건 전건 통과)
- [x] CSV 12컬럼 · BOM · 24행(필터 없을 때) (`v1.24.0`, `sweethome-screener-2026-12-10.csv` 실측 확인)
- [x] 버전 `v1.24.0`(`frontend/src/constants/appVersion.js` · `backend/main.py`) · `README.md` 기능 목록·변경 이력 · `ROADMAP.md` 갱신 (`v1.24.0`)

**하지 말 것(10-A)**
- `frontend/public/data/*.json` 수동 편집 · 새 JSON 파일 생성(이번엔 `listings_index.json`만 읽는다)
- NAV_ITEMS(하단 탭) 수정 · 새 알림·새 API · `.github/workflows/*.yml`
- 표본 3건 미만을 0%·중위 0으로 채우기

---

### 10-B. [P0] 호가 변동 이력 + 알리미 고도화 — `listings_history.json` · 대시보드 변동 카드 (v1.25.0 · **✅ 완료**)

**목표 한 줄**: “이번 주에 **새로 나온 매물·내린 매물·사라진 매물·다시 나온 매물**이 몇 건이고, 전세가율이 얼마나 움직였나”를 **이력으로** 보여 주고, 알림 문구에 그 사실을 1줄씩 붙인다.

**① `listings_history.json` (신규 · `frontend/public/data/`)**
```json
{"schema":1,"generated_at":"2026-12-10 07:12","unit_area":84,
 "days":[{"as_of":"2026-12-10","complexes":{"1040":{
   "sale":{"count":28,"median_asking":110000},
   "jeonse":{"count":3,"median_deposit":67000},
   "monthly":{"count":0,"median_deposit":null,"median_monthly_rent":null},
   "bargain_count":2,"jeonse_ratio_asking_pct":60.9}}}],
 "summary":{"latest":"2026-12-10","days":14}}
```
- **하루 1점**: 같은 `as_of`가 이미 있으면 **덮어쓴다**(중복 금지). 최근 **60일**만 유지(오래된 날부터 버린다).
- 단지 키 집합은 `listings_index.json`의 `complexes`와 같다(24단지). 값이 없으면 `null`(0으로 채우지 않는다).
- 생성 위치: `backend/scripts/collect_listings_playwright.py`가 `listings_index.json`을 쓴 **직후** 같은 함수에서 append(별도 스크립트·별도 실행 없음). 실패해도 수집 결과는 남긴다(이력 실패는 경고 로그 1줄).
- `backend/scripts/export_static.py`가 `frontend/public/data`를 그대로 복사한다면 추가 작업 없음 — 아니면 포함 목록에 1줄 추가.

**② 재등장·변동 감지 (기존 필드만 사용)**
- `relisting`: 같은 `listing_id`가 **14일 이내** 사라졌다가 다시 나타나면 `true`. 기존 `first_seen`·`last_seen`·`status`(유지/신규/소멸)·`days_on_market`을 쓴다(새 크롤링 없음).
- 알림 항목에 다음 키를 **추가**한다(기존 키 유지): `change_amount`·`change_pct`(이미 있음), `relisting`(bool), `days_on_market`(int), `jeonse_ratio_pct`·`jeonse_ratio_prev_pct`·`jeonse_ratio_delta_pct`(전세 줄에만).

**③ 알림 문구 고도화 (`backend/scripts/notify_alerts.py`)**
- `LISTING_PRICE_CUT` 줄: `… ▼1,500만 (-1.4%) · 재등장 · 등록 12일` (값이 없으면 그 조각을 뺀다 — `—`로 채우지 않는다)
- 전세 요약 줄(작업 9-3): `전세가율 60.9% (전주 58.2%, +2.7%p)` — **직전 점이 없으면 괄호를 뺀다**
- **새 알림 유형·새 토픽 없음** · 중복 방지 키는 기존 `listing_id + 가격` 규칙 유지(가격이 바뀌면 새 알림 1회)
- `python backend/scripts/notify_alerts.py --dry-run`으로 문구 확인(발송 없음)

**④ 대시보드 `#listing-changes-card`**
- 4칸: `신규 N` · `인하 N` · `소멸 N` · `재등장 N` (최근 7일 합계, 데이터 없으면 `—`)
- `가장 큰 인하 3건`: `기흥역더퍼스트푸르지오 84㎡ 11.2억 → 10.8억 (−4,000만)`
- `전세가율 14일` 스파크라인(관심 6단지 중 데이터 있는 곳만, SVG 1개 · 외부 라이브러리 추가 금지)
- 카드 링크: `스크리너에서 보기 →`(10-A 라우트)
- 390px 1열 · 44px 터치 · 가로 넘침 0

**테스트 `backend/tests/test_listings_history.py` (신규)**
- append: 같은 `as_of` 2번 → 점 1개(덮어쓰기) · 70일 넣으면 60일만 남고 최신이 앞
- `null` 유지: 월세 0건 단지 → `median_monthly_rent is None`
- 재등장 판정: last_seen 10일 전 → `True` · 20일 전 → `False`
- 전세가율 변화: 직전 점 없음 → `delta is None` · 있고 3%p 차이 → `+3.0`
- 알림 문구: 인하 폭·재등장·등록일 조각이 **값이 있을 때만** 붙는다(3케이스)

**수용 기준**
- [ ] `pytest -v backend/tests/` 전건(기존 + 신규 ≥5) · `python -m py_compile backend/scripts/*.py`
- [ ] `npm run build` 성공 · Playwright 390×844 `/#/`·`/#/screener` 가로 넘침 0 · 콘솔 0
- [ ] `npx impeccable detect frontend/src/` + 390/1280 라이브 스캔 exit 0
- [ ] `notify_alerts.py --dry-run` 출력에 새 조각이 보이고 **중복 발송 0**
- [ ] `listings_index.json`·`list_*.json` 스키마 변경 없음(추가 키만) · 기존 `bargains.json` 호환
- [ ] 버전 `v1.25.0` · `README.md`·`ROADMAP.md` 갱신 · 커밋 분할(① 이력+감지 ② 알림 문구 ③ 대시보드 카드 ④ 문서·버전)

**하지 말 것(10-B)**
- `.env` · 토큰 · 실제 텔레그램 발송(항상 `--dry-run`)
- 크롤링 규칙 변경·요청 수 증가·429 우회 · `.github/workflows/*.yml`
- 과거 호가를 **추정해** 채우기(이력은 수집한 날부터만 쌓인다)

---

### 10-남은 일 (다음 후보 · 이번 큐에 넣지 않았다)
- 스크리너에 **대출 이자·취득세 포함 ‘실부담’ 열**(대출·예산 계산기 로직 재사용 — 계산 단일 소스 정리 후)
- 전세가율 **이상 신호**(전주 대비 ±5%p) 전용 알림 — 소유자가 소음 허용 범위를 정한 뒤
- 매물 사진·임장 기록(`/deals`)과 스크리너 연결
- 24단지 → 6개 구 확장(C단계)은 실거래 전세 API(403) 해소 후
- (10-B 후속) `#listing-changes-card` · 전세가율 스파크라인은 이력이 1일분(2026-12-10)뿐이라 현재 점 1개·첫날 `신규` 건수가 전체 매물 수로 표시됨 — 7일 누적 후 첫날(기준선) `신규` 제외 여부 재검토, 실제 인하·재등장 발생 시 텔레그램 문구 라이브 확인

---

## 🏠 작업 9. 전월세 호가 동시 수집 — 호가 기준 전세가율·갭 + 기흥구 15~20단지 확장 (2026-12-09 신설 · **✅ 완료 `v1.23.0`**)

> **왜 필요한가**: 사용자는 매수 판단에서 “매매 호가와 전세 호가의 갭(=매수 후 전세로 돌릴 때 부담)”을 매일 손으로 비교한다. 지금 앱은 **매매 호가만** 모으고, 전세가율은 **국토부 전세 실거래**가 있어야 계산되는데 그 API가 `403`(활용신청 대기)이라 `total_rents 0`이다. 그래서 **네이버 전세·월세 호가를 같은 실행에서 같이 모아** `전세가율(호가)`·`갭(호가)`를 자동 계산한다. 단, **호가와 실거래를 절대 한 숫자로 섞지 않는다**(표기·필드·화면 모두 분리).

### 9-0. 무엇을 만들고 무엇을 만들지 않는가 (경계)

| 구분 | 만든다 | 만들지 않는다 |
|---|---|---|
| 데이터 | 네이버 **전세(B1)·월세(B2) 호가**를 매매(A1)와 같은 실행에서 수집 | 공공데이터포털 전월세 실거래 API 호출 변경(활용신청 전까지 그대로 `total_rents 0`) |
| 계산 | `전세가율(호가) = 전세 호가 중위 / 매매 호가 중위` · `갭(호가) = 매매 호가 중위 − 전세 호가 중위` | 실거래 전세가율(`jeonse_ratio`)·갭(`gap`) 필드 변경 — **기존 실거래 계산은 그대로 둔다** |
| 화면 | 단지 상세 `전월세 호가` 섹션 · 대시보드 `기흥구 전세가율 보드` | 새 라우트·새 탭 추가(모바일 탭바 5개 유지) |
| 알림 | 기존 매물 알림 첫 줄에 **전세 요약 1줄** | 새 알림 유형(`LISTING_JEONSE_*`) 추가 — 소음 방지로 **이번에는 만들지 않는다** |
| 범위 | 기흥역세권 6단지 + 기흥구 84㎡ 거래량 상위 **15~20단지(최소 12)** | 6개 구 전체(C단계) · 84㎡ 외 평형 · 오피스텔·상가·분양권 |

---

### 9-1. [P0] 데이터 계약 — 필드·파일을 먼저 고정한다

**① `config/listing_sources.json`에 거래 유형과 단지별 페이지 예산을 추가한다(기존 키는 유지).**
```json
{
  "trade_types": {
    "sale":    {"naver": "A1", "label": "매매", "default_pages": 2},
    "jeonse":  {"naver": "B1", "label": "전세", "default_pages": 1},
    "monthly": {"naver": "B2", "label": "월세", "default_pages": 1}
  },
  "request_policy": {
    "max_pages_per_complex": 3,
    "max_requests_total": 160,
    "max_seconds_total": 900,
    "delay_seconds": 2.5,
    "consecutive_block_abort": 3
  },
  "sources": {
    "1040": { "...": "기존 그대로", "watch": true, "pages": {"sale": 3, "jeonse": 2, "monthly": 2} },
    "17":   { "...": "기존 그대로", "watch": true, "pages": {"sale": 3, "jeonse": 2, "monthly": 2} }
  }
}
```
- `watch: true` = 대시보드 배지·기존 6단지. 확장 단지는 `watch: false`.
- `pages`가 없으면 `trade_types.*.default_pages`를 쓴다.
- **예산 검산(그대로 지킬 것)**: 6단지(3+2+2=7요청/단지) = 42 + 6회 페이지 진입 = 48. 확장 15단지(2+1+1=4요청/단지) = 60 + 15회 = 75. 합계 **123요청 < 160** · 2.5초 간격이면 약 **5분** < 900초. 20단지로 늘리면 143요청 — `max_requests_total 160` 안에서만 허용한다.

**② `frontend/public/data/list_<lawd>_rent.json` (신규 · 전월세 호가 전용)**
```json
{"available":true,"generated_at":"2026-12-10 07:05","source":"naver_land_browser","collected_at":"2026-12-10 07:03","as_of":"2026-12-10","unit_area":84,
 "complexes":{"1040":{"complex_name":"기흥역더퍼스트푸르지오",
   "jeonse":{"count":7,"min_deposit":68000,"median_deposit":72000,"listings":[
     {"listing_id":"24…","trade_type":"jeonse","dong":"102","floor":8,"floor_label":"8층","total_floor":37,"area":84.92,"area_label":"84",
      "deposit":68000,"monthly_rent":0,"prev_deposit":70000,"change_amount":-2000,"change_pct":-2.9,"status":"하락",
      "first_seen":"2026-12-08","last_seen":"2026-12-10","days_on_market":2,"confirmed_date":"2026-12-07","realtor_count":4}]},
   "monthly":{"count":9,"min_deposit":10000,"median_deposit":12000,"min_monthly_rent":95,"median_monthly_rent":110,"listings":[…]}}}}
```
- **단위**: 금액은 전부 **만원 정수**(매매 파일과 동일). `monthly_rent`는 **만원/월**. 전세는 `monthly_rent: 0`.
- **`asking_price`를 쓰지 않는다** — 전월세 레코드는 `deposit`(+`monthly_rent`)만 쓴다. 매매 레코드는 지금처럼 `asking_price`를 쓴다. **두 파일을 서로 합치지 않는다.**
- `listing_id` fallback 해시에 **`trade_type`을 반드시 포함**한다(같은 동·층·면적·보증금이 매매/전세에 동시에 있을 수 있다).
- `status` ∈ `신규`(오늘 처음) / `하락`(보증금 인하 또는 월세 인하) / `상승` / `유지` / `삭제`(7일 뒤 배열에서 제거). `삭제`를 “계약됨”으로 표기하지 않는다(기존 원칙).
- `change_pct`는 **보증금 기준**이다. 월세만 바뀐 경우 `rent_change_amount`·`rent_change_pct`를 추가로 넣고 `status`는 `하락`/`상승`으로만 표기한다.
- `available:false`인 경우 `{"available":false,"reason":"…","generated_at":"…"}`만 쓰고 UI는 “전월세 호가 없음”을 띄운다(추정 금지).

**③ 매매 파일 분할(확장 대응)**
- `list_<lawd>.json` = **`watch:true` 6단지까지만** (지금 73KB 유지).
- `list_<lawd>_b.json` = 확장 단지 매매 매물(기본 2페이지). 15단지 × 약 10건 ≈ 60~110KB.
- `listings_index.json` 각 단지에 `listings_file`(`"list_41463.json"` 또는 `"list_41463_b.json"`)과 `rent_listings_file`(`"list_41463_rent.json"`)을 넣는다. **파일당 250KB 상한**, `listings_index.json`은 **60KB 상한**(넘으면 `rent` 블록을 `rent_summary`로 축약).
- 대시보드는 **`listings_index.json`만** 읽는다(무거운 `list_*` 로드 금지 — 기존 원칙).

---

### 9-2. [P0] 수집기 — 한 세션에서 매매·전세·월세를 같이 받는다

**파일**: `backend/scripts/collect_listings.py`(정규화·인덱스·파일 쓰기 단일 파이프라인) + `backend/scripts/collect_listings_playwright.py`(브라우저 세션).

1. **세션 재사용**: 단지 페이지는 **매매(A1)로 1회만 진입**해 `authorization`·쿠키를 잡고, 같은 페이지에서 `tradeType`만 `A1→B1→B2`로 바꿔 `fetch`한다(페이지 재진입 금지). B1/B2가 `401/403`이면 **그 단지만** 해당 유형 페이지로 1회 진입해 재시도하고, 그래도 실패하면 그 유형만 `stale` 처리한다(전체 중단 금지).
2. **정규화**: `normalize_record(..., trade_type="sale")`로 확장한다.
   - `trade_type`별 가격 필드: 매매=`dealOrWarrantPrc`→`asking_price` · 전세=`dealOrWarrantPrc`→`deposit` · 월세=`dealOrWarrantPrc`→`deposit`, `rentPrc`(없으면 `monthlyRent`)→`monthly_rent`.
   - `monthly_rent`가 숫자가 아니면 `0`. 보증금이 0/없으면 그 레코드는 버린다.
   - `parse_naver_articles(payload, ..., trade_type=…)`로 같은 규칙을 적용한다.
3. **어제 대비**: 이전 `list_<lawd>_rent.json`에서 같은 `listing_id`의 `deposit`·`monthly_rent`를 찾아 `prev_deposit`·`change_*`를 계산한다. 이전 파일이 없으면 `prev_deposit: null`·`status: "신규"`(추정 금지).
4. **부분 실패 격리**: 단지×거래유형 단위로 성공/실패를 기록한다. 실패한 유형은 **이전 파일의 그 유형을 그대로 유지**하고 `stale:true`·`stale_reason`을 붙인다. 나머지는 정상 갱신.
5. **차단 시 중단**: `403/429/캡차`는 우회하지 않는다(기존 원칙). **연속 3단지 차단**이면 실행을 멈추고 `result.partial=true`·`blocked_at`을 남긴다(요청 폭주 금지). 성공한 단지분은 저장한다.
6. **인덱스 계산(단지 단위)** — 표본 3건 미만이면 비율·갭은 `null`(추정 금지).
   - `rent.jeonse` = `{count, min_deposit, median_deposit, prev_min_deposit, prev_count, new_count, cut_count, removed_count, stale, as_of}`
   - `rent.monthly` = 위 + `min_monthly_rent, median_monthly_rent, prev_min_monthly_rent, rent_cut_count`
   - `jeonse_ratio_asking_pct = round(jeonse.median_deposit / sale.median_asking * 100, 1)` (전세 `count>=3` && 매매 `count>=3`)
   - `gap_asking_manwon = sale.median_asking - jeonse.median_deposit` (같은 조건)
   - `rent_basis = {sale_median_asking, jeonse_median_deposit, as_of, source}` — 화면 각주용
   - **기존 `ask_gap_pct`(매매 호가 vs 실거래 매매 중위)와 `jeonse_ratio`(실거래 전세)는 건드리지 않는다.**
7. **출력 파일**: `list_<lawd>_rent.json`(전월세), `list_<lawd>.json`(watch 매매), `list_<lawd>_b.json`(확장 매매), `listings_index.json`(요약). `--dry-run`은 파일을 쓰지 않고 요약만.
8. **CLI 추가**: `--trade-types sale,jeonse,monthly`(기본 전부) · `--complex 1040` · `--source naver|manual|none` 기존 유지. `--source none`은 전월세 파일도 `available:false` 경로를 타는지 검증에 쓴다.

---

### 9-3. [P0] 텔레그램 요약 1줄(새 알림 유형 없음)

- `notify_alerts.py`의 기존 매물 알림 **첫 줄 아래**에 단지별 요약 1줄을 넣는다(최대 3단지, 나머지는 “외 N단지”):
  `· 기흥역더퍼스트 전세 6.8억 · 전세가율(호가) 71% · 갭(호가) 2.8억`
- 전세 표본 3건 미만이면 `전세 호가 표본 부족(2건)`으로만 쓴다. **갭·전세가율을 0으로 채우지 않는다.**
- 실거래 전세(`meta.total_rents`)가 0인 동안은 `(호가 기준)` 표기를 **빼지 않는다**.

---

### 9-4. [P0] 웹 UI

**① 단지 상세 `frontend/src/pages/ComplexDetail.jsx` — `ListingBoard` 아래에 `RentBoard` 신설**
- 상단 토글 `전세 / 월세`(기본 전세). 전환은 로컬 상태만.
- 4스탯: `전세 최저 보증금` · `전세 중위` · `전세가율(호가)` · `갭(호가)`(매매 호가 중위 − 전세 중위). 각 스탯 아래 각주 `표본 N건 · 호가 기준 · 2026-12-10`.
- 표/카드 컬럼: 동 · 층 · 전용 · **보증금** · (월세면 **월세**) · 전일 대비 · 확인일 · 배지(`신규`/`보증금 인하`). 기본 정렬 보증금 오름차순.
- 390px는 **2줄 카드형**(표 아님) · 44px 터치 · `tabular-nums`.
- `available:false` → `전월세 호가 없음 — 매일 07:05 수집(현재 수집 실패/미지원)`. 추정 문구로 채우지 않는다.
- **실거래 전세 비교는 이번에 만들지 않는다**: `meta.total_rents === 0`이면 `실거래 전세 데이터 없음(활용신청 대기) — 호가만 표시` 1줄. 실거래 전세가 들어오면 별도 작업으로 `rent_tx` 블록을 붙인다.
- 기존 `rentMetrics` 카드(실거래 전세가율)와 **한 카드에 섞지 않는다**. 제목도 `전월세 실거래` vs `전월세 호가`로 구분한다.

**② 대시보드 `Dashboard.jsx` — `#district-jeonse-board` 1개 섹션(새 라우트 아님)**
- `listings_index.json`만 읽어 기흥역세권 6단지 + 확장 단지를 한 표로: `단지 / 매매 호가 중위 / 전세 호가 중위 / 전세가율(호가) / 갭(호가)`. 전세가율 **낮은 순**(= 전세로 돌리기 쉬운 순) 정렬, 기본 8행 + `더 보기`.
- `watch:true` 6단지는 기존 카드 배지 유지. 확장 단지는 이 보드에만 나온다(카드 추가 금지 — 로비 비대 방지).
- 갭이 `null`이면 `—` + `표본 부족`.

---

### 9-5. [P0] 기흥구 15~20단지 확장 — 후보 선정은 스크립트, 매핑은 사람 검증

1. **후보 선정(재현 가능)**: `backend/scripts/select_expansion_complexes.py --lawd 41463 --min-area 82 --max-area 87 --months 12 --limit 20 --out config/listing_expansion_candidates.json`
   - DB 완료 거래(해제·직거래 제외)에서 84㎡ 거래량 상위. 출력 `[{complex_id, complex_name, tx_count_12m, rank}]`.
   - 기존 6단지(`1040·17·33·37·96·36`)는 제외.
2. **매핑은 자동 매칭 금지**: 후보마다 `naver_complex_no`를 사람이 확인해 `config/listing_sources.json`에 넣는다(이름 대조는 수집기가 `_name_matches`로 재확인). 확인 실패·불일치 단지는 `enabled:false` + `note`에 사유.
3. **목표 15단지, 최소 12단지**. 15 미만이면 문서에 “매핑 실패 N건” 목록을 남기고 진행한다(임의로 이름 자동 매칭하지 않는다).
4. 첫 실행은 `--complex <id> --dry-run`으로 **단지 1개씩** 확인한 뒤 전체 실행. 전체 실행에서 `partial`이면 성공 단지만 커밋하고 실패 단지는 `stale`로 남긴다.
5. 2회차부터 `prev_*`·`days_on_market`이 채워지는지 확인한다(첫 실행은 전부 `신규`가 정상).

---

### 9-6. [P1] PC 러너·운영

- `scripts/run_listings_pc.ps1`:
  - 수집 호출에 `--trade-types sale,jeonse,monthly --sync-meta` 추가.
  - `git add` 대상에 `frontend/public/data/list_41463_rent.json`·`list_41463_b.json`·`listings_index.json`·`meta.json`을 추가(현재 3파일만 커밋하면 신규 파일이 누락된다).
  - 실행 시간이 길어지므로 `ExecutionTimeLimit`을 **PT20M**으로 올린다(작업 스케줄러 재등록 1회, `schtasks /change /tn SweetHome_Daily_Listings_0705 /RI` 아님 — `register_listings_task.ps1` 값 수정 후 재등록).
  - 실패 시에도 `logs/listings_pc.log`에 `전월세 유형별 성공/실패 단지 수`를 1줄 남긴다.
- **Actions 워크플로는 고치지 않는다**(네이버 429로 Actions 수집은 여전히 폴백). PC 러너가 정본이다.

---

### 9-7. [P0] 테스트·검증·버전

**신규 테스트** `backend/tests/test_listings_rent.py` (≥14건)
| # | 테스트 | 기대 |
|---|---|---|
| 1 | `test_parse_jeonse_deposit` | B1 응답 → `deposit=68000`, `monthly_rent=0`, `trade_type="jeonse"` |
| 2 | `test_parse_monthly_deposit_and_rent` | B2 응답 `dealOrWarrantPrc=10000`, `rentPrc=110` → `deposit=10000`, `monthly_rent=110` |
| 3 | `test_sale_record_unchanged` | 기존 매매 레코드 필드·`asking_price` diff 0 |
| 4 | `test_fallback_id_includes_trade_type` | 같은 동·층·면적·가격의 매매/전세 → `listing_id` 다름 |
| 5 | `test_prev_deposit_second_run` | 2회차에 `prev_deposit`·`change_pct` 숫자, 1회차는 `null` |
| 6 | `test_status_cut_on_3pct` | 3% 이상 보증금 인하 → `status="하락"`, `cut_count` 증가 |
| 7 | `test_monthly_rent_cut_tracked` | 보증금 동일·월세 110→100 → `rent_change_pct`, `status="하락"`, `rent_cut_count` |
| 8 | `test_jeonse_ratio_math` | 매매 중위 105000·전세 중위 75000 → `71.4`, 갭 30000 |
| 9 | `test_ratio_null_when_sample_lt_3` | 전세 2건 → `jeonse_ratio_asking_pct=None`, `gap=None` |
| 10 | `test_ratio_null_when_sale_missing` | 매매 표본 없음 → `None`(0으로 채우지 않음) |
| 11 | `test_partial_failure_keeps_prev_rent` | B1만 실패 → 전세 블록 `stale:true`·이전 값 유지, 월세는 갱신 |
| 12 | `test_blocked_aborts_after_3` | 429 3연속 → `partial=true`, 성공분 저장·이후 요청 0 |
| 13 | `test_rent_file_size_cap` | 15단지 기준 `list_41463_rent.json` ≤ 250KB |
| 14 | `test_source_none_rent_available_false` | `--source none` → 전월세 `available:false` + 기존 매매 동작 불변 |

**검증 치트시트**
```bash
git pull --rebase
python -m py_compile backend/scripts/collect_listings.py backend/scripts/collect_listings_playwright.py \
  backend/scripts/notify_alerts.py backend/scripts/export_static.py backend/scripts/select_expansion_complexes.py
pytest -v backend/tests/
cd frontend && npm ci && npm run build && cd ..
python backend/scripts/collect_listings_playwright.py --complex 1040 --trade-types sale,jeonse,monthly --dry-run
python backend/scripts/collect_listings_playwright.py --trade-types sale,jeonse,monthly --sync-meta
python backend/scripts/notify_alerts.py --dry-run
npx impeccable detect frontend/src/
npx impeccable detect --viewport 390x844 "http://localhost:5173/#/complex/1040"
npx impeccable detect --viewport 390x844 "http://localhost:5173/"
```

**수용 기준**
- [x] 6단지 전세·월세 호가가 `list_41463_rent.json`에 들어오고, `listings_index.json`에 `rent.jeonse`·`rent.monthly`·`jeonse_ratio_asking_pct`·`gap_asking_manwon`이 있다 (`v1.23.0`, 6/6 성공)
- [x] 1040 상세에서 전세/월세 토글·4스탯·카드형 목록이 뜨고 **호가 기준** 각주가 보인다 (`v1.23.0`)
- [x] 표본 3건 미만 단지는 전세가율·갭이 `null` + `표본 부족`(0%·보합으로 채우지 않음) (`v1.23.0`, 33·37·36 실측 확인)
- [x] 확장 **12~20단지**(목표 15)가 `enabled:true`로 매핑되고, 첫 실수집에서 `available:true`·`stale:false` 단지 ≥ 10 (`v1.23.0`, 확장 **18단지** `enabled:true` 검증 매핑 · 첫 실수집 **18/18**(전체 24/24) 성공·`stale:false`·112요청·`partial=false` · 미확인 2건 `79`·`45` `enabled:false` 보류 · `list_41463_b.json` 170.9KB / `list_41463_rent.json` 44.2KB / `listings_index.json` 27.6KB)
- [x] `pytest` 전건(84건) · `npm run build` 성공 · `npx impeccable detect` 5대상(정적 + 390×844 `/`·`/#/complex/1040`·`/#/complex/84` + 1280×800 `/`) exit 0 · 390px 넘침 0 · 콘솔 0 (`v1.23.0`)
- [x] 기존 매매 `list_41463.json`·`index.ask_gap_pct`·`jeonse_ratio`(실거래) 스키마 불변(전월세 호가는 **추가만**) (`v1.23.0`)
- [x] `v1.23.0` (`backend/main.py` version · `frontend/src/constants/appVersion.js`) + README 변경 이력 + PC 스케줄러 `PT20M` 재등록
- [x] 커밋 분할 반영(전반부 9-1~9-4 `315bcc9` + 후반부 9-5~9-7 기흥구 18단지 확장·PC 러너·테스트·문서)

### 9-8. 하지 말 것(작업 9 특유)
- **호가와 실거래를 같은 필드에 담지 않는다**. `jeonse_ratio`(실거래)와 `jeonse_ratio_asking_pct`(호가)를 섞지 않는다.
- 전세 호가가 없는데 “전세가율 0%”·“갭 0”을 만들지 않는다(`null` + 사유).
- 이름으로 네이버 단지번호를 **자동 매칭하지 않는다**(`_name_matches`는 검증용).
- `403/429/캡차`를 우회하지 않는다(프록시·UA 회전·쿠키 재사용 금지).
- 전세·월세 매물을 84㎡ 매매 표에 섞지 않는다(별도 파일·별도 타입).
- `frontend/public/data/*.json` 수동 편집 금지 · `.github/workflows/*.yml` 수정 금지(PC만).

---

## 📉 작업 7. 07:05 자동 수집 실측 마감 — "돌았다"는 증거가 아직 없다 (2026-12-08 실측 · **✅ 완료 `v1.21.3`**)

> **작업 7이 최우선인 이유**: 작업 6의 코드·리허설은 끝났지만 **07:05 자동 수집이 저장소에 들어온 날은 아직 하루도 없다.** 데이터가 안 들어오면 웹·텔레그램이 어제 값을 오늘 값처럼 보여 준다(화면엔 `stale` 배지만 붙는다). 새 기능·UI보다 이걸 먼저 끝낸다.

### 7-1. [P0] 07:05 자동 수집이 저장소에 들어오지 않았다 — 실측

**증거 1 — `listings_index.json` 커밋 이력(라이브 = `726c4a3`)**

| 커밋(시각) | `generated_at` | `source` | `stale` | `as_of` | `prev_min_asking` |
|---|---|---|---|---|---|
| `846ded4` (12-07 00:19 · 수동 최초 수집) | 2026-12-07 00:17 | `naver_land_browser` | 전부 `false` | 2026-12-07 | `null` |
| `e664efe` (12-07 11:58 · Actions) | 2026-12-07 02:59 | `previous` | 전부 `false`(당일 보호) | 2026-12-07 | `null` |
| `726c4a3` (12-08 16:30 · Actions) | 2026-12-08 07:25 | `previous` | **전부 `true`** | **2026-12-07** | **`null`** |

→ 12-08 07:05에 PC가 수집해 푸시했다면 `as_of`=12-08 · `prev_*` 숫자 · `stale:false`일 것이다. **그 커밋이 없다.** 12-07·12-08 **두 날 모두 스케줄러 수집분은 저장소에 없다**(12-07 값은 00:17 수동 실행본이 유지된 것).

**증거 2 — Actions `Update Snapshot Data` 스케줄 실행 시각**(cron `0 22 * * *` = 07:00 KST 선언)
- 12-07 **11:58 KST** · 12-08 **16:24 KST**(07:24Z) — **4~9시간 지연 실행**.
- 즉 07:00 텔레그램도 지금은 **오후에 도착**한다(PC 07:05 러너가 `notify_alerts.py`를 부르는 지연 0분 경로는 PC가 돌 때만 유효하다).

**할 일(PC)**
1. 스케줄러 상태를 먼저 읽는다 — 추측하지 않는다.
   ```powershell
   schtasks /query /tn SweetHome_Daily_Listings_0705 /v /fo list
   ```
   `Last Run Time` · `Last Result`(0x0 성공 · 0x1 잘못된 함수 · 0x41303 아직 실행 안 됨) · `Logon Mode` · `Next Run Time`을 이 문서에 적는다.
2. `logs/listings_pc.log` 마지막 30줄에서 **어디서 멈췄는지** 확인한다 — `git pull` 실패 / dirty tree 중단 / Playwright 실행 실패 / 수집 exit≠0 / push 거절(자격 증명 DPAPI). 실패면 그 줄을 그대로 인용한다.
3. 수동으로 같은 경로를 한 번 돌려 **성공 경로를 오늘 다시 만든다**(푸시 포함):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\run_listings_pc.ps1
   ```
   성공 기준: `listings_index.json`의 `generated_at`·`as_of`가 당일 · 6단지 `stale:false` · `prev_min_asking`·`prev_count`가 **숫자로 채워짐**(2회차부터).
4. 원인별 조치(로그로 확정한 것만):
   - `LogonType=Interactive` + 화면 잠금에서 자격 증명 프롬프트로 멈추면 `-LogonType S4U`로 재등록하고 1회 검증.
   - PC 절전 → `WakeToRun=True` 유지 + 전원 설정에서 RTC wake 허용 확인.
   - 네트워크: `RunOnlyIfNetworkAvailable`은 "연결됨"만 보고 실제 인터넷은 못 본다 → 실패 시 15분 뒤 재시도 1회를 추가한다.
5. **3일 카운트는 성공한 날부터 다시 센다.** 12-07·12-08은 실패로 기록하고, 성공 3일 뒤에 6-4(B단계 확장 여부)를 사용자에게 묻는다.

**수용 기준 & 2026-12-09 실측 완료 (`v1.21.3`, 커밋 `aba2b50` · 데이터 `afbef02`)**
- [x] `git log --oneline -- frontend/public/data/listings_index.json`에 **PC가 만든 당일 커밋** 1건 이상 — `afbef02 chore(data): PC Playwright 네이버 호가 갱신 (2026-12-09 18:38 KST)`
- [x] 그 커밋의 `listings_index.json`이 6단지 `stale:false` · `as_of`=당일(`2026-12-09`) · `prev_*` 숫자 — 6단지 전부 `stale:false`, `source: naver_land_browser`, `1040`(20/20, 97000/97000, bargain=7), `17`(20/20, 109000/112000, cut=2, bargain=5), `33`(7/7, 104000/104000), `37`(19/18, 98000/98000, cut=1, bargain=6), `96`(7/9, 117000/110000), `36`(11/10, 132000/130000), 총 84건·12요청·실패 0건
- [x] `logs/listings_pc.log`에 `=== 완료: origin/main 푸시 성공 ===` 확인 (`[2026-12-09 18:38:16] === 완료: origin/main 푸시 성공 ===`)
- [x] 실패 원인 1줄(로그 인용) 기록:
  1. **24시간 메인 PC 미등록**: 24시간 메인 PC(`D:\Hyosung\sweethome`)에서 `schtasks /query /tn SweetHome_Daily_Listings_0705 /v /fo list` 조회 결과 `ERROR: The system cannot find the file specified. (EXIT=1)` · `logs/listings_pc.log NOT FOUND` — 기존 등록이 별도 PC(`E:\project\2027\sweethome`)에만 되어 있었고 24시간 메인 PC에는 작업 스케줄러와 Playwright Chromium이 미설치 상태였다.
  2. **Windows PowerShell 5.1 `NativeCommandError` 치명 버그**: 수동 실행 시 `scripts/run_listings_pc.ps1:48`에서 `git : From https://github.com/hyosungkwon/sweethome` (`FullyQualifiedErrorId : NativeCommandError`)로 즉시 중단됨 — `$ErrorActionPreference = "Stop"` 상태에서 `git pull/push ... 2>&1`의 정상 stderr 출력을 예외로 처리하던 버그를 `Invoke-Native` 헬퍼로 수정(`aba2b50`).
  - **24시간 메인 PC 등록 상태 (`schtasks /query /tn SweetHome_Daily_Listings_0705 /v /fo list`)**: `Next Run Time: 2026-12-10 오전 7:05:00`, `Logon Mode: Interactive only`(GCM DPAPI 호환), `Status: Ready`, `Last Result: 267011`(신규 등록 직후, 익일 첫 자동 실행 예정), `WakeToRun=True`, `RTCWAKE=0x00000001`(AC/DC 허용 확인), `RunOnlyIfNetworkAvailable=True`, `RestartCount=1 / RestartInterval=15m` 추가 완료. 3일 성공 카운트는 **2026-12-09 성공(Day 1)**부터 다시 센다(12-07·12-08은 실패 기록).

### 7-2. [P1] 07:00 스케줄 지연을 화면·알림에 정직하게 표기 — **✅ 완료 (`v1.21.3`, `aba2b50`)**

**왜** — GitHub 무료 티어 스케줄은 지연될 수 있고(12-08은 9시간), 그 사실이 화면에 없으면 "아침 7시 알림이 안 온다"고 사용자는 앱을 의심한다.

**할 일**
1. `data/meta.json`의 `exported_at`과 선언 시각(07:00) 차이를 계산해, **60분 초과면** 대시보드 상단 신선도 줄에 `예정 07:00 → 실제 16:24 (지연)`을 표시한다(값 그대로, 추정 금지).
2. 텔레그램 본문 첫 줄에 **실제 생성 시각**을 넣는다(현재 `[웹·07:00]` 태그 유지 + 뒤에 `생성 16:24`).
3. PC 러너가 정상으로 돌면 지연이 사라지므로 **지연 표기는 자동으로 없어져야 한다**(고정 문구 금지).

**수용 기준**
- [x] `exported_at`이 07:00~08:00 안이면 지연 표기 없음 · 60분 초과면 표기 (`getScheduleDelayInfo` 구현 + `Dashboard.jsx` 배지 + CI JS 패리티 검증 추가, `export_static.py`/`collect_listings.py`/`update-snapshot.yml` KST 정합 보강)
- [x] 알림 본문에 실제 생성 시각이 보이고 같은 알림에 시각이 두 번 나오지 않는다 (`notify_alerts.py` 첫 줄 `[웹·07:00] 생성 HH:MM ... (YYYY-MM-DD)` + `test_delayed_generated_time_shown_once_on_first_line` 통과 + `--dry-run` 실측 `생성 18:38` 1회 표기 확인)

---

## 🛠 작업 8. `npx impeccable detect`로 UI 다듬기 — 모바일 표·차트 가독성 (2026-12-08 신규 · P1 · **✅ 완료 `v1.22.0`**)

**무엇** — `impeccable`은 AI가 만든 UI의 상투 패턴(보라·파랑 그라디언트, 글자 그라디언트, 둥근 아이콘 타일, 카드 속 카드, 전부 가운데 정렬)과 품질·접근성 문제(대비 부족, 10px 본문, 좁은 패딩, 터치 타깃 44px 미만, 넘치는 글자)를 **결정적 62규칙**으로 잡는 CLI다. LLM 호출이 없어 사용량을 쓰지 않는다. Node **18.19+** 필요(빌드에 이미 쓰고 있으므로 충족).

**① baseline & 개선 후 실측 (`impeccable 4.13.2`, 2026-12-09)**

| 대상 | 수정 전 (baseline) | 규칙 ID별 건수 (baseline primary) | 수정 후 |
|---|---|---|---|
| `frontend/src/` (정적) | exit `2` (primary **3**) | `gray-on-color`: 3 (`index.css:29`, `Explorer.jsx:661`, `Simulator.jsx:190`) | exit **`0`** (primary **0**) |
| `/` (`390x844`) | exit `2` (primary **51**) | `low-contrast`: 5, `tiny-text`: 2, `undersized-ui-text`: 41, `side-tab`: 3 | exit **`0`** (primary **0**) |
| `/` (`1280x800`) | exit `2` (primary **50**) | `low-contrast`: 4, `tiny-text`: 2, `undersized-ui-text`: 41, `side-tab`: 3 | exit **`0`** (primary **0**) |
| `/#/complex/1040` (`390x844`) | exit `2` (primary **81**) | `low-contrast`: 9, `tiny-text`: 21, `undersized-ui-text`: 47, `side-tab`: 1, `nested-cards`: 3 | exit **`0`** (primary **0**) |
| `/#/analysis` (`390x844`) | exit `2` (primary **5**) | `low-contrast`: 4, `undersized-ui-text`: 1 | exit **`0`** (primary **0**) |
| `/#/simulator` (`390x844`) | exit `2` (primary **5**) | `low-contrast`: 5 | exit **`0`** (primary **0**) |
| `/#/compare-cost` (`390x844`) | exit `2` (primary **23**) | `low-contrast`: 7, `tiny-text`: 4, `undersized-ui-text`: 11, `nested-cards`: 1 | exit **`0`** (primary **0**) |

- 390px 가로 넘침(`scrollWidth - innerWidth`): 5개 라우트 전부 **0px** · 페이지 콘솔/런타임 에러 **0건** · `/#/complex/1040` Recharts 차트 `324×260px`(≥180px) · 축 틱 최소 `11px` 확인.
- 개선 전/후 스크린샷(390px): `docs/screenshots/task8/{home,complex-1040,analysis}-390-{before,after}.png`

**② 고칠 화면(측정 대상 라우트)** — `/`(대시보드 · 기흥 6단지 호가 보드) · `/complex/1040`(호가표 · 동일 호실 묶기) · `/analysis`(Recharts 차트) · `/simulator`(LTV·한도캡·스트레스 DSR 계산기) · `/compare-cost`

**③ 고칠 것**
1. **호가표 모바일**: 390px에서 가로 스크롤이 아니라 **2줄 카드형** 유지(작업 5의 원칙) · `asking_price`·`gap_pct`가 잘리지 않게 `font-variant-numeric: tabular-nums` · 열 폭 고정.
2. **차트**: Recharts 축 라벨이 10px 이하로 내려가 겹치지 않는지 · `ResponsiveContainer` 높이가 390px에서 180px 이상인지 · 범례가 두 줄로 깨지지 않는지.
3. **숫자 대비**: 상승/하락 색·배지가 WCAG AA(4.5:1) 미달이면 토큰만 조정한다(상승·하락 색 관례는 유지).
4. **터치**: 호가표 정렬 버튼 · 탭바 · 필터칩 44px 이상.
5. **빈/로딩/오류 3상태**: 매물 `available:false` · `stale:true` · 로딩에서 문구가 서로 달라야 한다(이미 있으면 문구만 통일). 전월세 `데이터 없음`도 같은 규칙.
6. **AI 티**: Tailwind 기본 `from-indigo-500 to-purple-500` 그라디언트 · 글자 그라디언트 · 카드 속 카드가 잡히면 교체.

**④ 금지·예외**
- 디자인 시스템을 새로 만들지 않는다(`DESIGN.md`는 이번 작업 아님). 기존 Tailwind 설정·토큰 안에서만 고친다.
- 의도된 규칙은 `npx impeccable ignores add-value <rule> <value> --reason "..."`로 좁게 남긴다(이유 없는 전역 예외 금지).
- **UI를 고치면서 계산식을 건드리지 않는다** — LTV·한도캡·취득세·중개보수 정본은 `simulator.py` / `regionRules.js` 하나다.

**수용 기준**
- [x] `npx impeccable detect frontend/src/` exit `0` (예외 등록 0건)
- [x] `--viewport 390x844` URL 스캔: 대비·터치 타깃 위반 0 · 주요 5개 라우트 390px 가로 넘침 0
- [x] `pytest -v backend/tests/` 전건 통과 · `cd frontend && npm run build` 성공
- [x] `/` · `/complex/1040` · `/analysis` 개선 전/후 스크린샷(390px) 3장 경로를 커밋 메시지에 남긴다

---

## ▶ 작업 6 (실행 기록 — 07:05 관련 항목은 **작업 7**로 이관). 호가 수집 운영 마감 (07:05 자동화 3일 검증 · 텔레그램 실발송 · P0)

**현재 상태(실측: 2026-12-07 00:17 KST 수집분, 라이브 확인)** — 코드는 끝났고, 남은 것은 "사람 손 없이 매일 도는가"의 증명이다.

| 단지 | 매물 | 최저 호가 | 실거래 3개월 중위 | 호가 갭 | 급매 |
|---|---|---|---|---|---|
| `1040` 기흥역더퍼스트푸르지오 | 20 | 9.70억 | 10.27억(3건) | **−5.6%** | 7 |
| `17` 기흥역센트럴푸르지오 | 20 | 11.20억 | 11.00억 | +1.8% | 0 |
| `33` 기흥역파크푸르지오 | 7 | 10.40억 | 10.20억 | +2.0% | 0 |
| `37` 기흥역롯데캐슬레이시티 | 18 | 9.80억 | 9.88억 | −0.8% | 0 |
| `96` 기흥역더샵 | 9 | 11.00억 | 11.30억 | −2.7% | 0 |
| `36` 힐스테이트기흥 | 10 | 13.00억 | 12.45억 | +4.4% | 0 |

`meta.json` → `listings_available: true` · `listings_as_of: 2026-12-07` · `listings_complex_count: 6` · `listings_bargain_count: 15` · 출처 `naver_land_browser`.

> **이 실행은 "첫 회"라서 `prev_min_asking`·`prev_count`가 전부 `null`이고 `new_count`가 20(=전부 신규)이다.** 즉 **전일 대비 변동 계산(신규/하락/유지/삭제·`days_on_market`)은 아직 한 번도 실제로 돌지 않았다.** 다음 실행부터 검증된다.

### 6-1. 07:05 자동 실행 3일 연속 확인 (P0)

**왜** — `SweetHome_Daily_Listings_0705` 작업이 등록돼 있어도, PC가 절전·로그오프·네트워크 끊김 상태면 배치가 안 돈다. Windows 작업 스케줄러 기본값은 **"사용자가 로그온했을 때만"** 도는 경우가 많다.

1. 작업 스케줄러 설정을 확인한다: `schtasks /query /tn SweetHome_Daily_Listings_0705 /v /fo list` → `Run As User`, `Logon Mode`, `Last Run Time`, `Last Result`.
   - `Logon Mode`가 `Interactive only`면 **"사용자가 로그온하지 않아도 실행"** + **"절전 모드 해제하여 실행"** 으로 바꾼다(전원 연결 시에만).
2. **3일 연속** `logs/listings_pc.log`에 `=== 완료: origin/main 푸시 성공 ===`가 남는지 확인한다. 실패면 로그의 마지막 3줄(`git pull` 실패·dirty tree 중단·수집 exit≠0)이 원인이다.
3. 커밋이 매일 1건씩 생기는지 확인: `git log --oneline -- frontend/public/data/listings_index.json | head -5`.
4. 2일째부터는 **변동 필드가 채워졌는지** 확인한다(이게 이 작업의 본 목적):
   ```bash
   python -c "import json;d=json.load(open('frontend/public/data/listings_index.json',encoding='utf-8'));print({k:(v['count'],v['prev_count'],v['min_asking'],v['prev_min_asking'],v['new_count'],v['cut_count'],v['removed_count']) for k,v in d['complexes'].items()})"
   ```
   - `prev_min_asking`/`prev_count`가 **`null`이 아니어야** 한다.
   - 매물이 그대로면 `new_count 0`·`cut_count 0`, 호가가 내렸으면 해당 건의 `status: "하락"` + `change_pct <= -3`이면 `is_bargain: true`.

**수용 기준 & 2026-12-07 실측 기록**
- [ ] 3일 연속 자동 실행 성공(로그 3건 · 커밋 3건) — **✗ 2026-12-08 실측: 12-07·12-08 두 날 모두 PC 수집분 커밋 0건**(12-08 `source: previous` · 6단지 `stale:true`). 원인 진단은 **작업 7-1**로 이관했다.
  - 스케줄러 보강 자체는 끝나 있다: `WakeToRun=True` · `RunOnlyIfNetworkAvailable=True` · `StartWhenAvailable=True` · `ExecutionTimeLimit=PT15M` · `LogonType=Interactive`(DPAPI 호환). 즉 **등록은 됐는데 실제로 안 돈/안 올라간** 상태이므로 `schtasks` + 로그 확인이 필요하다.
- [x] 2회차 실행 시 `prev_min_asking`·`prev_count` 값이 채워진다 — **2026-12-07 00:49 전체 6단지 `-DryRun -NoPush` 실측 확인**: `1040`(20/20, 97000/97000, new=0, cut=0), `17`(20/20, 112000/112000), `33`(7/7, 104000/104000), `37`(18/18, 98000/98000), `96`(9/9, 110000/110000), `36`(10/10, 130000/130000) 전부 정상
- [x] `days_on_market`이 1씩 증가하고 `first_seen`이 유지된다 — **2026-12-07 임시 디렉터리 익일 리허설 실측**: `2026-12-06` 시드 → 5단지 전부 `first_seen=2026-12-06`, `days_on_market=1` 확인
- [x] 같은 날 07:00 Actions 수집 실패가 PC 수집분을 `stale: true`로 덮지 않는다 — `test_sync_listings_meta_and_same_day_non_stale` 단위 테스트 고정 + 실제 당일 보호 확인

### 6-2. 실패 경로 1회 실제로 겪어 보기 (P0 · ✅ 2026-12-07 리허설 완료)

**왜** — 지금까지 실패 경로는 `--source none`으로만 검증했다. PC Playwright가 429·캡차·네이버 화면 개편을 만나면 어떻게 되는지가 운영의 핵심이다(차단당했을 때 앱이 깨지면 안 된다).

1. `powershell -ExecutionPolicy Bypass -File scripts\run_listings_pc.ps1 -DryRun -NoPush` 로 먼저 리허설한다(커밋·푸시 없음).
2. `backend/scripts/collect_listings_playwright.py`가 **CAPTCHA/429 감지 시 우회하지 않고 즉시 중단**하는지 로그로 확인한다(`캡차`·`429`·`skip` 문자열).
3. 의도적으로 한 단지를 틀린 번호로 바꿔(`config/listing_sources.json` 사본) 그 단지만 `stale: true` + 나머지 5단지는 정상 갱신되는지 본다 — **부분 실패가 전체를 죽이지 않는지**. 확인 후 설정은 원복한다.

**수용 기준 (2026-12-07 실측 통과)**
- [x] 실패 단지가 있어도 스크립트 exit 0 · 나머지 단지 데이터는 갱신 — **임시 사본(`36` 번호 `999999999`) 실측**: `EXIT_CODE=0`, STDERR `[Listings/Playwright] 36(힐스테이트기흥) skip: 매물 0건`, 나머지 5단지(`1040·17·33·37·96`) 정상 갱신(`stale=False`)
- [x] `stale: true` + `stale_reason`이 그 단지에만 붙고, 웹은 "오래된 데이터"로 표시 — `36`만 `stale=True`, `stale_reason="매물 0건(응답 스키마/면적 필터 확인 필요) — 이전 데이터 유지"`, 기존 10건 보존 확인
- [x] 429/캡차에서 우회(프록시·쿠키 재사용·UA 회전)를 시도하지 않는다(`docs/listings-source.md` §3, `_is_blocked_url`·HTTP 403/429 즉시 중단)

### 6-3. 텔레그램 `LISTING_*` 실제 발송 1통 확인 — **✅ 완료 (`v1.21.0`, 선택지 ① 지연 0분 · 실발송 1통 & 중복 0건 확인)**

**문제(코드 확인)** — 텔레그램 알림은 07:00 Actions(`update-snapshot.yml` → `notify_alerts.py`)가 만들고, 호가 실수집은 07:05 PC에서 일어난다. 게다가 PC 러너(`run_listings_pc.ps1`)는 **데이터를 push만 하고 워크플로를 깨우지 않는다**(`gh workflow run` 호출 없음). 따라서 **오늘 07:05에 수집한 급매는 내일 07:00 알림에 실린다**(최대 24시간 지연).

**선택지(권장: ①)**
1. **PC 러너가 push 직후 알림만 실행** — `notify_alerts.py --dry-run`으로 만든 문구를 그대로 텔레그램에 보내는 경로를 PC에서 돌린다. 토큰이 PC `logs/`·환경변수에 남지 않도록 `.env`(gitignore 확인) 또는 Windows 사용자 환경변수로만 둔다. 워크플로를 건드리지 않아 Pickle 권한 문제가 없다. **가장 단순하고 지연 0분.**
2. 07:05 push 직후 `gh workflow run update-snapshot.yml -f skip_molit=true -f skip_listings=true`로 Actions를 한 번 더 깨운다 — 알림은 제때 오지만 스냅샷·배포가 2번 돌고, PC에 `gh` 로그인·workflow 권한이 필요하다(워크플로 파일 수정은 PC만).
3. 지연을 수용하고 "매물 알림은 하루 늦게"를 문서·화면에 명시한다(NAS n8n에 매물 알림을 붙이는 것은 작업 1의 중복 방지 원칙과 충돌하므로 하지 않는다).

**할 일**
1. `python backend/scripts/notify_alerts.py --dry-run` 출력에 `LISTING_BARGAIN`/`LISTING_PRICE_CUT`이 **최대 5건 + 요약 1줄**로 나오는지 확인한다(급매 15건 → 5건 상한 검증).
2. `TELEGRAM_BOT_TOKEN`·`TELEGRAM_CHAT_ID`가 GitHub Secret에 있는지 확인하고(값은 읽지 않는다 · `Actions → 실행 요약`에 "발송 생략 사유"가 없는지로 판정), 없으면 사용자에게 등록을 요청한다.
3. 위 선택지 중 하나를 사용자가 고르면 그 경로로 **실발송 1통**을 확인한다. 같은 매물이 다음 날 다시 오지 않는지(`listing_id` 중복키) 확인한다.

**수용 기준 (2026-12-07 00:57 실발송 통과)**
- [x] **실발송 1통 성공**: PC `backend/.env` 연동 후 `notify_alerts.py` 실행 → `[웹·07:00]` 태그·단지/동/층/호가/급매 배지/실거래 중위 대비가 담긴 1통 발송 완료(신규 조건 15건 기록 · 동일 호실 중복 묶기 후 고유 급매 4건 표시)
- [x] 5건 상한 · 6건째부터는 요약 1줄 (`test_sync_listing_alerts_preserves_tx_and_caps_notify_at_five`, `test_listing_message_capped_at_five` 검증)
- [x] **같은 `listing_id` 재발송 0건**: 즉시 2회차 실행 결과 `신규 미발송 알림 0건 (전체 17건 중 기존 발송 완료 또는 대상 외)` 확인(`state/alert_sent.json` 7일 보관)
- [x] 지연 정책 결정·기록 — **선택지 ①(지연 0분)** 채택: `run_listings_pc.ps1`이 `git push` 직후 `notify_alerts.py`를 호출해 매일 07:05 즉시 발송한다.
- [ ] (선택) GitHub Actions 07:00 실거래 알림도 함께 발송하려면 저장소 Secrets(`gh secret list` 현재 `MOLIT_API_KEY`만 등록)에 `TELEGRAM_BOT_TOKEN`·`TELEGRAM_CHAT_ID`를 추가한다.

### 6-4. 3일 뒤 사용자에게 묻고 멈춘다 — B단계 확장 여부 (P1 · 임의 확장 금지)

3일 운영 결과(성공률 · 일평균 변동 건수 · 급매 발생 빈도)를 표로 만들어 **사용자에게 B단계(기흥구 `41463` 84㎡ 거래량 상위 30단지) 확장 여부를 묻는다.**
- 판단 근거로 함께 제시할 것: 단지 수 6 → 30이면 요청량이 약 5배(단지당 최대 3페이지 · 전체 60요청 상한 → 상한 재산정 필요), 수집 시간(현재 6단지 약 2분), 429 발생률.
- **C단계(6개 구 전체)는 이번에도 하지 않는다.**

### 6-5. 사용자 선행 4건 (이 문서 밖 · 확인만)

| # | 항목 | 상태 |
|---|---|---|
| 1 | `watch_targets.json` `1040` 목표가 확정 — **세 기준이 다르다**: 웹 9.5억 · NAS 9.2억 · KB 9.3억 (아래 표) | **대기** (`TODO(owner)` 주석 유지 · 임의 변경 금지) |
| 2 | 공공데이터포털 전월세 API 활용신청 → `rent_months` 12 전환 | **대기** (`total_rents: 0`) |
| 3 | NAS n8n `n8n/sweethome-alert-v2.json` 임포트 + `TELEGRAM_*` Secret | **대기** |
| 4 | 네이버 429 대응 | **해결됨** (`v1.20.0` PC Playwright · `listings_manual.json` 폴백은 예비 경로로 유지) |

#### 1040(기흥역더퍼스트푸르지오 84㎡) 목표가 기준 통일 — 사용자 확인 필요

> 같은 단지·같은 평형에 **세 사이트가 다른 목표가를 보여 준다.** 지금은 웹 `watch_targets.json` 9.5억이 정본이고 NAS는 9.2억·KB는 9.3억을 말한다. **어느 하나로 맞추기 전에는 코드에서 바꾸지 않는다**(`backend/tests/test_notify_alerts.py`가 `TODO(owner)` 문자열을 검사해 바꾸면 테스트가 깨진다).

| 기준 | 값 | 쓰는 곳 | 지금 영향 |
|---|---|---|---|
| 웹 `watch_targets.json` | **9.5억**(`target_price: 95000`) | GitHub Actions 07:00 알림 `BELOW_TARGET` · 웹 목표가 배지 | 정본. 최저 호가 9.70억이라 아직 미달 |
| NAS `SweethomeK` | **9.2억** | n8n v2(목표가 판정은 제거됐고 신규 거래만 발송) | 지금은 거의 쓰이지 않지만, 되살리면 9.2억 기준이 된다 |
| KB(부동산 시세) | **9.3억** | 사용자가 직접 보는 시세 기준 | 판단 기준으로 쓰는 숫자 |
| (과거 검토가) | 9.7억 | 2026-11-30 급매 검토 메모 | 기록으로만 남긴다 |

- 차이의 크기: 9.2 ↔ 9.5억은 **3,000만 원**이고, 이는 이 단지 급매가 변동(하루 5,000만 원 인하 사례)에 준하는 폭이다 — **목표가를 어떻게 잡느냐가 알림 빈도를 바꾼다.**
- 결정권은 소유자다. 확정되면 `watch_targets.json`의 `target_price`와 `TODO(owner)` note를 함께 고치고, NAS n8n을 되살릴 경우 같은 값으로 맞춘다(웹 단일 소스 원칙).

---

## 0. 이미 끝난 것 — 다시 구현하지 말 것

| 항목 | 버전 / 커밋 | 결과 |
|---|---|---|
| **A-1** 거래 중복 적재 | `v1.13.1` · `8319c4a` `4f54443` `cc75045` | 행 68,392 · **고유 64,835건 · 중복 0** · 해제 3,557 · 직거래 2,149. 36개월 재수집 2회차 신규 0건 |
| **A-4** 코드 소결함 7건 | `v1.13.2` · `3d8543f` | 회귀 테스트 포함 완료 |
| **A-2 / A-3** 예측 100%·JSON 분할·모바일 차트 | `v1.14.0` · `2e51dc1` | 예측 자격 1,387 = 생성 **1,387 (100%)** · `pred_<lawd>.json` 분할 |
| **B-1** 총부대비용 비교 | `v1.15.0` · `473f881` | `/compare-cost` |
| **B-2 / B-4** 임장 12항목·실거주 카드 | `v1.16.0` · `9959d8f` | `/deals`, `/complex/:id` |
| **B-3** 07:00 스냅샷 → 텔레그램 | `v1.17.0` · `5fc58ae` | `backend/scripts/notify_alerts.py` + `update-snapshot.yml` 3스텝(cache 복원 → 발송 → cache 저장) |
| **작업 5 (A단계)** 등록 매물·호가 수집·분석 | `v1.18.0` · `9db48ab` + `v1.19.0` | `config/listing_sources.json`(6단지 매핑) · `collect_listings.py` · `import_listings.py` · `listing_analysis.py` · 웹 UI · 텔레그램 `LISTING_*` · `update-snapshot.yml` `skip_listings` 입력 및 실행 요약 추가 완료 (PC·Actions 모두 네이버 429/타임아웃으로 폴백 유지) |
| **작업 4-1·4-2·4-3** 버전 문구·재발송·워크플로 요약 | `v1.18.0` + `v1.19.0` | `/` 문구 `app.version` 참조 · 상태 파일 소실 시 24시간 시드 · `TELEGRAM_BOT_TOKEN` 미설정 시 `$GITHUB_STEP_SUMMARY`에 발송 생략 사유 명시 |
| **작업 1** 텔레그램 중복 정리 · n8n v2 | `v1.19.0` | `watch_targets.json` 5단지(`1040·17·7·96·36`) 단일 소스 통합(`1040` `TODO(owner)` 유지), `n8n/sweethome-alert-v2.json` + `n8n/README.md` 버전 관리, `[웹·07:00]`/`[NAS·07:15]` 출처 태그 적용 |
| **작업 2 (코드 정합)** 전월세 B-1 정본 · 6개월 가드 | `v1.19.0` | `갭 = 매매 3개월 중위가 − 전세 3개월 중위가` 통일, B-1 정본(`calc_acquisition_tax`+`calc_brokerage_fee`, 9.7억 3,929만 Python/JS 패리티) 위임, 6개월 미만 미표시 가드, 403 안전 중단 테스트·요약 완료 (사용자 활용신청 후 `rent_months` 0→12 전환만 남음) |
| **작업 3** 07:00 스케줄 실행 확인 | `v1.19.0` | `--event schedule` 4회 연속 성공 확인(`47205376598`, `47320268837`, `47472501504`, `47600758799` → `deploy.yml` `47601295861`), `README.md`·`PHASE13_NEXT_PLAN.md` 기록 완료 |
| **작업 6 착수분 = 호가 실수집 성공** (PC Playwright · 07:05 스케줄러) | `v1.20.0` · `846ded4` | `collect_listings_playwright.py`(Chromium 실세션·캡차/429 즉시 중단) · `run_listings_pc.ps1`(dirty tree 가드 → 수집 → 3파일만 커밋 → rebase 재확인 → push) · `register_listings_task.ps1`(`SweetHome_Daily_Listings_0705`). **2026-12-07 00:17 6단지 전수 성공(84건·급매 15건·429 0)** · `listings_available: true` · 라이브 `data/listings_index.json` 반영 확인 |
| **v1.21.0~v1.21.2** (작업 6-3·UI) | `7225d6d` · `76d4224` · `2800956` | 대시보드 기흥 6단지 현재 호가 보드 · 동일 호실 묶기 토글 · `stale` 경고 배지 · 텔레그램 지연 0분 발송 · `listingsIndex` 미정의(대시보드 오류) 수정 · **층 구간(`저/37층`)을 총층으로 읽던 파서 수정**(12-07 데이터 40건 정정) |
| **규제·LTV·6억 상한·스트레스 DSR** | `v1.7.0` | 기흥구 투기과열 **LTV 40%**(유주택 0%) · 시가별 한도캡 6/4/2억 · **스트레스 DSR +3.0%p** · 취득세 3구간 · 중개보수 — `backend/services/region_rules.py` ↔ `frontend/src/constants/regionRules.js` 1:1 + `backend/tests/test_simulator.py` |

**라이브 실측(2026-12-07 00:40, `data/meta.json` · `data/listings_index.json`)**
```text
total_transactions 64,975 / total_transactions_unique 64,975 / canceled 3,558 / direct 2,152
total_rents 0 (활용신청 전) / total_predictions 1,388 (eligible 1,388, 100%)
backfill_status: 6개 구 전부 35/35개월 = 100.0% · 당월 신고 대기 표기 정상
exported_at 2026-12-06 03:03 (07:00 스케줄 자동 갱신)
listings_available true · complex 6 · 매물 84건 · 급매 15건 · as_of 2026-12-07 · source naver_land_browser
```
- **2026-12-08 22:40 라이브 재실측**: `exported_at 2026-12-08 07:30` · `total_transactions 65,067` · `total_predictions 1,390` · `total_rents 0` · `listings_available true` · 매물 84건(12-07 수집분) · 6단지 전부 `stale:true` · `as_of 2026-12-07` · `prev_min_asking null`** — 12-08 07:05 PC 수집분이 들어오지 않았다(작업 7-1).
- `data/alerts.json`에는 실제 알림이 있다(힐스테이트기흥 84㎡ 2026-12-01 10.21억 = 목표 11억 이하 / 3개월 중위 대비 −5%).
- `backend/main.py`의 FastAPI `version="1.20.0"`은 `frontend/src/constants/appVersion.js`와 같은 값으로 관리된다(작업 4-1 완료 · 하드코딩 문구 제거).
- **등록 매물(호가)은 이제 실제 데이터가 들어 있다** — `1040` 최저 9.70억(실거래 3개월 중위 10.27억 대비 −5.6%), 급매 7건. 단 **첫 실행이라 전일 대비 변동은 아직 `null`** 이다(작업 6-1).

---

## 작업 5. 등록 매물(호가·급매·변동) 수집 및 실거래 대비 분석 의견 — 웹 + 텔레그램 (**P0 · ✅ A단계 완료 · 운영 검증은 작업 6**)


**구현 현황 (2026-12-04 04:00 KST · `v1.18.0`)** — 코드·문서·테스트·배포까지 끝났고, 남은 것은 **실제 수집 성공 1회 확인**과 **PC 전용 워크플로 수정**이다.

| 단계 | 상태 | 실제 위치 / 남은 일 |
|---|---|---|
| 5-1 스키마(`listings_index.json` / `list_<lawd>.json`) | ✅ | `backend/scripts/collect_listings.py` · 두 파일 모두 저장소에 커밋됨(현재 `available:false`) |
| 5-2 수집 전략(네이버 → 수동 → none) | ✅ **실수집 성공(`v1.20.0`)** | `--source naver\|manual\|none`, `--from-file`, `--complex`, `--dry-run` · `import_listings.py` · `config/listing_sources.json` 6단지 네이버 번호 · **PC Playwright 경로로 6단지 전수 성공(2026-12-07)** · Actions(urllib) 경로는 여전히 429 → PC가 정본 |
| 5-3 의견 템플릿(6규칙)·`next_floor_tx` | ✅ | `backend/services/listing_analysis.py` (`build_complex_opinion`·`build_summary_opinion`), 표본 3건 미만이면 `null` |
| 5-4 웹 UI | ✅ | `frontend/src/pages/ComplexDetail.jsx`(`ListingBoard`), `Dashboard.jsx`(`WatchlistMiniCard` 배지), `frontend/src/api/listings.js` · 새 라우트 없음 |
| 5-5 텔레그램 | ✅ | `notify_alerts.py`(`LISTING_BARGAIN`·`LISTING_PRICE_CUT`, `listing_id` 중복키, 5건 상한) · `export_static.py` 알림 생성 |
| 5-6 수용 기준 | ✅ | 실패 경로·표본부족·재발송 차단·5건 상한 테스트(`backend/tests/test_listings.py` 27건) + **실제 매물 84건 확보**. 남은 것은 운영 검증(작업 6) |
| 워크플로 스텝(`skip_listings` 입력·요약 명시) | ✅ (`v1.19.0`) | `.github/workflows/update-snapshot.yml`에 `skip_listings` 입력 및 실행 요약 매물 상태 행 추가 완료 |

**왜** — 지금 SweetHome은 **국토부에 신고가 끝난 실거래만** 보여준다. 실거래 신고는 계약 후 30~60일 늦게 들어오므로 "지금 시장"이 아니다. 사용자는 매일 아침 브리핑에서 **현재 등록 매물의 호가·층수·급매 변동**을 실거래 중위가와 직접 비교해 판단해 왔고(예: 2026-11-30 `기흥역더퍼스트푸르지오 102동 803호 8층`, 7~9일 전 10억 2,000만 원 → 하루 만에 5,000만 원 인하한 **9억 7,000만 원 급매**, 실거래 3개월 중위 9억 3,000만 원 대비 +4.3%), 이 비교를 **사람이 매일 손으로** 하고 있다. 같은 판단을 웹과 텔레그램(`SweethomeK`)이 자동으로 해 주는 것이 이 작업의 목표다.

**범위(단계)** — 한 번에 6개 구 1,069개 단지를 긁으면 차단당하고 데이터도 커진다.
- **A단계(이번 작업)**: 기흥역세권 6개 단지 **전용 84㎡ 매매 매물만**. `data/complex_profiles.json`과 `watch_targets.json`에 이미 큐레이션된 `1040`(기흥역더퍼스트푸르지오)·`17`(기흥역센트럴푸르지오)·`33`(기흥역파크푸르지오)·`37`(기흥역롯데캐슬레이시티)·`96`(기흥역더샵)·`36`(힐스테이트기흥).
- **B단계(후속, 이번 아님)**: 기흥구(`41463`) 84㎡ 거래량 상위 30개 단지.
- **C단계(후속, 이번 아님)**: 6개 구 전체.
- 매매 호가만. 전월세 매물·오피스텔·상가·분양권 제외.

**5-1. 데이터 스키마** — 기존 `tx_<lawd>.json`/`pred_<lawd>.json` 관례를 따라 **파일을 쪼갠다**(전체를 한 파일에 넣으면 모바일에서 못 쓴다).

`frontend/public/data/listings_index.json` — 대시보드·관심단지 배지용, 작게 유지:
```json
{"available": true, "generated_at": "2026-12-04 07:05", "source": "naver_land", "collected_at": "2026-12-04 06:52", "complexes": {
  "1040": {"complex_name": "기흥역더퍼스트푸르지오", "unit_area": 84, "count": 26, "min_asking": 97000, "median_asking": 109000,
           "prev_min_asking": 102000, "new_count": 1, "cut_count": 2, "removed_count": 0, "bargain_count": 1,
           "tx_median_3m": 93000, "tx_median_3m_count": 4, "ask_gap_pct": 4.3, "stale": false, "as_of": "2026-12-04"}
}}
```

`frontend/public/data/list_41463.json` — 단지별 매물 배열:
```json
{"available": true, "generated_at": "2026-12-04 07:05", "source": "naver_land", "collected_at": "2026-12-04 06:52", "complexes": {
  "1040": {"complex_name": "기흥역더퍼스트푸르지오", "naver_complex_no": "…", "unit_area": 84, "as_of": "2026-12-04",
    "tx_median_3m": 93000, "tx_median_3m_count": 4, "next_floor_tx": {"floor": 8, "price": 102700, "deal_date": "2026-09-08"},
    "complex_opinion": "목표가 이하 매물 1건 — 최저 9.70억(102동 8층), 실거래 3개월 중위 9.30억 대비 +4.3%.",
    "listings": [
      {"listing_id": "24…", "dong": "102", "floor": 8, "total_floor": 37, "area": 84.92, "area_label": "84",
       "asking_price": 97000, "prev_asking_price": 102000, "change_amount": -5000, "change_pct": -4.9,
       "status": "하락", "first_seen": "2026-11-22", "last_seen": "2026-12-04", "days_on_market": 12,
       "confirmed_date": "2026-11-20", "realtor_count": 6, "is_bargain": true, "gap_pct": 4.3,
       "summary_opinion": "102동 8층 9.70억 — 최근 3개월 중위 9.30억 대비 +4.3%, 12월 호가 인하"}
    ]}
}}
```

**필드 규칙(그대로 지킬 것)**
- 가격은 전부 **만원 정수**(앱 기존 단위와 동일). 억/만 표기는 프론트에서만, 기존 `formatPrice`/`formatEok`를 **재사용**한다(중복 구현 금지).
- `listing_id`: 수집원이 주는 매물 고유 ID(네이버 `articleNo` 등). **ID가 없을 때만** `sha1(f"{complex_id}:{dong}:{floor}:{area:.1f}:{asking_price}")` 앞 12자를 쓴다. 재등록으로 ID가 바뀌면 같은 매물이 '신규'로 중복 집계된다는 점을 주석에 남긴다.
- `status` ∈ `신규`(오늘 처음 봄) / `하락`(`prev_asking_price > asking_price`) / `상승` / `유지` / `삭제`(어제 있었는데 오늘 목록에 없음). **`삭제`는 배열에서 빼지 않고** `status:"삭제"`·`last_seen` 유지, 7일 뒤 제거.
- `gap_pct = (asking_price − tx_median_3m) / tx_median_3m × 100` (소수 1자리, **양수 = 호가가 실거래보다 비쌈**).
- `is_bargain` = `gap_pct <= 0`(호가가 실거래 3개월 중위 이하) **또는** `change_pct <= -3`(3% 이상 호가 인하).
- `tx_median_3m`: **해제·직거래 제외** 실거래, 최근 3개월, 같은 84㎡대 표본의 중위값. **표본 3건 미만이면 `null`** 이고 `gap_pct`·`is_bargain`·`ask_gap_pct`도 전부 `null`(추정 금지 — 문서 아래 '하지 말 것' 원칙).
- `next_floor_tx`: 같은 단지·84㎡에서 **매물과 층이 가장 가까운 최근 3개월 실거래 1건**. 사용자가 매일 손으로 하는 "같은 8층 9월 10억 2,700만 원 대비 −5,700만 원" 비교를 자동화하는 필드다.
- `summary_opinion`: **개별 매물에는 조건부로만 채운다** — `is_bargain == true` 또는 `status`가 `신규`/`하락`인 매물만 문장을 넣고 나머지는 `null`(1,000건 넘는 문장으로 데이터가 불어나는 것을 막는다). 단지 단위 의견은 `complex_opinion`에 2~3문장으로 따로 둔다.
- `source`·`collected_at`·`as_of`를 **항상** 남긴다. UI·텔레그램에 출처·기준일을 표시해야 한다.

**5-2. 수집 전략 — 실패해도 빌드가 깨지지 않게**

> 전제: 네이버 부동산·호갱노노는 **공식 오픈 API가 없다**. GitHub Actions의 데이터센터 IP는 `429`/`403`·간헐 캡차가 잦다. 따라서 매물 수집은 "있으면 좋은 것"이 아니라 **없어도 앱이 정상 동작해야 하는 부가 데이터**로 설계한다.

1. **1순위 — 네이버 부동산 매물 목록(비공식 JSON)**: `https://new.land.naver.com/api/articles/complex/{naverComplexNo}` 계열 엔드포인트에 `realEstateType=APT`·`tradeType=A1`(매매)·면적 필터(84㎡대)를 주고 페이지를 돈다. 브라우저 UA·`Referer: https://new.land.naver.com/`·요청 간 **2~3초**·최대 3회 재시도(백오프 5/15/45초). 한 단지가 실패하면 **그 단지만 어제 데이터 유지 + `stale: true`** 로 남기고 나머지는 정상 진행한다.
2. **2순위 — 호갱노노 단지 매물(비공식)**: 1순위가 **3일 연속** 실패한 단지만 쓴다(두 소스를 동시에 두드리지 않는다).
3. **3순위(폴백) — 밖에서 만들어 올린 `listings_manual.json`**: NAS `n8n`·로컬 브라우저·수동 정리 파일을 `backend/scripts/import_listings.py`로 읽어 위 스키마로 정규화한다. **Actions가 매물을 못 받아도 이 파일이 있으면 웹·텔레그램은 정상 동작**해야 한다. 파일도 없고 수집도 실패하면 `listings_index.json`을 `{"available": false, "reason": "…", "generated_at": …}`으로 내보내고 UI는 "매물 정보 없음"을 띄운다(**빌드·배포 실패 금지**).
4. **단지번호 매핑**: `naverComplexNo → complex_id`는 `config/listing_sources.json`에 단지별로 **수동 큐레이션**한다(A단계 6건). 이름 자동 매칭 금지("기흥역더퍼스트푸르지오" vs "더퍼스트푸르지오" 오매칭 위험). 매핑이 없으면 그 단지는 건너뛰고 로그·요약에 남긴다.
5. **전월세·예측과의 순서**: `update_snapshot.py`에서 매물 수집은 **실거래 수집·DB 적재 뒤, `export_static` 앞**에 둔다(중위가 계산에 실거래가 필요하다).

**코드/워크플로**
- `backend/scripts/collect_listings.py`(신규): `--out frontend/public/data`, `--source naver|hogangnono|none`, `--from-file <path>`, `--complex 1040`, `--dry-run`. `--source none`은 "수집 실패" 경로를 강제로 재현하는 검증용 플래그다.
- `frontend/public/data/alerts.json` 생성은 **기존 `export_static.py`의 `watch_targets` 알림 블록 옆**에서 `listings_index.json`을 읽어 `LISTING_*` 알림을 함께 만든다(알림 파일을 따로 두지 않는다 — 발송 채널 하나 유지). 수집이 없으면 이 블록은 조용히 건너뛴다.
- `update-snapshot.yml`에 매물 스텝을 **`continue-on-error: true`** 로 추가하고, 입력 `skip_listings`(기본 `false`)를 만든다. 실패 시 `$GITHUB_STEP_SUMMARY`에 "매물 수집 실패 — 기존 데이터 유지"를 **명시적으로** 남긴다(작업 4-3의 조용한 실패 금지와 같은 원칙). ⚠️ **워크플로 파일은 PC에서만 푸시 가능**(Pickle 쪽 GitHub App에 `workflows` 권한 없음) — 이 파일 수정은 PC에서 한다.
- 요청량 상한: **하루 1회·단지당 최대 3페이지·전체 60요청 이내**. `robots.txt`·이용약관 위반이 확인되면 수집을 **중단하고 3순위 폴백으로 전환**하며 그 판단을 `docs/listings-source.md`(신규)에 날짜와 함께 남긴다.

**5-3. "호가 vs 실거래 분석 의견" 생성 규칙 — 결정적 템플릿(LLM 호출 금지)**

Actions에는 LLM 키가 없고, 같은 입력에 같은 문장이 나와야 신뢰할 수 있다. 아래 규칙을 **위에서부터** 적용해 첫 번째로 걸리는 문장을 쓴다(입력: 해당 단지 84㎡의 `tx_median_3m`, `tx_latest`, `ask_min`, `prev_min`, `ask_median`, `ask_gap_pct`, `count`, `prev_count`, `new_count`, `cut_count`, `removed_count`, `bargain_count`, `days_on_market` 중위, `target_price`(watch_targets)).

| 순위 | 조건 | 문장 템플릿 |
|---|---|---|
| 1 | `bargain_count > 0` and `ask_min <= target_price` | `🎯 목표가(…억) 이하 매물 N건 — 최저 …억({동}{층}층, 실거래 3개월 중위 …억 대비 +x.x%)` |
| 2 | `ask_gap_pct <= 0` | `호가가 실거래 중위보다 x.x% 낮음 — 매수자 우위 신호` |
| 3 | `ask_gap_pct >= 10` | `호가 프리미엄 +x.x% — 실거래가 따라오지 않으면 관망 우위` |
| 4 | `count > prev_count` and `ask_min <= prev_min` | `매물 +N건 적체, 최저 호가 …억→…억 — 매도자 우위 약화` |
| 5 | `count < prev_count` and `ask_min > prev_min` | `매물 −N건, 최저 호가 +x,xxx만 — 하방 지지` |
| 6 | 그 외 | `호가·실거래 모두 보합 — 변동 없음` |

- 매물 1건 문장(`summary_opinion`) 예: `102동 8층 9.70억 — 최근 3개월 중위 9.30억 대비 +4.3%, 12월 호가 인하(-5,000만)`. `next_floor_tx`가 있으면 뒤에 ` · 같은 8층 09-08 실거래 10.27억 대비 -5,700만`을 붙인다.
- 문장에는 **기준일과 출처**를 붙인다(`(2026-12-04 기준, 네이버 부동산 매물)`). 표본 부족이면 `표본 부족(3건 미만)`으로만 쓴다.
- 이 의견은 **정보 요약**이다. `매수하세요/관망하세요` 같은 단정형 투자 권유 문구는 넣지 않는다(기존 브리핑 톤과 동일).

**5-4. 웹 UI**
- `frontend/src/pages/ComplexDetail.jsx`: 실거래 요약 카드 바로 아래 **"현재 등록 매물 · 호가 변동"** 섹션 신설.
  - 상단 4스탯: 매물 수 / 최저 호가 / 호가 중위 / 실거래 3개월 중위(호가 갭 %).
  - 표 컬럼: 동 · 층 · 전용 · 호가 · 전일 대비 · 실거래 중위 대비 · 확인일 · 배지(`신규`/`급매`/`하락`). 기본 정렬 `asking_price` 오름차순, "급매만" 토글.
  - 표 위에 **"호가 vs 실거래 분석 의견"** 박스(`complex_opinion` + 사용한 입력값 각주: 중위 표본 수·기준일·출처).
  - `available: false` 또는 단지 데이터 없음 → "매물 정보 없음 — 매일 07:00 수집(현재 수집 실패/미지원)". **추정 문구로 채우지 않는다.**
  - 모바일은 가로 스크롤 표 대신 2줄 카드형(모바일 개편 톤 유지).
- `frontend/src/pages/Dashboard.jsx`: 관심단지 카드에 `신규 N · 인하 M` 배지. 데이터는 **`listings_index.json`에서만** 읽고 무거운 `list_*.json`을 대시보드에서 로드하지 않는다.
- 새 페이지·새 라우트는 만들지 않는다(모바일 탭바 5개 유지).

**5-5. 텔레그램 (`SweethomeK` / B-3 스텝)**
- `notify_alerts.py`에 유형 추가: `LISTING_BARGAIN`(목표가 이하 신규·하락 매물), `LISTING_PRICE_CUT`(1,000만 원 이상 호가 인하). **`LISTING_SOLD`는 만들지 않는다** — 매물 삭제는 계약을 뜻하지 않는다(오해 방지).
- ⚠️ **중복 방지 키를 반드시 확장한다**: 현재 `make_dedup_key()`는 `tx_id` 기준이라 매물 알림이 전부 같은 키로 뭉개진다. `listing_id`가 있으면 `f"{alert_type}:listing:{listing_id}"`, 없으면 `f"{alert_type}:listing:{complex_id}:{dong}:{floor}:{asking_price}"`(가격이 바뀌면 새 알림 — 의도된 동작)를 쓴다.
- 노이즈 상한: **한 통에 최대 5건**, 하루 1회(07:00 스텝), 5건 초과면 요약 1줄 + 라이브 링크. `--dry-run`에 매물 알림도 같이 출력된다.
- 문구 예:
```text
🏠 [웹·07:00] 매물 신규·호가 변동 (2026-12-04)
· 기흥역더퍼스트푸르지오 102동 8층 84㎡
  9.70억 (전일 10.20억, -5,000만 · -4.9%) 🔥급매
  → 실거래 3개월 중위 9.30억 대비 +4.3% · 같은 8층 9월 실거래 10.27억 대비 -5,700만
```
- **NAS `n8n`은 이번에 손대지 않는다.** 작업 1에서 정한 "웹=목표가·급매 판정, NAS=신규 실거래 감지" 분리를 지켜 **매물 알림은 웹 단독 발송**한다. NAS 미러는 작업 1 완료 후 사용자가 원하면 추가한다(지금 붙이면 중복 발송이 다시 생긴다).
- 키 미설정 시 `--dry-run`처럼 조용히 생략하되 로그·실행 요약에 사유를 남긴다.

**5-6. 수용 기준**
- [ ] `listings_index.json`·`list_41463.json`이 커밋되고 `meta.json`에 `listings_available`·`listings_as_of`가 들어간다
- [ ] `1040` 상세에 매물 표 + 호가 갭 4스탯 + "호가 vs 실거래 분석 의견" 박스가 뜬다
- [ ] 수집 실패 경로(`--source none`, 그리고 `listings_manual.json`도 없음)에서 **웹은 "매물 정보 없음", `pytest`·`npm run build`·Pages 배포는 정상 통과**
- [ ] `listings_manual.json` 폴백으로 넣은 매물이 웹·텔레그램에 그대로 반영된다
- [ ] 상태 파일을 지우고 다시 실행해도 24시간 내 같은 매물 알림이 **재발송되지 않는다**
- [ ] `python backend/scripts/notify_alerts.py --dry-run` 출력이 **최대 5건**으로 잘린다
- [ ] 표본 3건 미만 단지는 호가 갭·급매 판정이 `null`로 표시된다(0%·보합으로 채우지 않는다)
- [ ] `git log`에 매물 수집 스크립트·문서(`docs/listings-source.md`)·워크플로 변경이 남는다

**5-7. 하지 말 것(이 작업 특유)**
- 네이버·호갱노노 **화면 캡처를 이미지로 저장해 커밋하지 않는다**(저작권·용량). HTML 원문도 저장하지 않는다.
- 중개사 상호·전화번호를 저장하지 않는다(`realtor_count` 숫자만).
- `prev_asking_price`를 수집원이 주지 않으면 **추정하지 않는다**(`null` + `status:"유지"`).
- `status:"삭제"`를 "계약됨·판매됨"으로 표기하지 않는다.
- 84㎡ 표에 59㎡·74㎡·115㎡ 매물을 섞지 않는다(`area_label`로 구분, A단계는 84㎡만).
- 실거래 중위가 없는데 "시세 대비" 문장을 만들지 않는다.

**5-8. 구현 순서(권장)**
1. `config/listing_sources.json`(6건 매핑) + `collect_listings.py` 파서·정규화 + `--source none` 실패 경로 → `listings_index.json`만 먼저 만든다.
2. `import_listings.py` 폴백(수동 파일 → 같은 스키마) → 웹 카드 최소 버전(표는 나중).
3. `export_static.py`에서 `complex_opinion`·`summary_opinion` 생성(5-3 규칙) + `next_floor_tx`.
4. `ComplexDetail` 표·4스탯·의견 박스, `Dashboard` 배지.
5. `notify_alerts.py` 유형·중복키 확장 → `--dry-run` 확인 → PC에서 워크플로 스텝 추가.
6. 3일간 실제 수집 성공률을 보고 B단계(기흥구 30단지) 확장 여부를 사용자에게 묻는다(임의 확장 금지).

---

## 작업 1. 텔레그램 알림 중복 정리 — NAS `SweethomeK`(07:15) vs GitHub Actions(B-3, 07:00) (P0)

**왜** — 같은 부동산 알림이 두 곳에서 나간다. 게다가 **두 곳의 목표가가 서로 다르다**(아래 표). 어느 쪽이 맞는지 사용자가 판단할 수 없고, 하루에 같은 단지를 두 번 알릴 수 있다.

| 단지 | NAS `SweethomeK` 목표가 | 웹 `watch_targets.json` | 현재 동작 |
|---|---|---|---|
| 1040 기흥역더퍼스트푸르지오 | **9.3억** | **9.5억** | 양쪽 다 목표가 판정 |
| 17 기흥역센트럴푸르지오 | 10.5억 | 10.5억 | 양쪽 다 판정(중복) |
| 7 기흥역롯데캐슬스카이 | 9.5억 | 없음 | NAS만 |
| 96 기흥역더샵 | 9.5억 | 없음 | NAS만 |
| 36 힐스테이트기흥 | 없음 | 11억 | 웹만 |

**역할을 이렇게 나눈다(중복 0)**
- **GitHub Actions(웹, B-3)** = 목표가 · 급매 · 52주 신저가 판정 → `watch_targets.json`이 단일 소스
- **NAS n8n(SweethomeK)** = **신규 계약 신고 알림만** (목표가 판정 제거). 새 실거래가 신고되면 "신규 거래" 1건 요약

**할 일**
1. 저장소에 `n8n/` 폴더를 만들고 NAS 워크플로 JSON을 **버전 관리**한다(현재는 NAS에만 있어 이력이 없다).
   - `n8n/sweethome-alert-v2.json` — v2 변경점: 목표가 판정 블록 삭제, 신규 거래 감지만 유지, 감시 단지는 `watch_targets.json`을 HTTP로 읽어 목록·목표가를 가져온다(하드코딩 금지)
   - `n8n/README.md` — "어떤 노드가 무엇을 판정하는지" 표 + 임포트 방법
2. `watch_targets.json`에 NAS에서만 보던 단지(7·96)를 추가할지 결정해 **한 파일로 통일**한다. 84㎡ 외 평형이 필요하면 `unit_type_label`로 구분.
3. `1040` 목표가를 **9.7억 → 9.5억 중 어느 쪽으로 할지 사용자 확인 후** 한 값으로 맞춘다. 확인 전에는 코드에서 임의 변경 금지(주석으로 `TODO(owner)` 표시).
4. 발송 문구에 출처를 붙인다: 웹은 `[웹·07:00]`, NAS는 `[NAS·07:15]` — 사용자가 어느 쪽 알림인지 구분할 수 있게.
5. **중복 방지 보강** — `state/alert_sent.json` 캐시가 만료·삭제된 첫 실행에서 옛 알림이 다시 나가지 않도록, `alerts.json`의 `sent_at`이 최근 24시간 이내인 항목은 발송 완료로 시드한다.

**수용 기준**
- [ ] 같은 날 같은 (단지, 거래, 알림유형)에 대해 텔레그램이 **1통**만 온다
- [ ] n8n v2를 임포트하지 않은 상태에서도 기존 v1 동작이 유지된다(롤백 가능)
- [ ] `watch_targets.json` 한 파일만 고치면 웹·NAS 양쪽 감시 목록이 바뀐다
- [ ] 목표가·감시 단지 변경 이력이 git에 남는다

---

## 작업 2. A-5 전월세 수집 연결 — 사용자 활용신청 완료 후 (P0, 사용자 선행)

**왜** — `total_rents = 0`, 전세가율·갭 카드가 "전세 실거래 없음"만 뜬다. 실거주 판단(갭 = 매매 − 전세)에 직접 쓰이는 숫자다.

**현재 상태(실측)** — `rent_months=12`로 돌린 재수집에서 첫 호출이 `403 Forbidden` → `활용신청이 필요합니다. 수집을 중단합니다.`(`backend/scripts/collect_rent.py`). 워크플로 기본값도 `rent_months: "0"`.

**할 일**
1. 사용자가 공공데이터포털에서 「국토교통부_아파트 전월세 실거래가 자료」 활용신청을 마치면:
   - `.github/workflows/update-snapshot.yml`의 `rent_months` 기본값을 `0 → 12`로 바꾼다(**PC에서만 푸시 가능**)
   - 수동 1회: `gh workflow run update-snapshot.yml -R hyosungkwon/sweethome -f rent_months=12 -f skip_molit=true` (매매 재수집 생략)
2. `meta.json.total_rents > 0`, `rent_latest_date` 최근 2개월 이내 확인 → `/analysis`·단지 상세의 전세가율 카드가 켜지는지 확인.
3. 전월세 데이터가 **6개월 미만이면 전세가율을 표시하지 않는다**는 기존 원칙 유지(추정 금지).
4. 갭 표시: `갭 = 매매 중위(3개월) − 전세 중위(3개월)`, 매수 필요현금은 B-1 계산 정본(`/compare-cost`)과 같은 함수를 쓴다(중복 계산 금지).

**수용 기준**
- [ ] `meta.total_rents > 0` · 구별 전월세 수집률 100%
- [ ] 1040 84㎡ 상세에 `전세가율 xx% · 갭 x.x억 · 필요현금 x.x억` 표시(출처·기준일 함께)
- [ ] 403이 다시 나면 수집만 중단되고 매매 스냅샷·배포는 정상

---

## 작업 3. 07:00 스케줄이 실제로 도는지 확인 (P0, 확인만)

**왜** — `update-snapshot.yml`의 cron(`0 22 * * *` UTC = 07:00 KST)이 등록돼 있는데, **스케줄로 실행된 기록이 0건**이다(지금까지 전부 `workflow_dispatch` 수동 실행). 즉 매일 아침 자동 갱신이 실제로 도는지 아직 확인된 적이 없다. 이게 안 돌면 07:00 텔레그램(B-3)도 영원히 안 온다.

**할 일**
1. 2026-12-04 07:00 KST 이후 확인 — **2026-12-04 03:30 확인 시점까지 `--event schedule` 실행 0건**(예정된 07:00 실행으로 판정)
   ```bash
   gh run list -R hyosungkwon/sweethome --event schedule --limit 5
   gh run list -R hyosungkwon/sweethome --workflow=update-snapshot.yml --limit 5
   ```
2. 스케줄 실행이 없으면 아래 순서로 원인을 좁힌다.
   - 저장소 60일 무활동으로 스케줄 비활성 → GitHub 웹 `Actions → Update Snapshot Data → Enable workflow`
   - 그래도 없으면 워크플로에 `push` 트리거(`paths: ['.github/workflows/update-snapshot.yml']`)를 추가해 최소 1회 자동 실행 경로를 만든다
3. 스케줄이 도는 것을 확인하면 `README.md`·`PHASE13_NEXT_PLAN.md`에 "스케줄 실행 확인(날짜/run id)"을 기록한다. 07:00 자동 갱신은 이 앱의 전제다.

**수용 기준**
- [ ] `--event schedule` 목록에 run이 1건 이상
- [ ] 그 run이 `frontend/public/data`를 커밋하고 `deploy.yml`이 이어서 배포
- [ ] 실행 요약(GITHUB_STEP_SUMMARY)에 유효 거래·전월세·예측 커버리지가 표시

---

## 작업 4. 소결함 2건 + 알림 상태 파일 정리 (P2)

| # | 위치 | 현상 | 수정 |
|---|---|---|---|
| 1 ✅ | `backend/main.py` | `/` 안내 문구가 `"SweetHome API v1.13.1 가동 중"` **하드코딩** — 실제 앱 버전은 `1.17.0` | `app.version`을 참조해 문구 생성. 버전 올릴 때 같이 바뀌게 (**v1.18.0에서 완료**) |
| 2 ✅ | `backend/scripts/notify_alerts.py` | `state/alert_sent.json`이 없으면(캐시 만료) `alerts.json` 전체를 신규로 보고 **옛 알림을 다시 발송** | `sent_at`이 24시간 이내인 항목은 발송 완료로 시드(작업 1-5와 동일 수정). **v1.18.0 완료** — 단, 30분 이내에 만들어진 알림은 시드하지 않아 그날 알림이 누락되지 않는다 |
| 3 ✅ | `.github/workflows/update-snapshot.yml` | `notify` 스텝이 `continue-on-error: true`라 **키 미설정도 조용히 통과** | 로그·실행 요약(`$GITHUB_STEP_SUMMARY`)에 `"TELEGRAM_BOT_TOKEN 미설정 — 발송 생략"` 명시 (**v1.19.0 완료**) |

**수용 기준**
- [ ] `/health`·`/` 응답의 버전이 한 곳(`app.version`)에서 나온다
- [ ] 상태 파일 삭제 후 실행해도 24시간 내 알림이 재발송되지 않는다
- [ ] 키가 없을 때 실행 요약에 "발송 생략 사유"가 보인다

---

## 다음 후보 (사용자가 고르기 전에는 착수하지 않는다)

| 후보 | 내용 | 전제 |
|---|---|---|
| "오늘의 판단" 카드 | 대시보드 최상단에 `매수 검토 / 관망` + 근거 3줄(중위가·갭·월세 대비) | 전월세(A-5) 완료 후 |
| 알림 채널 단일화 | 텔레그램 1개 봇으로 주식(Stock_Kwonbot)·부동산(SweethomeK) 통합, 토픽 분리 | NAS·Actions 토큰 정리 후 |
| 매물 사진·임장 기록 | `/deals`에 사진 첨부(localStorage 1MB 제한 유지) | 사용자 요청 시 |
| 공개 페이지 다국어/요약 | 상세 페이지 상단 3줄 요약 | 필요 시 |

---

## 하지 말 것

- `frontend/public/data/*.json` **수동 편집 금지**. 반드시 스크립트로 생성.
- `.env` · `backend/database.db` · 텔레그램 토큰/Chat ID · `MOLIT_API_KEY` 커밋 금지.
- 목표가·LTV·금리·취득세를 **추측으로 채우지 않는다**. 출처·기준일을 주석에 남긴다.
- 전세·예측 데이터가 없을 때 추정값으로 채우지 않는다("데이터 없음" 유지).
- `git push --force` 금지.
- `.github/workflows/*.yml` 푸시는 **PC에서만**(Pickle 쪽 GitHub App은 `workflows` 권한 없음).

---

## 검증 치트시트

```bash
git pull --rebase

# 백엔드
python -m py_compile backend/main.py backend/models.py backend/schemas.py \
  backend/database.py backend/routers/*.py backend/services/*.py backend/scripts/*.py
pytest -v backend/tests/

# 프론트
cd frontend && npm ci && npm run build && cd ..

# 데이터 정합성(라이브)
curl -s https://hyosungkwon.github.io/sweethome/data/meta.json | python -c "import json,sys;m=json.load(sys.stdin);print({k:m.get(k) for k in ['total_transactions','total_transactions_unique','total_rents','total_predictions','exported_at']})"

# 등록 매물(호가) — 수집 실패 경로 / 수동 파일 / 실제 수집
python backend/scripts/collect_listings.py --source none
python backend/scripts/import_listings.py --file listings_manual.json
python backend/scripts/collect_listings.py --source naver --complex 1040 --dry-run

# 알림 미리보기(발송 없음) — 실거래 + 매물 알림 함께 출력
python backend/scripts/notify_alerts.py --dry-run

# Actions
gh run list -R hyosungkwon/sweethome --limit 5
```

*기준 커밋 `53faeeb`(`v1.22.0`, 2026-12-09) · 2026-12-09 21:10 갱신 · 다음: **작업 9-1~9-7(전월세 호가 + 기흥구 15~20단지 확장)** → 사용자 선행 4건(§6-5)*
