/**
 * 데이터셋별 출처·기준시각·다음 갱신·지연 여부 표기를 한 형식으로 모아 둔다(P1).
 *
 * 화면마다 "데이터 기준 …", "출처: …", "갱신 …" 처럼 제각각이던 문구를
 * `출처 {source} · 기준 {asOf} · 다음 갱신 {next} · {지연/한계}` 순서로 통일한다.
 */

export const DATASETS = {
  sale: {
    label: '실거래가(매매)',
    source: '국토교통부 실거래가 공개시스템',
    // 스냅샷 갱신 주기 (.github/workflows/update-snapshot.yml — 매일 07:00 KST)
    everyDayHour: 7,
    lagNote: '신고 지연 최대 30일',
  },
  rent: {
    label: '전월세 실거래',
    source: '국토교통부 RTMSDataSvcAptRent',
    everyDayHour: 7,
    lagNote: '신고 지연 최대 30일',
  },
  listing: {
    label: '매물 호가',
    source: '네이버 부동산 중개사 등록 호가',
    everyDayHour: 7,
    lagNote: '등록·수정 시점 기준(실거래 아님)',
  },
  prediction: {
    label: 'AI 예측가',
    source: 'Prophet 시계열(최근 36개월 실거래)',
    everyDayHour: 7,
    lagNote: '과거 패턴의 연장 · 오차 가능',
  },
  news: {
    label: '뉴스',
    source: '네이버·구글 RSS',
    everyDayHour: 7,
    lagNote: '수집 시점 기준',
  },
}

const KST_OFFSET_MIN = 9 * 60

/** 다음 스냅샷 갱신 시각(KST)을 "M.D HH:MM" 형태로 돌려준다. */
export function nextUpdateLabel(hour = 7, minute = 0, now = new Date()) {
  const nowKstMs = now.getTime() + (KST_OFFSET_MIN + now.getTimezoneOffset()) * 60_000
  const nowKst = new Date(nowKstMs)
  const target = new Date(nowKstMs)
  target.setHours(hour, minute, 0, 0)
  if (target.getTime() <= nowKst.getTime()) target.setDate(target.getDate() + 1)
  const mm = String(target.getMonth() + 1)
  const dd = String(target.getDate())
  const hh = String(target.getHours()).padStart(2, '0')
  const mi = String(target.getMinutes()).padStart(2, '0')
  return `${mm}.${dd} ${hh}:${mi}`
}

/**
 * 기준시각(asOf, 'YYYY-MM-DD' 또는 'YYYY-MM-DD HH:MM')이 얼마나 지났는지 일 단위로.
 * 값이 없거나 해석할 수 없으면 null.
 */
export function stalenessDays(asOf, now = new Date()) {
  if (!asOf) return null
  const raw = String(asOf).trim()
  const m = raw.match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return null
  const then = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  const nowKstMs = now.getTime() + (KST_OFFSET_MIN + now.getTimezoneOffset()) * 60_000
  const nowKst = new Date(nowKstMs)
  const today = Date.UTC(nowKst.getFullYear(), nowKst.getMonth(), nowKst.getDate())
  return Math.max(0, Math.round((today - then) / 86_400_000))
}

/**
 * 한 줄짜리 데이터 출처 문구를 만든다(컴포넌트 없이 문자열만 필요할 때).
 * 예: "실거래가(매매) · 출처 국토교통부 실거래가 공개시스템 · 기준 2026-12-09 · 다음 갱신 12.11 07:00 · 신고 지연 최대 30일"
 */
export function datasetLine(kind, { asOf, staleDays, overrides = {} } = {}) {
  const meta = { ...(DATASETS[kind] || {}), ...overrides }
  if (!meta.source) return ''
  const parts = []
  if (meta.label) parts.push(meta.label)
  parts.push(`출처 ${meta.source}`)
  parts.push(`기준 ${asOf ? String(asOf).slice(0, 16) : '-'}`)
  if (meta.everyDayHour != null) parts.push(`다음 갱신 ${nextUpdateLabel(meta.everyDayHour)}`)
  const days = staleDays ?? stalenessDays(asOf)
  if (days != null && days > 2) parts.push(`${days}일 경과`)
  if (meta.lagNote) parts.push(meta.lagNote)
  return parts.join(' · ')
}
