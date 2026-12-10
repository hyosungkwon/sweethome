/**
 * 대시보드 `#listing-changes-card`용 순수 데이터 집계 유틸 (작업 10-B).
 *
 * - React import 금지 (순수 함수).
 * - 추정 금지: 이력 데이터가 없으면 null을 유지해 UI가 `—`로 표기하게 한다.
 */

const SPARKLINE_PALETTE = [
  '#60a5fa', // blue-400
  '#34d399', // emerald-400
  '#fbbf24', // amber-400
  '#f87171', // red-400
  '#c084fc', // purple-400
  '#38bdf8', // sky-400
]

function parseYmdUtc(ymd) {
  if (!ymd || typeof ymd !== 'string') return null
  const m = ymd.slice(0, 10).match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!m) return null
  return Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
}

function daysBetween(olderYmd, newerYmd) {
  const a = parseYmdUtc(olderYmd)
  const b = parseYmdUtc(newerYmd)
  if (a == null || b == null) return null
  return Math.round((b - a) / 86400000)
}

/**
 * 만원 정수를 '11.2억' 또는 '8,500만'으로 간결 표기 (대시보드 변동 카드용).
 */
export function formatCompactEok(manwon) {
  if (manwon == null || !Number.isFinite(Number(manwon))) return '—'
  const v = Number(manwon)
  if (Math.abs(v) >= 10000) {
    const eok = v / 10000
    return `${Number.isInteger(eok * 10) ? eok.toFixed(1) : eok.toFixed(2)}억`
  }
  return `${Math.round(v).toLocaleString('ko-KR')}만`
}

/**
 * listings_history.json + listings_index.json → 대시보드 `#listing-changes-card` 뷰 모델.
 */
export function buildListingChangesSummary(history, listingsIndex) {
  const rawDays = Array.isArray(history?.days) ? history.days : []
  const sortedDesc = [...rawDays]
    .filter(d => d && typeof d.as_of === 'string')
    .sort((a, b) => String(b.as_of).localeCompare(String(a.as_of)))

  const latestAsOf = sortedDesc[0]?.as_of || history?.summary?.latest || null
  const totalDays = sortedDesc.length

  // 1) 최근 7일 합계 (new / cut / removed / relisting)
  const recent7Days = latestAsOf
    ? sortedDesc.filter(d => {
        const diff = daysBetween(d.as_of, latestAsOf)
        return diff != null && diff >= 0 && diff < 7
      })
    : []

  const hasChangesData = recent7Days.some(d => d.changes && typeof d.changes === 'object')
  const totals7d = hasChangesData
    ? recent7Days.reduce(
        (acc, d) => {
          const ch = d.changes || {}
          acc.new += Number(ch.new || 0)
          acc.cut += Number(ch.cut || 0)
          acc.removed += Number(ch.removed || 0)
          acc.relisting += Number(ch.relisting || 0)
          return acc
        },
        { new: 0, cut: 0, removed: 0, relisting: 0 },
      )
    : { new: null, cut: null, removed: null, relisting: null }

  // 2) 최근 7일 가장 큰 인하 3건 (중복 제거 후 인하폭 큰 순)
  const cutMap = new Map()
  for (const d of recent7Days) {
    for (const c of Array.isArray(d.top_cuts) ? d.top_cuts : []) {
      if (!c || c.change_amount == null || Number(c.change_amount) >= 0) continue
      const key = c.listing_id
        ? `id:${c.listing_id}:${c.asking_price}`
        : `${c.complex_id}:${c.dong || ''}:${c.floor_label || ''}:${c.asking_price}`
      const existing = cutMap.get(key)
      if (!existing || Number(c.change_amount) < Number(existing.change_amount)) {
        cutMap.set(key, c)
      }
    }
  }
  const topCuts = [...cutMap.values()]
    .sort((a, b) => Number(a.change_amount) - Number(b.change_amount) || Number(a.asking_price) - Number(b.asking_price))
    .slice(0, 3)

  // 3) 전세가율 14일 스파크라인 (관심 6단지 중 데이터 있는 곳만)
  const recent14Asc = (
    latestAsOf
      ? sortedDesc.filter(d => {
          const diff = daysBetween(d.as_of, latestAsOf)
          return diff != null && diff >= 0 && diff < 14
        })
      : []
  )
    .slice(0, 14)
    .reverse()

  const idxComplexes = listingsIndex?.complexes || {}
  const watchEntries = Object.entries(idxComplexes).filter(([, info]) => info && info.watch !== false)
  const targetIds =
    watchEntries.length > 0
      ? watchEntries.map(([cid, info]) => ({ cid, name: info.complex_name || `단지 ${cid}` }))
      : Object.keys(sortedDesc[0]?.complexes || {})
          .slice(0, 6)
          .map(cid => ({ cid, name: idxComplexes[cid]?.complex_name || `단지 ${cid}` }))

  const series = []
  let minVal = Infinity
  let maxVal = -Infinity

  targetIds.forEach(({ cid, name }, idx) => {
    const points = recent14Asc.map((d, dayIdx) => {
      const r = d?.complexes?.[cid]?.jeonse_ratio_asking_pct
      const val = typeof r === 'number' && Number.isFinite(r) ? r : null
      if (val != null) {
        if (val < minVal) minVal = val
        if (val > maxVal) maxVal = val
      }
      return { dayIdx, as_of: d.as_of, value: val }
    })
    const validPoints = points.filter(p => p.value != null)
    if (validPoints.length === 0) return
    const latestPt = validPoints[validPoints.length - 1]
    const prevPt = validPoints.length >= 2 ? validPoints[validPoints.length - 2] : null
    const delta = prevPt != null ? Math.round((latestPt.value - prevPt.value) * 10) / 10 : null
    series.push({
      cid: Number(cid),
      cidStr: cid,
      name,
      shortName: name.replace(/^기흥역\s*/, ''),
      color: SPARKLINE_PALETTE[idx % SPARKLINE_PALETTE.length],
      points,
      validPoints,
      latestValue: latestPt.value,
      delta,
    })
  })

  const yMin = Number.isFinite(minVal) ? Math.max(0, Math.floor(minVal - 2)) : 40
  const yMax = Number.isFinite(maxVal) ? Math.min(100, Math.ceil(maxVal + 2)) : 80

  return {
    latestAsOf,
    totalDays,
    recent7Count: recent7Days.length,
    totals7d,
    topCuts,
    sparkline: {
      days: recent14Asc.map(d => d.as_of),
      series,
      yMin,
      yMax: yMax <= yMin ? yMin + 4 : yMax,
    },
  }
}
