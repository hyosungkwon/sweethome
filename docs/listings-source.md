# 등록 매물(호가) 수집 출처·정책 — 작업 5 (A단계)

> `backend/scripts/collect_listings.py` · `import_listings.py` 가 어떤 출처를 어떤 규칙으로 쓰는지,
> 그리고 **무엇을 하지 않는지**를 날짜와 함께 남긴다(작업 5-2 요구).

## 1. 이 데이터가 하는 일

SweetHome은 원래 국토부에 **신고가 끝난 실거래**만 보여준다. 실거래는 계약 후 30~60일 늦게 들어오므로
"지금 시장"이 아니다. 그래서 기흥역세권 6개 단지의 **현재 등록 매물 호가**를 실거래 3개월 중위가와
나란히 놓아, 매일 아침 손으로 하던 비교(예: 2026-11-30 `기흥역더퍼스트푸르지오 102동 803호 8층`
10억 2,000만 → 9억 7,000만 급매, 3개월 중위 대비 +4.3%)를 자동화한다.

- 범위: **A단계 = 기흥역세권 6단지 · 전용 84㎡ · 매매 매물만**
  (`1040` 기흥역더퍼스트푸르지오, `17` 기흥역센트럴푸르지오, `33` 기흥역파크푸르지오,
  `37` 기흥역 롯데캐슬 레이시티, `96` 기흥역더샵, `36` 힐스테이트기흥)
- 제외: 전월세·오피스텔·상가·분양권, 84㎡대(82.0~87.0㎡) 밖 평형.

## 2. 출처 우선순위

| 순위 | 출처 | 조건 | 비고 |
|---|---|---|---|
| 1 | 네이버 부동산 매물 목록(비공식 JSON `new.land.naver.com/api/articles/complex/{no}`) | `config/listing_sources.json` 에 `naver_complex_no` 가 큐레이션된 단지만 | 공식 오픈 API 없음 · 봇 차단 가능 |
| 2 | 호갱노노(비공식) | 1순위가 **3일 연속** 실패한 단지만 | A단계에서는 미구현(같은 출처를 동시에 두드리지 않는다) |
| 3 | `listings_manual.json` (수동·NAS n8n·로컬 브라우저) | 파일이 있을 때 | `import_listings.py` 로 같은 스키마로 정규화 |
| — | `--source none` | 검증용 | "수집 실패" 경로를 강제로 재현 |

### 2026-12-04 매핑 기록 — 네이버 단지번호 6개 입력

| 단지 | 네이버 `complexes/{no}` | 확인 방법 |
|---|---|---|
| 1040 기흥역더퍼스트푸르지오 | 109893 | 단지 링크를 주소(기흥역로 16)·세대수(561)로 대조 |
| 17 기흥역센트럴푸르지오 | 110526 | 위와 동일 |
| 33 기흥역파크푸르지오 | 111334 | 위와 동일 |
| 37 기흥역 롯데캐슬 레이시티 | 109108 | 단지 링크를 주소(기흥역로 9)·세대수(260)로 대조 |
| 96 기흥역더샵 | 111385 | 위와 동일 |
| 36 힐스테이트기흥 | 109996 | 위와 동일 |

- 이름 자동 매칭은 여전히 쓰지 않는다. 위 번호는 각 단지의 네이버 부동산 단지 링크에서 가져와
  주소·세대수로 대조했고, 수집기가 응답의 `complexName` 을 설정 이름과 비교해 **다르면 그 단지만 건너뛴다.**
- **아직 실제 매물 수집은 성공하지 못했다.** 2026-12-04 03:5x KST에 이 작업 환경에서
  `new.land.naver.com` 은 접속 타임아웃(shell) / `TOO_MANY_REQUESTS`(브라우저)로 막혔다.
  수집기는 이 경우 단지별 실패 사유를 남기고 `available:false`(이전 데이터 있으면 `stale:true`)로 내보낸다.
- 다음 확인 지점: 07:00 GitHub Actions 실행(데이터센터 IP도 차단될 수 있음) 또는 사용자 PC에서
  `python backend/scripts/collect_listings.py --source naver --complex 1040 --dry-run`.
  응답이 0건이면 "매물 0건(응답 스키마/면적 필터 확인 필요)"으로 **그 단지만 이전 데이터를 유지**한다.
