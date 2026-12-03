# GEMINI_NEXT_TASKS.md — SweetHome 다음 작업 지시서

> **읽는 사람**: PC에서 Antigravity(`agy`) / Gemini CLI로 이 저장소를 구현하는 작업자.
> **먼저 읽을 것**: `AGENTS.md`(버전·검증·보안 규칙, 충돌 시 이 문서보다 우선) → `README.md` → `PHASE13_NEXT_PLAN.md`(Phase 13 실행 계획, **A-1~B-4 전부 완료**) → 이 문서.
> **작성 기준**: 2026-12-04 02:55 KST · `main` = `5fc58ae`(`v1.17.0`) · 라이브 <https://hyosungkwon.github.io/sweethome/>
> **작업 순서**: 작업 1 → 2 → 3 → 4. 작업마다 `git pull --rebase` → `pytest` → `npm run build` → 커밋 → `git push origin main`.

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

**라이브 실측(2026-12-04 02:50, `data/meta.json`)**
```text
total_transactions 64,835 / total_transactions_unique 64,835 / canceled 3,557 / direct 2,149
total_rents 0 (활용신청 전) / total_predictions 1,387 (eligible 1,387)
backfill_status: 6개 구 전부 35/35개월 = 100.0% · 당월 신고 대기 표기 정상
exported_at 2026-12-03 23:49
```
- `data/alerts.json`에는 실제 알림 2건이 이미 있다(힐스테이트기흥 84㎡ 2026-12-01 10.21억 = 목표 11억 이하 / 3개월 중위 대비 −5%).
- `backend/main.py`의 FastAPI `version="1.17.0"`과 `/` 안내 문구가 서로 다르다(아래 작업 4).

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
1. 2026-12-04 07:00 KST 이후 확인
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
| 1 | `backend/main.py:267` | `/` 안내 문구가 `"SweetHome API v1.13.1 가동 중"` **하드코딩** — 실제 앱 버전은 `1.17.0` | `app.version`을 참조해 문구 생성. 버전 올릴 때 같이 바뀌게 |
| 2 | `backend/scripts/notify_alerts.py` | `state/alert_sent.json`이 없으면(캐시 만료) `alerts.json` 전체를 신규로 보고 **옛 알림을 다시 발송** | `sent_at`이 24시간 이내인 항목은 발송 완료로 시드(작업 1-5와 동일 수정) |
| 3 | `.github/workflows/update-snapshot.yml` | `notify` 스텝이 `continue-on-error: true`라 **키 미설정도 조용히 통과** | 로그에 "TELEGRAM_BOT_TOKEN 미설정 — 발송 생략"을 명시적으로 남긴다(실패는 아님) |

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

# 알림 미리보기(발송 없음)
python backend/scripts/notify_alerts.py --dry-run

# Actions
gh run list -R hyosungkwon/sweethome --limit 5
```

*기준 커밋 `5fc58ae`(`v1.17.0`) · 다음 갱신: 작업 1~4 완료 후*
