# GEMINI_NEXT_TASKS.md — SweetHome 다음 작업 지시서

> **읽는 사람**: PC에서 Antigravity(`agy`) / Gemini CLI로 이 저장소를 구현하는 작업자.
> **먼저 읽을 것**: `AGENTS.md`(버전·검증·보안 규칙, 충돌 시 이 문서보다 우선) → `README.md` → `PHASE13_NEXT_PLAN.md`(Phase 13 실행 계획, **A-1~B-4 전부 완료**) → 이 문서.
> **작성 기준**: 2026-12-08 22:50 KST · `main` = `726c4a3` · `v1.21.2` · 라이브 <https://hyosungkwon.github.io/sweethome/>
> **갱신(2026-12-08 22:50)**: 어제 기준(v1.21.0) 이후 `v1.21.1`·`v1.21.2`가 들어와 **현재 버전은 `v1.21.2`** 이다. 그리고 오늘 실측으로 **07:05 PC 자동 수집이 아직 한 번도 저장소에 들어온 적이 없다**는 사실을 확인했다(12-08 데이터가 `source: previous` · 6단지 전부 `stale: true`) → **작업 7**을 신설해 이걸 먼저 끝낸다. **LTV 40% · 6억 상한 · 스트레스 DSR은 구현·테스트 완료 상태**다(v1.7.0, `backend/services/simulator.py` · `region_rules.py` ↔ `regionRules.js`).
> **갱신(2026-12-07 01:02)**: **작업 6-3 텔레그램 실발송 1통 + 2회차 중복 0건 검증 완료** (`v1.21.0`: PC `backend/.env` 실발송 성공 + 대시보드 기흥 6단지 현재 호가 보드 + 단지 상세 동일 호실 묶기/`stale` 경고 UI 반영). 전월세 API 실측 프로브는 여전히 `403 Forbidden`(활용신청 대기). 남은 것은 **달력 3일(12/07~12/09 07:05) 자동 실행 누적**과 **사용자 선행 3건**(`1040` 목표가 확정, 공공데이터포털 전월세 활용신청, GitHub Secrets `TELEGRAM_*` + NAS n8n v2 임포트)이다.
> **그래서 지금 최우선은 새 기능이 아니라 `작업 7`(07:05 실측 마감) → `작업 8`(Impeccable UI)이다.** 작업 6의 코드·리허설은 끝났고, 남은 것은 **실제 07:05 수집이 저장소에 들어오는지**를 증명하는 일이다(지금까지 0건). 그 3일 성공 뒤에 B단계(기흥구 30단지) 확장 여부를 사용자에게 묻는다.
> **작업 순서**: **작업 7 → 작업 8 → 사용자 선행 4건(§6-5)**. 작업 1~5는 전부 완료됐다(다시 만들지 않는다). 작업마다 `git pull --rebase` → `pytest` → `npm run build` → 커밋 → `git push origin main`.
> **주의**: `.github/workflows/*.yml` 은 **PC에서만** 푸시할 수 있다(Pickle 쪽 GitHub App에 `workflows` 권한 없음). 이 문서의 워크플로 관련 항목은 PC 작업자 몫이다.
> **PC에서 붙여넣을 한 줄**: `E:\project\2027\sweethome 폴더에서 git pull 후 GEMINI_NEXT_TASKS.md 작업 7(7-1 PC 07:05 자동 수집 진단 1건 · 7-2 Actions 스케줄 지연 문구)를 끝내고, 이어서 작업 8(npx impeccable detect baseline → 모바일 표·차트 가독성)을 진행하고, 각 커밋마다 pytest·npm run build 통과를 확인해 push해줘`
> **추가(2026-12-04)**: 사용자 요청으로 **작업 5(등록 매물·호가 분석)**를 신설했다. **A단계는 `v1.18.0`~`v1.20.0`에서 완료**(실수집 성공)됐고, 남은 것은 작업 6(운영 검증)이다.

---

## 📉 작업 7. 07:05 자동 수집 실측 마감 — "돌았다"는 증거가 아직 없다 (2026-12-08 실측 · **P0 · 지금 할 작업**)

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

*기준 커밋 `726c4a3`(`v1.21.2`, 2026-12-08 16:30 KST) · 2026-12-08 22:50 갱신 · 다음: **작업 7-1(07:05 실측 진단)** → 7-2(스케줄 지연 표기) → **작업 8(Impeccable)** → 성공 3일 누적 후 B단계 확장 여부를 사용자에게 묻는다*