- Actions IP가 계속 막히면 3순위(수동 파일)가 실제 경로가 된다: PC 브라우저 확장·NAS n8n 으로
  `listings_manual.json` 을 만들어 저장소에 올리면 웹·텔레그램이 그대로 동작한다.

## 3. 요청 예절·상한 (2026-12-04 확정)

- 하루 1회(07:00 스냅샷), **단지당 최대 3페이지**, **전체 60요청 이내**, 요청 간 2.5초, **전체 5분 상한**
  (`request_policy.max_seconds_total` — 넘으면 남은 단지는 다음 실행으로 미루고 `stale` 유지).
- 실패 시 백오프 5초 → 15초 → 45초, 최대 3회. `403/429` 는 즉시 그 단지만 실패로 기록.
- 브라우저 UA·`Referer: https://new.land.naver.com/` 를 쓰되 **로그인 쿠키·개인 세션은 쓰지 않는다**.
- `robots.txt`·이용약관 위반이 확인되면 **수집을 중단하고 3순위(수동 파일)로 전환**하며, 그 판단을 이 문서에
  날짜와 함께 남긴다. (현재까지 위반 확인된 바 없음 — 2026-12-04)

## 4. 하지 않는 것 (저작권·개인정보)

- 화면 캡처·HTML 원문을 저장/커밋하지 않는다. 매물 JSON 필드만 남긴다.
- 중개사 상호·전화번호를 저장하지 않는다. 같은 주소 매물 수(`realtor_count`)만 숫자로 둔다.
- `prev_asking_price` 는 **우리 스냅샷(어제 파일)** 에서만 가져온다. 출처가 주지 않으면 `null` + `"유지"`.
- `status: "삭제"` 를 "계약됨·판매됨"으로 표기하지 않는다. (목록에서 내려간 것일 뿐)
- 실거래 표본 3건 미만이면 중위·갭·급매 판정은 전부 `null` — 추정값으로 채우지 않는다.

## 5. 출력 파일

| 파일 | 소비처 | 내용 |
|---|---|---|
| `frontend/public/data/listings_index.json` | 대시보드·관심단지 배지, 텔레그램 | 단지별 `count/min_asking/median_asking/new_count/cut_count/removed_count/bargain_count/tx_median_3m/ask_gap_pct/stale/as_of` |
| `frontend/public/data/list_41463.json` | 단지 상세 | 단지별 매물 배열 + `tx_median_3m` · `next_floor_tx` · `complex_opinion` |

수집이 실패하면 두 파일 모두 `{"available": false, "reason": "…"}` 로 나가고 UI는
"매물 정보 없음 — 매일 07:00 수집(현재 수집 실패/미지원)"을 띄운다. **빌드·배포는 실패시키지 않는다.**

### 상태·변동 규칙

- `status`: `신규`(오늘 처음 봄) / `하락`(`prev > 현재`) / `상승` / `유지` / `삭제`(어제 있었는데 오늘 없음).
  `삭제`는 배열에서 빼지 않고 `last_seen` 유지, **7일 뒤 제거**.
- `change_amount`/`change_pct`: 우리 스냅샷 대비. `cut_count` = 오늘 호가가 내린 매물 수(금액 무관).
- `gap_pct = (호가 − 실거래 3개월 중위) / 중위 × 100` (소수 1자리, **양수 = 호가가 비쌈**).
- `is_bargain` = `gap_pct <= 0` **또는** `change_pct <= -3`.
- `next_floor_tx` = 같은 단지·84㎡ 최근 3개월 실거래 중 **매물과 층이 가장 가까운 1건**(동점이면 최신).
- 기준일(`as_of`, `ref_date`) = 스냅샷 최신 실거래일(`meta.data_latest_deal_date`). 3개월 창은 그 날짜에서 계산한다.

## 6. 수동 파일(`listings_manual.json`) 형식

저장소 루트(또는 `--file` 로 지정한 경로)에 둔다. 세 형식을 모두 받는다.

```json
{
  "source": "manual",
  "collected_at": "2026-12-04 06:50",
  "complexes": {
    "1040": [
      {
        "listing_id": "102-803",
        "dong": "102",
        "floor": 8,
        "total_floor": 37,
        "area": 84.92,
        "asking_price": 97000,
        "confirmed_date": "2026-11-20",
        "realtor_count": 6
      }
    ]
  }
}
```

