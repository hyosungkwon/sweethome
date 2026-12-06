# GEMINI_NEXT_TASKS.md — SweetHome 다음 작업 지시서

> **읽는 사람**: PC에서 Antigravity(`agy`) / Gemini CLI로 이 저장소를 구현하는 작업자.
> **먼저 읽을 것**: `AGENTS.md`(버전·검증·보안 규칙, 충돌 시 이 문서보다 우선) → `README.md` → `PHASE13_NEXT_PLAN.md`(Phase 13 실행 계획, **A-1~B-4 전부 완료**) → 이 문서.
> **작성 기준**: 2026-12-06 23:50 KST · `main` = `v1.19.0` · 라이브 <https://hyosungkwon.github.io/sweethome/>
> **갱신(2026-12-06 23:50)**: **작업 1 · 작업 2(코드 정합성) · 작업 3(스케줄 확인) · 작업 4-3 · 작업 5(워크플로 스텝) 모두 완료 (`v1.19.0`)**. 남은 것은 사용자 선행/결정 사항 4건뿐이다: ⑴ `watch_targets.json` `1040` 목표가 최종 확정, ⑵ 공공데이터포털 전월세 API 활용신청 후 `rent_months` 12 전환, ⑶ NAS n8n에 `n8n/sweethome-alert-v2.json` 임포트 및 GitHub Secret(`TELEGRAM_*`) 등록, ⑷ 네이버 429 차단 대응(수동/NAS `listings_manual.json` 공급 여부).
> **작업 순서**: **작업 5 A단계 ✅ 완료(실수집 확인만 남음) → 1 → 2 → 3 → 4-3**. 작업마다 `git pull --rebase` → `pytest` → `npm run build` → 커밋 → `git push origin main`.
> **추가(2026-12-04)**: 사용자 요청으로 **작업 5(등록 매물·호가 분석)**를 신설했다. 번호는 마지막이지만 **다른 작업보다 먼저 착수한다**(5-8 구현 순서 참고).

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

**라이브 실측(2026-12-04 02:50, `data/meta.json`)**
```text
total_transactions 64,835 / total_transactions_unique 64,835 / canceled 3,557 / direct 2,149
total_rents 0 (활용신청 전) / total_predictions 1,387 (eligible 1,387)
backfill_status: 6개 구 전부 35/35개월 = 100.0% · 당월 신고 대기 표기 정상
exported_at 2026-12-03 23:49
```
- `data/alerts.json`에는 실제 알림 2건이 이미 있다(힐스테이트기흥 84㎡ 2026-12-01 10.21억 = 목표 11억 이하 / 3개월 중위 대비 −5%).
- `backend/main.py`의 FastAPI `version="1.17.0"`과 `/` 안내 문구가 서로 다르다(아래 작업 4).
- **등록 매물(호가) 파일은 생성됐지만 `available: false`** — 6단지 네이버 단지번호는 입력했으나(2026-12-04), 이 환경에서 `new.land.naver.com` 이 타임아웃/`TOO_MANY_REQUESTS` 로 막혀 실제 수집이 아직 성공하지 못했다. 웹은 "매물 정보 없음"을 띄우고 빌드·배포는 정상이다. 07:00 Actions 또는 PC에서 `--source naver --dry-run` 으로 첫 성공을 확인한다.

---

## 작업 5. 등록 매물(호가·급매·변동) 수집 및 실거래 대비 분석 의견 — 웹 + 텔레그램 (**P0 · 최우선 착수**)


**구현 현황 (2026-12-04 04:00 KST · `v1.18.0`)** — 코드·문서·테스트·배포까지 끝났고, 남은 것은 **실제 수집 성공 1회 확인**과 **PC 전용 워크플로 수정**이다.

| 단계 | 상태 | 실제 위치 / 남은 일 |
|---|---|---|
| 5-1 스키마(`listings_index.json` / `list_<lawd>.json`) | ✅ | `backend/scripts/collect_listings.py` · 두 파일 모두 저장소에 커밋됨(현재 `available:false`) |
| 5-2 수집 전략(네이버 → 수동 → none) | ✅ 코드 / ⏳ 실수집 | `--source naver\|manual\|none`, `--from-file`, `--complex`, `--dry-run` · `import_listings.py` · `config/listing_sources.json` 6단지 네이버 번호 입력(2026-12-04) · **이 환경에서 네이버 접속 차단으로 실수집 미확인** |
| 5-3 의견 템플릿(6규칙)·`next_floor_tx` | ✅ | `backend/services/listing_analysis.py` (`build_complex_opinion`·`build_summary_opinion`), 표본 3건 미만이면 `null` |
| 5-4 웹 UI | ✅ | `frontend/src/pages/ComplexDetail.jsx`(`ListingBoard`), `Dashboard.jsx`(`WatchlistMiniCard` 배지), `frontend/src/api/listings.js` · 새 라우트 없음 |
| 5-5 텔레그램 | ✅ | `notify_alerts.py`(`LISTING_BARGAIN`·`LISTING_PRICE_CUT`, `listing_id` 중복키, 5건 상한) · `export_static.py` 알림 생성 |
| 5-6 수용 기준 | 대부분 ✅ | 실패 경로·표본부족·재발송 차단·5건 상한 모두 테스트로 고정(`backend/tests/test_listings.py` 27건). **남음: 실제 매물 데이터 1건 이상** |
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

*기준 커밋 `v1.18.0`(`9db48ab`, 2026-12-04 04:00) · 다음 갱신: 07:00 스케줄 실행 확인 + 실제 매물 수집 성공 후*
