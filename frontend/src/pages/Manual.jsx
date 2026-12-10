import { useState } from 'react'
import { api, IS_STATIC_MODE } from '../api/client'
import { APP_VERSION } from '../constants/appVersion'

export default function Manual() {
  return (
    <div className="max-w-3xl space-y-8">
      <div>
        <h1 className="text-lg sm:text-xl font-bold text-gray-100">사용 매뉴얼</h1>
        <p className="text-xs sm:text-sm text-gray-500 mt-0.5">SweetHome 부동산 AI 분석 플랫폼 · {APP_VERSION} (3년치 수집 · 실거주 의사결정 스위트)</p>
      </div>

      {/* 빠른 시작 */}
      <Section title="🚀 빠른 시작 (3단계)">
        <ol className="space-y-3">
          <Step n={1} title="내 정보 등록">
            상단 <Kbd>내 정보</Kbd> 버튼 → 보유 현금, 연소득, 기존 대출 상환액, 무주택 여부 입력.
            이 정보가 있어야 <b>예산 적합도</b>, <b>예산 맞춤 단지 필터</b>, <b>종합 점수 D항목(20점)</b>이 계산됩니다.
          </Step>
          <Step n={2} title="모바일 홈 화면 추가 & 기기 동기화">
            모바일 브라우저 메뉴에서 <Kbd>홈 화면에 추가</Kbd>를 누르면 앱처럼 풀스크린으로 사용할 수 있습니다.
            PC와 모바일 간 관심 단지·프로필 이동은 <Kbd>내 정보 → 백업 · 기기 동기화</Kbd> 탭을 이용하세요.
          </Step>
          <Step n={3} title="단지 분석">
            대시보드 빠른 검색 또는 지역탐색에서 아파트 클릭 → 평형 선택 → <Kbd>AI 시세 예측</Kbd> · <Kbd>지금 살까요?</Kbd> 확인.
          </Step>
        </ol>
      </Section>

      {/* 페이지별 설명 */}
      <Section title="📋 페이지별 기능">
        <div className="space-y-5">

          <PageBlock icon="🏠" name="대시보드" path="/">
            <Row label="요약 바">
              보유 현금 · 관심 단지 수 · 이달 알림 건수 · 예산 적합 단지 수를 한눈에 확인.
            </Row>
            <Row label="추천 TOP 5">
              즐겨찾기 단지를 종합 점수 순으로 정렬. 원형 게이지로 점수 시각화.
              카드를 클릭하면 단지 상세 팝업 오픈.
            </Row>
            <Row label="관심 단지 모니터링">
              즐겨찾기 전체 목록과 목표가 달성률 바를 최대 6개 표시.
              <Kbd>전체 보기 →</Kbd> 클릭 시 즐겨찾기 페이지 이동.
            </Row>
            <Row label="뉴스 하이라이트">
              impact 4점 이상 주요 뉴스 최대 3건. 뉴스가 없으면 뉴스 페이지에서 수집 필요.
            </Row>
          </PageBlock>

          <PageBlock icon="🗺️" name="지역탐색" path="/explorer">
            <Row label="지역 선택">
              시·도 → 구·군 → 동 순서로 드롭다운 선택. 동 선택 후 <Kbd>데이터 수집</Kbd> 클릭.
            </Row>
            <Row label="기간 설정">
              수집 기간(3·6·12·24·36개월) 선택 가능. 처음엔 12개월 이상 추천.
            </Row>
            <Row label="검색">
              단지명 검색창에 한 글자 이상 입력하면 실시간 드롭다운 표시.
              Enter 또는 항목 선택 시 필터 적용. <Kbd>초기화</Kbd> 버튼으로 해제.
            </Row>
            <Row label="단지 클릭">
              아파트 카드 클릭 → 상세 팝업 오픈 (URL 이동 없음).
            </Row>
          </PageBlock>

          <PageBlock icon="📈" name="단지 상세" path="팝업 또는 /complex/:id">
            <Row label="평형 탭">
              상단 버튼(59㎡, 84㎡ 등)으로 평형 선택. <b>평형을 선택해야</b> 예측·점수 기능 활성화.
            </Row>
            <Row label="시세 차트">
              기간 버튼(3개월~3년)으로 범위 조절. 빨간 점=전고점, 파란 점=최저가.
              평형 선택 후 예측을 실행하면 주황 점선(예측 라인)과 신뢰구간이 오버레이.
            </Row>
            <Row label="AI 가격 예측">
              평형 선택 → <Kbd>예측 실행</Kbd> 클릭. 시계열 모델이 3·6·12개월 후 가격과 80% 신뢰구간을 예측.
              <ul className="mt-1 ml-3 space-y-0.5 text-gray-500">
                <li>• 신뢰도 높음 ⭐⭐⭐ — 30개월 이상 데이터 (3년 기준)</li>
                <li>• 신뢰도 보통 ⭐⭐ — 18~29개월 데이터</li>
                <li>• 신뢰도 낮음 ⭐ — 12~17개월 (점수 20% 하향)</li>
                <li>• 불가 — 12건 미만 (예측 불가)</li>
              </ul>
            </Row>
            <Row label="종합 투자 점수">
              평형 선택 → <Kbd>지금 살까요?</Kbd> 클릭. 100점 만점 레이더 차트와 판정 표시.
              내 정보 등록 시 예산 적합도 20점이 추가 반영됨.
            </Row>
            <Row label="즐겨찾기 추가">
              상단 <Kbd>☆ 즐겨찾기</Kbd> 버튼. 목표가·알림 유형을 설정할 수 있는 모달이 뜸.
            </Row>
          </PageBlock>

          <PageBlock icon="❤️" name="즐겨찾기" path="/watchlist">
            <Row label="목표가 수정">
              현재가 옆 목표가를 클릭하면 인라인 편집. 억 단위(예: 9.5 입력 시 9억 5천만원)도 지원.
            </Row>
            <Row label="달성률 바">
              목표가 대비 현재가 비율을 시각화. 100% 이상이면 목표가 달성.
            </Row>
            <Row label="예측 뱃지">
              예측이 실행된 단지는 12개월 예측 등락률 뱃지(📈/📉) 자동 표시.
            </Row>
            <Row label="지금 살까요?">
              <Kbd>📊 지금 살까요?</Kbd> 버튼 클릭 → 종합 점수 판정 패널 토글.
              다시 클릭하면 닫힘.
            </Row>
          </PageBlock>

          <PageBlock icon="📰" name="뉴스" path="/news">
            <Row label="뉴스 수집">
              우측 상단 <Kbd>뉴스 수집</Kbd> 버튼. 네이버·구글 RSS에서 부동산 관련 뉴스를 수집.
              매일 오전 7시 자동 수집 예약.
            </Row>
            <Row label="필터">
              감성(전체/호재/악재/중립) 탭과 지역 드롭다운으로 필터링.
            </Row>
            <Row label="impact 점수">
              ★ 1~5개. 교통·개발·규제 등 카테고리별 가중치로 산출된 영향도 점수.
            </Row>
            <Row label="지역 요약 바">
              상단 가로 스크롤 카드에 구별 7일간 호재/악재 건수 표시.
            </Row>
          </PageBlock>

          <PageBlock icon="🏦" name="대출계산기" path="/simulator">
            <Row label="사용법">
              주택 가격, 보증금, 대출 금리, 기간 입력 → 월 상환액·총 이자 계산.
              지역별 LTV 한도 자동 적용.
            </Row>
          </PageBlock>

          <PageBlock icon="💰" name="예산계산기" path="/calculator">
            <Row label="사용법">
              내 정보 기반으로 최대 구매 가능 금액 산출. DSR 40% 규제 적용.
            </Row>
          </PageBlock>
        </div>
      </Section>

      {/* 종합 점수 상세 */}
      <Section title="📊 종합 투자 점수 구성 (100점)">
        <div className="space-y-2">
          {[
            { label: 'A. 가격 예측 상승률', max: '35점', rows: [
              '+15% 이상 → 35점', '+10~15% → 28점', '+5~10% → 21점', '0~5% → 12점', '하락 예측 → 0점',
            ]},
            { label: 'B. 호재 뉴스 점수', max: '20점', rows: [
              '최근 30일 해당 구(구) 뉴스 (호재 impact 합계 − 악재 impact 합계)를 정규화',
              'net 점수 50 이상 → 20점 (비례 계산)',
            ]},
            { label: 'C. 전고점 대비 현재가', max: '25점', rows: [
              '-20% 이하 → 25점 (많이 빠진 저점 매수 기회)',
              '-10~20% → 18점', '-5~10% → 11점', '0~-5% → 5점', '전고점 초과 → 0점',
            ]},
            { label: 'D. 예산 적합도', max: '20점', rows: [
              '내 정보 기반 계산 (미등록 시 0점)',
              '여유 있게 가능(DSR≤37%) → 20점',
              '빠듯하게 가능(DSR≤40%) → 11점',
              '불가 → 0점',
            ]},
            { label: 'E. 신뢰도 보정', max: '보정', rows: [
              '예측 신뢰도 "낮음" → 전체 점수 × 0.8',
            ]},
          ].map(g => (
            <div key={g.label} className="card py-3 px-4">
              <div className="flex items-center justify-between mb-2">
                <p className="text-xs font-semibold text-gray-200">{g.label}</p>
                <span className="text-xs text-blue-400 font-bold">{g.max}</span>
              </div>
              <ul className="space-y-0.5">
                {g.rows.map((r, i) => (
                  <li key={i} className="text-xs text-gray-500">• {r}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="mt-3 space-y-1">
          <VerdictBadge score="80+ 점" icon="✅" label="매수 적극 검토" color="text-green-400 bg-green-900/20 border-green-800/50" />
          <VerdictBadge score="60~79점" icon="🟡" label="조건부 검토" color="text-yellow-400 bg-yellow-900/20 border-yellow-800/50" />
          <VerdictBadge score="60점 미만" icon="⏳" label="관망 권장" color="text-gray-400 bg-gray-800 border-gray-700" />
        </div>
      </Section>

      {/* 자동화 스케줄 */}
      <Section title="⏰ 자동 실행 스케줄">
        <div className="divide-y divide-gray-800 rounded-lg border border-gray-800 overflow-hidden">
          {[
            { time: '매일 06:00', job: '실거래가 수집', desc: '등록된 모든 동의 최신 실거래 데이터 갱신' },
            { time: '매일 07:00', job: '뉴스 수집', desc: '네이버·구글 RSS 부동산 뉴스 자동 수집 및 분석' },
            { time: '매주 일요일 02:00', job: 'AI 예측 배치', desc: '즐겨찾기 단지 및 거래 12건+ 단지 예측 갱신' },
            { time: '매주 월요일 08:00', job: '주간 리포트', desc: '텔레그램으로 TOP3 단지·목표가 근접·호재 뉴스 발송' },
          ].map(r => (
            <div key={r.time} className="flex flex-col sm:flex-row sm:items-start gap-1 sm:gap-3 px-4 py-3">
              <span className="text-xs text-blue-400 font-mono sm:w-36 flex-shrink-0">{r.time}</span>
              <div>
                <p className="text-xs font-medium text-gray-200">{r.job}</p>
                <p className="text-xs text-gray-500 mt-0.5">{r.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </Section>

      {/* 팁 */}
      <Section title="💡 활용 팁">
        <ul className="space-y-2">
          {[
            '처음 사용 시 내 정보를 먼저 등록하세요. 예산 점수 20점이 추가되고 즐겨찾기·탐색 카드에 매수가능 뱃지가 표시됩니다.',
            '데이터가 없는 단지는 지역탐색에서 해당 동의 데이터를 수집해야 합니다. 기간은 12개월 이상 권장합니다.',
            '예측 실행 후 "지금 살까요?" 버튼을 누르면 예측 점수(30점)도 반영된 종합 점수를 확인할 수 있습니다.',
            '텔레그램 알림을 받으려면 .env 파일에 BOT_TOKEN과 CHAT_ID를 설정하고 /telegram/test API로 연결을 확인하세요.',
            '즐겨찾기의 목표가를 설정해두면 현재가가 목표가 이하로 내려갈 때 자동 알림을 받을 수 있습니다.',
            '뉴스 impact 점수가 4 이상인 주요 뉴스는 대시보드 하이라이트에 노출되고 텔레그램으로 즉시 발송됩니다.',
          ].map((tip, i) => (
            <li key={i} className="flex gap-2 text-xs text-gray-400">
              <span className="text-blue-500 flex-shrink-0 mt-0.5">•</span>
              {tip}
            </li>
          ))}
        </ul>
      </Section>

      {/* 텔레그램 연동 테스트 — 로컬 API 모드에서만 노출(공개 페이지에는 서버가 없다) */}
      {!IS_STATIC_MODE && (
      <Section title="📱 텔레그램 알림 연동 테스트">
        <TelegramTest />
        <div className="mt-4 space-y-3 text-xs text-gray-500">
          <p className="font-medium text-gray-400">텔레그램 봇 설정 방법</p>
          <ol className="space-y-2 ml-1">
            <li className="flex gap-2">
              <span className="text-blue-400 flex-shrink-0">1.</span>
              텔레그램에서 <Kbd>@BotFather</Kbd> 검색 → <Kbd>/newbot</Kbd> 전송 → 봇 이름 입력 →
              발급받은 <b className="text-gray-300">BOT_TOKEN</b>을 복사
            </li>
            <li className="flex gap-2">
              <span className="text-blue-400 flex-shrink-0">2.</span>
              생성된 봇을 검색해서 <Kbd>/start</Kbd> 전송
            </li>
            <li className="flex gap-2">
              <span className="text-blue-400 flex-shrink-0">3.</span>
              브라우저에서 아래 URL 접속 → <b className="text-gray-300">result[0].message.chat.id</b> 값이 <b className="text-gray-300">CHAT_ID</b>
              <div className="mt-1 px-2 py-1.5 bg-gray-800 border border-gray-700 rounded font-mono break-all">
                https://api.telegram.org/bot<span className="text-orange-400">{'{'}</span>BOT_TOKEN<span className="text-orange-400">{'}'}</span>/getUpdates
              </div>
            </li>
            <li className="flex gap-2">
              <span className="text-blue-400 flex-shrink-0">4.</span>
              <span>
                <b className="text-gray-300">backend/.env</b> 파일에 두 줄 추가 후 서버 재시작:
                <div className="mt-1 px-2 py-1.5 bg-gray-800 border border-gray-700 rounded font-mono">
                  TELEGRAM_BOT_TOKEN=123456:ABC...<br />
                  TELEGRAM_CHAT_ID=123456789
                </div>
              </span>
            </li>
            <li className="flex gap-2">
              <span className="text-blue-400 flex-shrink-0">5.</span>
              위 <Kbd>테스트 메시지 발송</Kbd> 버튼으로 수신 확인
            </li>
          </ol>
        </div>
      </Section>
      )}

      {IS_STATIC_MODE && (
        <Section title="📱 알림 설정 안내">
          <p className="text-xs text-gray-400 leading-relaxed">
            공개 페이지(정적 스냅샷)에서는 서버를 직접 실행하지 않으므로 테스트 발송 버튼을 제공하지 않습니다.
            텔레그램 알림은 서버가 수집·정산을 마칠 때 자동으로 발송되며, 알림을 받으려면 봇 채팅방에서
            <span className="text-gray-300"> /start</span> 를 한 번 보내 두면 됩니다.
          </p>
        </Section>
      )}

      <p className="text-xs text-gray-600 pb-6">SweetHome v{APP_VERSION} · 개인 사용 목적의 비상업용 도구입니다.</p>
    </div>
  )
}

// ─── 서브 컴포넌트 ────────────────────────────────────────────────────────────

function Section({ title, children }) {
  return (
    <section className="space-y-3">
      <h2 className="text-sm font-bold text-gray-200 border-b border-gray-800 pb-2">{title}</h2>
      {children}
    </section>
  )
}

function Step({ n, title, children }) {
  return (
    <li className="flex gap-3">
      <span className="w-6 h-6 rounded-full bg-blue-600 text-white text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5">
        {n}
      </span>
      <div>
        <p className="text-xs font-semibold text-gray-200 mb-0.5">{title}</p>
        <p className="text-xs text-gray-400 leading-relaxed">{children}</p>
      </div>
    </li>
  )
}

function PageBlock({ icon, name, path, children }) {
  return (
    <div className="card space-y-2.5 py-4">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-base">{icon}</span>
        <span className="text-sm font-semibold text-gray-100">{name}</span>
        <span className="text-xs text-gray-600 font-mono">{path}</span>
      </div>
      {children}
    </div>
  )
}

function Row({ label, children }) {
  return (
    <div className="flex flex-col sm:flex-row gap-0.5 sm:gap-2">
      <span className="text-xs text-blue-400 font-medium sm:w-24 flex-shrink-0 leading-relaxed">{label}</span>
      <p className="text-xs text-gray-400 leading-relaxed flex-1">{children}</p>
    </div>
  )
}

function Kbd({ children }) {
  return (
    <span className="inline-block px-1.5 py-0.5 bg-gray-700 border border-gray-600 rounded text-xs text-gray-200 font-mono">
      {children}
    </span>
  )
}

function TelegramTest() {
  const [status, setStatus] = useState(null)  // null | 'loading' | 'ok' | 'error'
  const [result, setResult] = useState(null)

  async function handleTest() {
    setStatus('loading')
    setResult(null)
    try {
      const res = await api.testTelegram()
      if (res.ok) {
        setStatus('ok')
        setResult(res)
      } else {
        setStatus('error')
        setResult(res)
      }
    } catch (e) {
      setStatus('error')
      setResult({ error: e.message, fix: '백엔드 서버가 실행 중인지 확인하세요.' })
    }
  }

  return (
    <div className="card space-y-3">
      <div className="flex items-center gap-3 flex-wrap">
        <button
          onClick={handleTest}
          disabled={status === 'loading'}
          className="flex items-center gap-2 px-4 py-2 text-sm rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-medium transition-colors"
        >
          {status === 'loading' ? (
            <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
          ) : '📱'}
          {status === 'loading' ? '발송 중...' : '테스트 메시지 발송'}
        </button>

        {status === 'ok' && (
          <span className="flex items-center gap-1.5 text-sm text-green-400 font-medium">
            ✅ 발송 성공! 텔레그램을 확인하세요.
          </span>
        )}
        {status === 'error' && (
          <span className="text-sm text-red-400 font-medium">❌ 발송 실패</span>
        )}
      </div>

      {status === 'error' && result && (
        <div className="rounded-lg bg-red-900/10 border border-red-800/30 p-3 space-y-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-red-400">오류 단계</span>
            <span className="px-1.5 py-0.5 bg-red-900/40 border border-red-800/50 rounded text-xs text-red-300 font-mono">
              {result.stage || 'unknown'}
            </span>
          </div>
          <p className="text-xs text-red-300">{result.error}</p>
          {result.fix && (
            <div className="pt-1 border-t border-red-800/30">
              <p className="text-xs text-gray-400 font-medium mb-1">해결 방법</p>
              <p className="text-xs text-gray-500 whitespace-pre-line">{result.fix}</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function VerdictBadge({ score, icon, label, color }) {
  return (
    <div className={`flex items-center gap-3 px-3 py-2 rounded-lg border text-xs ${color}`}>
      <span className="font-mono w-16 flex-shrink-0">{score}</span>
      <span>{icon} {label}</span>
    </div>
  )
}
