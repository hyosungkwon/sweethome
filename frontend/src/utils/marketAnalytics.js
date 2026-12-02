/**
 * 급매 탐지(B-2) · 층수 구간별 시세 분리(B-3) 프론트엔드 유틸.
 * 백엔드 정본: backend/services/market_analytics.py 와 동일 공식 유지.
 */

export const BARGAIN_MIN_SAMPLES = 3
export const FLOOR_MIN_SAMPLES = 3

function medianNum(arr) {
  if (!arr.length) return null
  const sorted = [...arr].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  return sorted.length % 2 === 0
    ? (sorted[mid - 1] + sorted[mid]) / 2
    : sorted[mid]
}

function shiftDaysStr(dateStr, days) {
  if (!dateStr) return ''
  const d = new Date(dateStr.slice(0, 10) + 'T00:00:00')
  if (isNaN(d.getTime())) return ''
  d.setDate(d.getDate() - days)
  return d.toISOString().slice(0, 10)
}

export function classifyDiscountBadge(discountPct) {
  if (discountPct == null) return null
  if (discountPct >= 5.0) return '급매'
  if (discountPct >= 2.0) return '저렴'
  if (discountPct <= -5.0) return '신고가'
  return null
}

/**
 * 거래 목록(단일 단지·평형 또는 혼재)에 직전 90일 중위가 대비 할인율 부여.
 */
export function attachTxDiscounts(txs) {
  if (!txs?.length) return []
  const byUnit = new Map()
  for (const t of txs) {
    const key = t.unit_type_id ?? 'all'
    if (!byUnit.has(key)) byUnit.set(key, [])
    byUnit.get(key).push(t)
  }

  const enrichedMap = new Map()
  for (const [, group] of byUnit) {
    const ordered = [...group].sort((a, b) => (a.deal_date || '').localeCompare(b.deal_date || ''))
    for (let i = 0; i < ordered.length; i++) {
      const t = ordered[i]
      const dStr = t.deal_date || ''
      const cut = shiftDaysStr(dStr, 90)
      const refPrices = []
      for (let j = 0; j < ordered.length; j++) {
        if (j === i) continue
        const o = ordered[j]
        if (o.price && (o.deal_date || '') >= cut && (o.deal_date || '') <= dStr) {
          refPrices.push(o.price)
        }
      }
      let ref_price = null
      let discount_pct = null
      let badge = null
      if (refPrices.length >= BARGAIN_MIN_SAMPLES && t.price) {
        ref_price = Math.round(medianNum(refPrices))
        discount_pct = ref_price > 0 ? Number((((ref_price - t.price) / ref_price) * 100).toFixed(1)) : null
        badge = classifyDiscountBadge(discount_pct)
      }
      enrichedMap.set(t, {
        ...t,
        ref_price,
        sample_count: refPrices.length,
        discount_pct,
        badge,
      })
    }
  }
  return txs.map(t => enrichedMap.get(t) || t)
}

/**
 * 층수 구간별 시세 통계 (저층 1~5 / 중층 6~15 / 고층 16+ / 로얄층 상위 20%).
 */
export function computeFloorStats(txs) {
  const valid = (txs || []).filter(t => t.floor != null && t.price > 0 && !t.is_canceled)
  if (!valid.length) {
    return { total_count: 0, royal_min_floor: null, floor_premium_pct: null, tiers: [] }
  }

  const floorsSorted = valid.map(t => Number(t.floor)).sort((a, b) => a - b)
  const p80Idx = Math.min(floorsSorted.length - 1, Math.floor(floorsSorted.length * 0.8))
  const royalMinFloor = floorsSorted[p80Idx]

  const summarize = (key, label, rows) => {
    const ordered = [...rows].sort((a, b) => (b.deal_date || '').localeCompare(a.deal_date || ''))
    const prices = ordered.map(r => Number(r.price))
    const cnt = prices.length
    return {
      key,
      label,
      count: cnt,
      insufficient: cnt < FLOOR_MIN_SAMPLES,
      avg_price: cnt ? Math.round(prices.reduce((a, b) => a + b, 0) / cnt) : null,
      median_price: cnt ? Math.round(medianNum(prices)) : null,
      min_price: cnt ? Math.min(...prices) : null,
      max_price: cnt ? Math.max(...prices) : null,
      recent_5: ordered.slice(0, 5),
    }
  }

  const low = summarize('low', '저층 (1~5층)', valid.filter(t => Number(t.floor) >= 1 && Number(t.floor) <= 5))
  const mid = summarize('mid', '중층 (6~15층)', valid.filter(t => Number(t.floor) >= 6 && Number(t.floor) <= 15))
  const high = summarize('high', '고층 (16층+)', valid.filter(t => Number(t.floor) >= 16))
  const royal = summarize('royal', `로얄층 (${royalMinFloor}층+ · 상위 20%)`, valid.filter(t => Number(t.floor) >= royalMinFloor))

  let floor_premium_pct = null
  if (!low.insufficient && !high.insufficient && low.median_price > 0) {
    floor_premium_pct = Number((((high.median_price - low.median_price) / low.median_price) * 100).toFixed(1))
  }

  return {
    total_count: valid.length,
    royal_min_floor: royalMinFloor,
    floor_premium_pct,
    tiers: [low, mid, high, royal],
  }
}

/**
 * 특정 층(또는 ±1층) 최근 5건 추출 및 구간 평균 대비 할인율 계산.
 */
export function getSameFloorRecent(txs, targetFloor, tolerance = 0) {
  if (targetFloor == null || !txs?.length) return []
  const f = Number(targetFloor)
  return [...txs]
    .filter(t => t.floor != null && Math.abs(Number(t.floor) - f) <= tolerance && !t.is_canceled)
    .sort((a, b) => (b.deal_date || '').localeCompare(a.deal_date || ''))
    .slice(0, 5)
}