- `listing_id` 를 생략하면 `sha1(단지:동:층:면적:호가)` 앞 12자를 쓴다. 호가가 바뀌면 키도 바뀌므로,
  병합 단계에서 **(동, 층, 전용면적)** 2차 매칭으로 `prev_asking_price`·`하락` 상태를 복원한다.
- 키 별칭 허용: `price`/`asking_price`, `area`/`exclusive_area`, `floor`/`floor_info`(`"8/37"`), `articleNo`/`id`.
- 가격은 만원 정수 또는 `"9억 7,000"` 표기 모두 허용.
- `--dry-run` 으로 파일을 쓰지 않고 단지별 매물 수·실거래 중위만 확인할 수 있다.

## 7. 실행

```bash
# 수집 실패 경로 검증(빌드가 깨지지 않는지)
python backend/scripts/collect_listings.py --source none

# 수동 파일 반영
python backend/scripts/import_listings.py --file listings_manual.json

# 네이버 수집(단지번호 큐레이션 후)
python backend/scripts/collect_listings.py --source naver --complex 1040 --dry-run

# 07:00 파이프라인에서는 update_snapshot.py 가 자동 호출(실거래 적재 뒤, export 앞)
python backend/scripts/update_snapshot.py --skip-listings   # 끄기
```

## 8. 텔레그램 알림

- `LISTING_BARGAIN`(목표가 이하·급매 신규/하락 매물), `LISTING_PRICE_CUT`(호가 1,000만 원 이상 인하).
- `LISTING_SOLD` 는 만들지 않는다 — 매물 삭제는 계약을 뜻하지 않는다.
- 중복 방지 키: `LISTING_*:listing:{listing_id}` (ID 없으면 `단지:동:층:호가`; 층이 없고 구간만 있으면 `저층`/`중층`/`고층`).
- 한 통에 최대 5건, 나머지는 "외 N건" 1줄 + 라이브 링크. 하루 1회(07:00).
- 상태 파일(`state/alert_sent.json`)이 사라져도 `alerts.json` 의 `sent_at` 이 24시간 이내이고
  30분 넘게 지난 항목은 발송 완료로 시드해 재발송하지 않는다(방금 만든 알림은 정상 발송).

## 9. 층수 해석 규칙 (`해당층/총층`)

`floorInfo` 문자열은 아래처럼 해석한다(`parse_floor_info`).

| 네이버 표기 | floor | total_floor | floor_label |
|---|---|---|---|
| `8/37` · `8층/37층` | 8 | 37 | `8층` |
| `37/37층` | 37 | 37 | `37층` |
| `저/37층` · `저(1~12층) / 37층` | null | 37 | `저층` |
| `중/38층` · `고/46층` | null | 38/46 | `중층` / `고층` |

- 2026-12-07 (`v1.21.2`) 이전에는 구간 표기의 뒤 숫자(총층)를 `floor`로 읽어 `102동 37층`처럼 표시했다.
  각 매물 페이지의 `해당층/총층`을 직접 확인해 이미 저장된 40건을 정정했고 근거는
  `docs/floor-label-repairs-2026-12-07.json` 에 남긴다(`backend/scripts/repair_listing_floor_labels.py`).
- 구간 표기에는 정확한 층이 없으므로 "같은 층 실거래" 비교는 생략한다(추정 금지).

## 10. 남은 일 및 실측 이력

1. **2026-12-07 로컬 PC Playwright 실수집 성공 (`v1.20.0`)**: 단순 `urllib`/Actions IP에서는 `429`/`TimeoutError`가 발생했으나, 로컬 Windows PC에서 실제 Chromium 브라우저 세션(`backend/scripts/collect_listings_playwright.py`)으로 기흥역세권 6단지 84㎡ 전수 수집 성공(실패 0건 · 12요청 · `1040` 20건 / `17` 20건 / `33` 7건 / `37` 18건 / `96` 9건 / `36` 10건 · `listings_available: true`).
2. **매일 07:05 Windows 작업 스케줄러 연동**: `scripts/register_listings_task.ps1` → `SweetHome_Daily_Listings_0705` 등록 완료. 매일 `scripts/run_listings_pc.ps1`이 `git pull --rebase` → Playwright 수집 → `list_41463.json`·`listings_index.json`·`meta.json` 커밋·푸시 수행.
3. 3일간 실제 수집 성공률을 보고 B단계(기흥구 84㎡ 거래량 상위 30단지) 확장 여부를 **사용자에게 묻는다**(임의 확장 금지).
