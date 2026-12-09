/**
 * 급매 탐지(B-2) · 층수 구간별 시세 분리(B-3) 프론트엔드 유틸.
 * 백엔드 정본: backend/services/market_analytics.py 와 동일 공식 유지.
 */
import { calcAcquisitionTax, calcBrokerageFee } from '../constants/regionRules.js'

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

function formatLocalYmd(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function shiftDaysStr(dateStr, days) {
  if (!dateStr || !/^\d{4}-\d{2}-\d{2}/.test(dateStr)) return ''
  const y = Number(dateStr.slice(0, 4))
  const m = Number(dateStr.slice(5, 7))
  const day = Number(dateStr.slice(8, 10))
  const d = new Date(y, m - 1, day)
  if (isNaN(d.getTime())) return ''
  d.setDate(d.getDate() - days)
  return formatLocalYmd(d)
}

export function periodMonths(period) {
  if (period === '3m') return 3
  if (period === '6m') return 6
  if (period === '1y') return 12
  if (period === '2y') return 24
  if (period === '3y') return 36
  return null
}

/**
 * 기준일(YYYY-MM-DD)에서 N개월 전 날짜를 로컬 달력 연산으로 반환 (UTC 변환 밀림 방지).
 */
export function cutoffDateStr(refDateStr, months) {
  let y, m, d
  if (refDateStr && /^\d{4}-\d{2}-\d{2}/.test(refDateStr)) {
    y = Number(refDateStr.slice(0, 4))
    m = Number(refDateStr.slice(5, 7))
    d = Number(refDateStr.slice(8, 10))
  } else {
    const now = new Date()
    y = now.getFullYear()
    m = now.getMonth() + 1
    d = now.getDate()
  }
  const totalM = y * 12 + (m - 1) - months
  const ny = Math.floor(totalM / 12)
  const nm = (totalM % 12) + 1
  const maxD = new Date(ny, nm, 0).getDate()
  const nd = Math.min(d, maxD)
  return `${ny}-${String(nm).padStart(2, '0')}-${String(nd).padStart(2, '0')}`
}

/**
 * 거래 필터 (기본 includeDirect=false 로 백엔드 기본값과 일치).
 */
export function filterTxs(txs, { unitTypeId, period, includeDirect = false, refDate = null } = {}) {
  let list = txs || []
  if (unitTypeId != null) {
    list = list.filter(t => t.unit_type_id === Number(unitTypeId))
  }
  if (!includeDirect) {
    list = list.filter(t => t.deal_type !== '직거래')
  }
  const m = periodMonths(period)
  if (m && list.length > 0) {
    const latestDate = refDate || list[0]?.deal_date
    const cut = cutoffDateStr(latestDate, m)
    list = list.filter(t => (t.deal_date || '') >= cut)
  }
  return list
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

/**
 * B-1 계산 정본(regionRules.js) 기반 취득세 + 중개보수(VAT 포함) 합계 (만원).
 * 정본: backend/services/molit_rent.py::estimate_acquisition_and_brokerage (simulator.py 위임)
 */
export function estimateAcquisitionAndBrokerage(
  salePriceManwon,
  area = 84.9,
  isNoHome = true,
  isRegulated = false,
) {
  if (!salePriceManwon || salePriceManwon <= 0) return 0
  const acq = calcAcquisitionTax(salePriceManwon, area, isNoHome, isRegulated)
  const brk = calcBrokerageFee(salePriceManwon, true)
  return Math.round(acq.total_tax + brk.total_fee)
}

/**
 * 최근 3개월(기본 90일) 중위가 기반 전세가율·갭·갭매수 필요현금·월세 환산보증금·전세 추이 산출.
 * 정본: backend/services/molit_rent.py::compute_rent_metrics
 * - 갭 = 매매 중위(3개월) − 전세 중위(3개월)
 * - 매수 필요현금 부대비용은 B-1 정본(calcAcquisitionTax + calcBrokerageFee) 재사용
 * - 전월세 데이터가 6개월 미만이면(minMonths=6 지정 시) 전세가율·갭을 표시하지 않는다(추정 금지).
 */
export function computeRentMetrics(salePrice, rentRows, refDate = null, windowDays = 90, opts = {}) {
  const {
    minMonths = 0,
    coverageMonths = null,
    area = 84.9,
    isNoHome = true,
    isRegulated = false,
    salePriceBasis = '매매 3개월 중위가',
  } = opts || {}
  const sourceLabel = '국토부 아파트 전월세 실거래가(RTMSDataSvcAptRent)'
  const valid = (rentRows || []).filter(r => !r.is_canceled && r.deal_date)
  if (!valid.length) {
    const effMonths = coverageMonths != null ? coverageMonths : 0
    return {
      jeonse_price: null,
      jeonse_ratio: null,
      gap: null,
      gap_cash: null,
      closing_cost: null,
      monthly_convert: null,
      jeonse_count: 0,
      wolse_count: 0,
      rent_months: 0,
      coverage_months: effMonths,
      insufficient_months: Boolean(minMonths > 0 && effMonths < minMonths),
      window_days: windowDays,
      as_of: refDate || null,
      source: sourceLabel,
      sale_price_used: salePrice ?? null,
      sale_price_basis: salePriceBasis,
      jeonse_trend: [],
      recent_rents: [],
    }
  }
  const latestStr = refDate || valid.reduce((m, r) => (r.deal_date > m ? r.deal_date : m), '')
  const rentMonths = new Set(valid.filter(r => (r.deal_date || '').length >= 7).map(r => r.deal_date.slice(0, 7))).size
  const effMonths = coverageMonths != null ? coverageMonths : rentMonths
  const insufficient_months = Boolean(minMonths > 0 && effMonths < minMonths)

  const cutStr = shiftDaysStr(latestStr, windowDays)
  const scoped = valid.filter(r => (r.deal_date || '') >= cutStr)

  const jeonseDeposits = scoped
    .filter(r => (r.monthly_rent || 0) === 0 && (r.deposit || 0) > 0)
    .map(r => Number(r.deposit))
  const wolseConverts = scoped
    .filter(r => (r.monthly_rent || 0) > 0)
    .map(r => Number(r.deposit || 0) + Number(r.monthly_rent) * 100)

  const jeonse_price = jeonseDeposits.length ? Math.round(medianNum(jeonseDeposits)) : null
  const monthly_convert = wolseConverts.length ? Math.round(medianNum(wolseConverts)) : null

  let jeonse_ratio = null
  let gap = null
  let gap_cash = null
  let closing_cost = null
  if (!insufficient_months && salePrice > 0 && jeonse_price > 0) {
    jeonse_ratio = Number(((jeonse_price / salePrice) * 100).toFixed(1))
    gap = Math.round(salePrice - jeonse_price)
    closing_cost = estimateAcquisitionAndBrokerage(salePrice, area, isNoHome, isRegulated)
    gap_cash = gap + closing_cost
  }

  const monthlyJ = new Map()
  for (const r of valid) {
    if ((r.monthly_rent || 0) === 0 && (r.deposit || 0) > 0) {
      const ym = r.deal_date.slice(0, 7)
      if (!monthlyJ.has(ym)) monthlyJ.set(ym, [])
      monthlyJ.get(ym).push(Number(r.deposit))
    }
  }
  const jeonse_trend = [...monthlyJ.keys()].sort().map(ym => ({
    deal_date: `${ym}-15`,
    jeonse_price: Math.round(medianNum(monthlyJ.get(ym))),
  }))

  const recent_rents = [...valid]
    .sort((a, b) => (b.deal_date || '').localeCompare(a.deal_date || ''))
    .slice(0, 15)

  return {
    jeonse_price,
    jeonse_ratio,
    gap,
    gap_cash,
    closing_cost,
    monthly_convert,
    jeonse_count: jeonseDeposits.length,
    wolse_count: wolseConverts.length,
    rent_months: rentMonths,
    coverage_months: effMonths,
    insufficient_months,
    window_days: windowDays,
    as_of: latestStr || null,
    source: sourceLabel,
    sale_price_used: salePrice ?? null,
    sale_price_basis: salePriceBasis,
    jeonse_trend,
    recent_rents,
  }
}

/**
 * meta.json exported_at("YYYY-MM-DD HH:MM" 또는 ISO)과 예정 시각(기본 07:00) 차이를 계산한다(작업 7-2).
 * - exported_at의 HH:MM 값을 그대로 사용하며 임의 시간대 보정·추정을 하지 않는다.
 * - 07:00~08:00 범위(차이 0~60분)이거나 07:00 이전이면 isDelayed=false.
 * - 60분 초과(actualMin - scheduledMin > 60)면 isDelayed=true 및 "예정 07:00 → 실제 HH:MM (지연)" 반환.
 */
export function getScheduleDelayInfo(exportedAt, scheduledHour = 7, scheduledMinute = 0) {
  if (!exportedAt || typeof exportedAt !== 'string') return null
  const m = exportedAt.trim().match(/(?:^|\s|T)(\d{2}):(\d{2})/)
  if (!m) return null
  const hh = Number(m[1])
  const mm = Number(m[2])
  if (Number.isNaN(hh) || Number.isNaN(mm) || hh > 23 || mm > 59) return null
  const scheduledTotal = scheduledHour * 60 + scheduledMinute
  const actualTotal = hh * 60 + mm
  const diffMinutes = actualTotal - scheduledTotal
  const scheduledText = `${String(scheduledHour).padStart(2, '0')}:${String(scheduledMinute).padStart(2, '0')}`
  const actualText = `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`
  const isDelayed = diffMinutes > 60
  return {
    scheduledText,
    actualText,
    diffMinutes,
    isDelayed,
    label: isDelayed ? `예정 ${scheduledText} → 실제 ${actualText} (지연)` : null,
  }
}
