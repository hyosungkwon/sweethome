# SweetHome NAS n8n 워크플로 (v2 — 신규 실거래 감지 전담)

> **목적 (작업 1)**: NAS `SweethomeK`(07:15)와 GitHub Actions B-3(07:00)의 **텔레그램 알림 중복 발송과 목표가 불일치를 0으로 정리**합니다.

---

## 1. 채널별 역할 분리 (중복 0 원칙)

| 발송 채널 | 출처 태그 | 시각 (KST) | 담당 판정 | 감시 목록 소스 |
|---|---|---|---|---|
| **GitHub Actions (웹 · B-3)** | `[웹·07:00]` | 매일 07:00 | **목표가 도달(`BELOW_TARGET`) · 급매(`DISCOUNT_5`) · 52주 신저가(`NEW_LOW_52W`) · 매물 급매/호가인하(`LISTING_*`)** | 루트 [`watch_targets.json`](../watch_targets.json) |
| **NAS n8n (`SweethomeK` v2)** | `[NAS·07:15]` | 매일 07:15 | **신규 계약 신고 감지 요약만** (목표가·급매 판정 없음) | 위 `watch_targets.json` HTTP 동적 로드 |

- `watch_targets.json` 한 파일만 수정해 GitHub `main`에 푸시하면 **웹(Actions)과 NAS(n8n v2) 양쪽 감시 목록이 동시에 반영**됩니다.
- 목표가·감시 단지 변경 이력이 모두 Git 커밋으로 남습니다.

---

## 2. 노드별 판정·동작표 (`sweethome-alert-v2.json`)

| 순서 | 노드명 | 타입 | 하는 일 (판정 여부) |
|---|---|---|---|
| 1 | `Schedule Trigger (07:15 KST)` | Schedule | 매일 오전 07:15 (Asia/Seoul) 트리거 |
| 2 | `Fetch watch_targets.json` | HTTP Request | GitHub `main/watch_targets.json`을 HTTP GET으로 조회 (단지명·목표가 하드코딩 없음) |
| 3 | `Build MOLIT Queries` | Code | 감시 대상 `lawd_cd` 중복 제거 후 당월·전월 `YYYYMM` 조회 파라미터 생성 |
| 4 | `Fetch MOLIT Recent Deals` | HTTP Request | 국토부 `RTMSDataSvcAptTradeDev` API 조회 (`$env.MOLIT_API_KEY` 사용) |
| 5 | `Filter New Deals Only (No Target Judgment)` | Code | ① 해제 신고(`cdealType`) 제외 ② `watch_targets.json`의 단지명·평형(`±3.5㎡`) 매칭 ③ `staticData.seenDeals`로 30일 중복 차단 ④ **목표가·급매 판정 없이** 신규 신고 1줄 요약 메시지(`[NAS·07:15]`) 생성 |
| 6 | `IF Has New Deals` | IF | `hasNew === true`일 때만 텔레그램 발송 분기 |
| 7 | `Send Telegram [NAS·07:15]` | HTTP Request | 텔레그램 Bot API로 요약 메시지 1통 발송 (`$env.TELEGRAM_BOT_TOKEN`, `$env.TELEGRAM_CHAT_ID`) |

---

## 3. NAS n8n 임포트 및 롤백 방법

### 사전 준비 (n8n 환경변수)
민감 정보는 워크플로 JSON에 저장하지 않습니다. NAS Docker/n8n 환경변수에 아래 3개 값을 설정하세요.

- `MOLIT_API_KEY` — 공공데이터포털 국토부 실거래가 API 키
- `TELEGRAM_BOT_TOKEN` — 텔레그램 봇 토큰
- `TELEGRAM_CHAT_ID` — 수신할 텔레그램 Chat ID

### 임포트 절차 (v1 유지 · 무중단 전환)
1. NAS n8n 대시보드 → **Workflows → Add workflow → Import from File** 클릭
2. 이 저장소의 [`n8n/sweethome-alert-v2.json`](sweethome-alert-v2.json) 업로드
3. **기존 v1 워크플로는 삭제하지 말고 그대로 둔 상태**에서 v2의 **Test workflow**를 1회 실행해 정상 동작 및 `[NAS·07:15]` 메시지 수신 확인
4. 확인 완료 후: **기존 v1 비활성화(Active OFF) → v2 활성화(Active ON)**

### 롤백 방법
- v2를 임포트하지 않은 상태에서는 기존 v1이 그대로 동작합니다.
- 전환 후 문제가 생기면 v2 **Active OFF → v1 Active ON**으로 즉시 원복할 수 있습니다.

---

## 4. 주의사항

- `watch_targets.json`의 `1040`(기흥역더퍼스트푸르지오) 목표가는 소유자 최종 확정 전까지 `95000`(9.5억)으로 유지하며 `TODO(owner)` 메모를 남겨 두었습니다. 확정 후 `watch_targets.json`만 수정하면 됩니다.
- **매물(호가) 알림은 웹(`[웹·07:00]`) 단독 발송**합니다. NAS v2에는 매물 알림을 추가하지 않습니다.
