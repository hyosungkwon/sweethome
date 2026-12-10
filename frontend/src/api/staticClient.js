/**
 * GitHub Pages 정적 배포용 클라이언트 (백엔드 서버 없이 public/data/*.json + localStorage로 동작).
 * 모든 계산 공식(LTV/DSR, 100점 종합 투자 점수, 기간별 시세 요약)은 백엔드와 동일합니다.
 */

import {
  REGION_RULES as FRONT_REGION_RULES,
  DEFAULT_REGION_RULE,
  PRED_CONF_HIGH_MONTHS,
  PRED_CONF_MID_MONTHS,
  calcHoldVsBuy,
  calcTotalCostCompare,
  simulateLoan,
} from '../constants/regionRules'
import { computeFloorStats, computeRentMetrics, cutoffDateStr, filterTxs, periodMonths } from '../utils/marketAnalytics'
export { cutoffDateStr, filterTxs }

const PYEONG = 3.3058
const WL_STORAGE_KEY = 'sweethome_static_watchlist_v1'
const PRED_STORAGE_KEY = 'sweethome_static_predictions_v1'

const REGION_RULES = Object.fromEntries(
  Object.entries(FRONT_REGION_RULES).map(([code, r]) => [
    code,
    {
      name: r.name,
      short_name: r.shortFullName,
      sigungu: r.sigungu,
      type: r.type,
      regulation_type: r.regulationType,
      ltv_no_home: r.ltvNoHome,
      ltv_1home: r.ltv1Home,
    },
  ])
)
const DEFAULT_RULE = {
  name: DEFAULT_REGION_RULE.name,
  short_name: DEFAULT_REGION_RULE.shortFullName,
  sigungu: DEFAULT_REGION_RULE.sigungu,
  type: DEFAULT_REGION_RULE.type,
  regulation_type: DEFAULT_REGION_RULE.regulationType,
  ltv_no_home: DEFAULT_REGION_RULE.ltvNoHome,
  ltv_1home: DEFAULT_REGION_RULE.ltv1Home,
}

const cache = new Map()
const META_CHECK_INTERVAL_MS = 5 * 60 * 1000
let knownExportedAt = null
let lastMetaCheckAt = 0

function dataUrl(file) {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
  return `${base}/data/${file}`
}

export async function checkSnapshotFreshness(force = false) {
  const now = Date.now()
  if (!force && now - lastMetaCheckAt < META_CHECK_INTERVAL_MS) return false
  lastMetaCheckAt = now
  try {
    const res = await fetch(dataUrl('meta.json'), { cache: 'no-store' })
    if (!res.ok) return false
    const fresh = await res.json()
    if (knownExportedAt && fresh?.exported_at && fresh.exported_at !== knownExportedAt) {
      cache.clear()
      knownExportedAt = fresh.exported_at
      cache.set('meta.json', Promise.resolve(fresh))
      return true
    }
    if (fresh?.exported_at) knownExportedAt = fresh.exported_at
  } catch {
    // 오프라인/일시 오류는 무시
  }
  return false
}

if (typeof window !== 'undefined' && typeof window.setInterval === 'function') {
  window.setInterval(() => {
    checkSnapshotFreshness(false)
  }, META_CHECK_INTERVAL_MS)
}

async function fetchJson(file) {
  if (file === 'meta.json' && knownExportedAt && Date.now() - lastMetaCheckAt >= META_CHECK_INTERVAL_MS) {
    await checkSnapshotFreshness(true)
  }
  if (cache.has(file)) return cache.get(file)
  const promise = fetch(dataUrl(file))
    .then(res => {
      if (!res.ok) throw new Error(`스냅샷 파일 로드 실패: ${file}`)
      return res.json()
    })
    .then(data => {
      if (file === 'meta.json' && data?.exported_at) {
        knownExportedAt = data.exported_at
        lastMetaCheckAt = Date.now()
      }
      return data
    })
    .catch(err => {
      cache.delete(file)
      throw err
    })
  cache.set(file, promise)
  return promise
}

function parseTxRows(rows) {
  // [id, unit_type_id, deal_date, price, floor, area, deal_type_code?, is_canceled?]
  return (rows || []).map(r => {
    const dtCode = r.length > 6 ? r[6] : 0
    const isCanc = r.length > 7 ? Boolean(r[7]) : false
    return {
      id: r[0],
      unit_type_id: r[1],
      deal_date: r[2],
      price: r[3],
      floor: r[4],
      area: r[5],
      deal_type: dtCode === 1 ? '직거래' : dtCode === 2 ? '중개거래' : null,
      is_canceled: isCanc,
    }
  })
}

async function getTxForComplex(complexId, { includeCanceled = false } = {}) {
  const cid = Number(complexId)
  // A-3 #1: 단지별 경량 JSON(평균 2~20KB) 우선 조회 → 없으면 기존 구별 파일 폴백
  let rows = null
  try {
    rows = await fetchJson(`complex_tx/${cid}.json`)
  } catch {
    const complexes = await fetchJson('complexes.json')
    const c = complexes.find(x => x.id === cid)
    if (!c) return []
    const lawd = (c.dong_code || '').slice(0, 5)
    try {
      const bucket = await fetchJson(`tx_${lawd}.json`)
      rows = bucket[String(c.id)] || []
    } catch {
      return []
    }
  }
  const parsed = parseTxRows(rows)
  return includeCanceled ? parsed : parsed.filter(t => !t.is_canceled)
}

function simulateLocal(params) {
  return simulateLoan(params)
}

function loadLocalPredictions() {
  try {
    return JSON.parse(localStorage.getItem(PRED_STORAGE_KEY) || '{}')
  } catch {
    return {}
  }
}

function saveLocalPrediction(key, pred) {
  const all = loadLocalPredictions()
  all[key] = pred
  localStorage.setItem(PRED_STORAGE_KEY, JSON.stringify(all))
}

async function getPredictionMerged(complexId, unitTypeId) {
  const key = `${complexId}:${unitTypeId || 0}`
  const local = loadLocalPredictions()[key]
  if (local) return local

  // A-2 #3: 구별 분할 파일(pred_<lawd>.json, ≤200KB) 우선 조회 → 없으면 predictions.json 폴백
  try {
    const complexes = await fetchJson('complexes.json')
    const c = complexes.find(x => x.id === Number(complexId))
    const lawd = (c?.dong_code || '').slice(0, 5)
    if (lawd) {
      const districtPreds = await fetchJson(`pred_${lawd}.json`)
      if (districtPreds && districtPreds[key]) return districtPreds[key]
    }
  } catch {
    // 구별 분할 파일이 없는 구버전 스냅샷은 아래 전체 파일로 폴백
  }

  try {
    const snapshot = await fetchJson('predictions.json')
    if (snapshot[key]) return snapshot[key]
  } catch {
    // ignore
  }

  // A-2 #5: 예측 자격 미달(거래 12건 미만 또는 3개월 미만) 사유에 실제 건수 표시
  if (unitTypeId) {
    try {
      const allTxs = await getTxForComplex(complexId)
      const scoped = allTxs.filter(t => t.unit_type_id === Number(unitTypeId))
      const cnt = scoped.length
      if (cnt < 12) {
        return { confidence: '불가', reason: `거래 ${cnt}건 — 예측 최소 12건 필요` }
      }
      const nMonths = new Set(scoped.map(t => (t.deal_date || '').slice(0, 7)).filter(Boolean)).size
      if (nMonths < 3) {
        return { confidence: '불가', reason: `월별 시계열 ${nMonths}개월 — 예측 최소 3개월 필요` }
      }
    } catch {
      // ignore
    }
  }

  return { confidence: '미실행', reason: '아직 예측이 실행되지 않았습니다.' }
}

async function computeScoreLocal(complexId, unitTypeId, params = {}) {
  const [complexes, newsData, latestIdx] = await Promise.all([
    fetchJson('complexes.json'),
    fetchJson('news.json'),
    fetchJson('latest.json').catch(() => null),
  ])
  const c = complexes.find(x => x.id === Number(complexId))

  let current_price = null
  let max_price = null
  const latEntry = latestIdx?.[String(complexId)]
  if (latEntry) {
    const uEntry = unitTypeId ? latEntry.u?.[String(unitTypeId)] : null
    if (uEntry) {
      current_price = uEntry[0]
      max_price = uEntry[2] || uEntry[0]
    } else if (!unitTypeId) {
      current_price = latEntry.p
      max_price = latEntry.m || latEntry.p
    }
  }
  if (current_price == null) {
    const allTxs = await getTxForComplex(complexId)
    const txs = unitTypeId ? allTxs.filter(t => t.unit_type_id === Number(unitTypeId)) : allTxs
    if (!txs.length) {
      return {
        total: 0, prediction_score: 0, news_score: 0, peak_score: 0, budget_score: 0,
        confidence_factor: 1, prediction_pct: null, from_peak_pct: null, affordability: null,
        positives: [], negatives: ['거래 데이터 없음'], verdict: '관망 권장',
      }
    }
    current_price = txs[0].price
    max_price = Math.max(...txs.map(t => t.price))
  }
  const dong_code = c?.dong_code || ''
  const rule = REGION_RULES[dong_code.slice(0, 5)] || DEFAULT_RULE
  const sigungu = rule.sigungu

  // A. 가격 예측 (35점) — latest.json 요약값 우선 참조로 추가 네트워크 요청 절감
  let pred_score = 0
  let pred_pct = null
  let confidence = null
  const uEntryForPred = unitTypeId ? latEntry?.u?.[String(unitTypeId)] : null
  let pred12m = uEntryForPred && uEntryForPred.length >= 5 ? uEntryForPred[3] : null
  let predConf = uEntryForPred && uEntryForPred.length >= 5 ? uEntryForPred[4] : null
  if (unitTypeId && (!pred12m || !predConf)) {
    const pred = await getPredictionMerged(complexId, unitTypeId)
    if (pred && pred.pred_12m && !['불가', '미실행', null, undefined].includes(pred.confidence)) {
      pred12m = pred.pred_12m
      predConf = pred.confidence
    }
  }
  if (pred12m && !['불가', '미실행', null, undefined].includes(predConf) && current_price) {
    confidence = predConf
    pred_pct = (pred12m - current_price) / current_price * 100
    if (pred_pct >= 15) pred_score = 35
    else if (pred_pct >= 10) pred_score = 28
    else if (pred_pct >= 5) pred_score = 21
    else if (pred_pct >= 0) pred_score = 12
  }

  // B. 호재 뉴스 (20점)
  let news_s = 0
  if (sigungu && newsData.items?.length) {
    const latestNewsDate = newsData.items[0]?.published_at?.slice(0, 10)
    const cut = cutoffDateStr(latestNewsDate, 1)
    const matched = newsData.items.filter(n =>
      (n.region || '').includes(sigungu) && (n.published_at || '').slice(0, 10) >= cut
    )
    const net = matched.reduce((acc, n) => {
      const sc = Number(n.impact_score || 0)
      return acc + (n.sentiment === '호재' ? sc : n.sentiment === '악재' ? -sc : 0)
    }, 0)
    news_s = Math.max(0, Math.min(20, net / 50 * 20))
  }

  // C. 전고점 대비 (25점)
  let peak_s = 0
  let from_peak_pct = null
  if (max_price && current_price) {
    from_peak_pct = (current_price - max_price) / max_price * 100
    if (from_peak_pct <= -20) peak_s = 25
    else if (from_peak_pct <= -10) peak_s = 18
    else if (from_peak_pct <= -5) peak_s = 11
    else if (from_peak_pct <= 0) peak_s = 5
  }

  // D. 예산 적합도 (20점)
  let budget_s = 0
  let afford = null
  const annualIncome = Number(params.annual_income || 0)
  if (annualIncome > 0) {
    const sim = simulateLocal({
      property_price: current_price,
      cash: Number(params.cash || 0),
      annual_income: annualIncome,
      existing_monthly: Number(params.existing_monthly || 0),
      is_no_home: params.is_no_home ?? true,
      interest_rate: Number(params.interest_rate || 3.5),
      loan_period: Number(params.loan_period || 30),
      region_code: dong_code.slice(0, 5),
    })
    const userCash = Number(params.cash || 0)
    const stressDsr = sim.stress_dsr ?? sim.dsr
    if (userCash >= sim.required_cash && stressDsr <= 40) {
      afford = stressDsr <= 37 ? 'ok' : 'tight'
    } else if (userCash >= sim.required_cash * 0.92 && stressDsr <= 40) {
      afford = 'tight'
    } else {
      afford = 'no'
    }
    budget_s = afford === 'ok' ? 20 : afford === 'tight' ? 11 : 0
  }

  const conf_factor = confidence === '낮음' ? 0.8 : 1.0
  const total = Number(((pred_score + news_s + peak_s + budget_s) * conf_factor).toFixed(1))

  const positives = []
  const negatives = []
  if (pred_pct != null) {
    if (pred_pct >= 10) positives.push(`12개월 예측 상승률 +${pred_pct.toFixed(1)}%로 높음`)
    else if (pred_pct >= 5) positives.push(`12개월 예측 상승률 +${pred_pct.toFixed(1)}%`)
    else if (pred_pct < 0) negatives.push(`12개월 예측 하락 (${pred_pct.toFixed(1)}%)`)
    else negatives.push(`12개월 예측 소폭 상승 (${pred_pct.toFixed(1)}%)`)
  } else if (unitTypeId) {
    negatives.push('예측 미실행 — 단지 상세에서 예측 실행 필요')
  }

  if (from_peak_pct != null) {
    if (from_peak_pct <= -15) positives.push(`전고점 대비 ${from_peak_pct.toFixed(1)}% 저평가 구간`)
    else if (from_peak_pct <= -5) positives.push(`전고점 대비 ${from_peak_pct.toFixed(1)}% 하락 구간`)
    else if (from_peak_pct > 0) negatives.push(`전고점 초과 (+${from_peak_pct.toFixed(1)}%) — 고점 매수 주의`)
  }

  if (news_s >= 12) positives.push('최근 30일 지역 호재 뉴스 다수')
  else if (news_s >= 5) positives.push('최근 30일 지역 호재 뉴스 우세')
  else if (sigungu) negatives.push('최근 30일 지역 악재 뉴스 우세 또는 데이터 없음')

  if (afford === 'ok') positives.push('재무 프로필 기준 여유 있게 매수 가능')
  else if (afford === 'tight') negatives.push('재무 프로필 기준 빠듯하게 매수 가능 (리스크 주의)')
  else if (afford === 'no') negatives.push('현재 재무 프로필로 매수 불가')

  if (confidence === '낮음') negatives.push('예측 신뢰도 낮음 — 점수 20% 하향 적용')
  else if (confidence === '보통') negatives.push('예측 신뢰도 보통 수준')

  const verdict = total >= 80 ? '매수 적극 검토' : total >= 60 ? '조건부 검토' : '관망 권장'

  return {
    total,
    prediction_score: pred_score,
    news_score: Number(news_s.toFixed(1)),
    peak_score: peak_s,
    budget_score: budget_s,
    confidence_factor: conf_factor,
    prediction_pct: pred_pct != null ? Number(pred_pct.toFixed(1)) : null,
    from_peak_pct: from_peak_pct != null ? Number(from_peak_pct.toFixed(1)) : null,
    affordability: afford,
    positives,
    negatives,
    verdict,
  }
}

async function loadRawWatchlist() {
  const saved = localStorage.getItem(WL_STORAGE_KEY)
  if (saved) {
    try {
      return JSON.parse(saved)
    } catch {
      return []
    }
  }
  // 첫 방문 시 공개 스냅샷의 인기 샘플 3단지로 초기화 (방문자가 자유롭게 수정/삭제 가능)
  const meta = await fetchJson('meta.json')
  const seeded = (meta.sample_watchlist || []).map((item, i) => ({
    id: i + 1,
    complex_id: item.complex_id,
    unit_type_id: item.unit_type_id,
    target_price: item.target_price,
    alert_types: item.alert_types || ['BELOW_TARGET'],
    is_active: true,
    created_at: new Date().toISOString(),
  }))
  localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(seeded))
  return seeded
}

function saveRawWatchlist(list) {
  localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(list))
}

async function hydrateWatchlist(rawList) {
  const [complexes, latestIdx] = await Promise.all([
    fetchJson('complexes.json'),
    fetchJson('latest.json').catch(() => null),
  ])
  const cMap = new Map(complexes.map(c => [c.id, c]))
  const out = []
  for (const w of rawList) {
    const c = cMap.get(Number(w.complex_id))
    if (!c) continue
    const ut = w.unit_type_id ? c.unit_types.find(u => u.id === Number(w.unit_type_id)) : null
    const latEntry = latestIdx?.[String(c.id)]
    const uLat = w.unit_type_id ? latEntry?.u?.[String(w.unit_type_id)] : null
    let current_price = null
    let current_date = null
    if (uLat) {
      current_price = uLat[0]
      current_date = uLat[1]
    } else if (latEntry && !w.unit_type_id) {
      current_price = latEntry.p
      current_date = latEntry.d
    } else {
      const txs = await getTxForComplex(c.id)
      const filtered = w.unit_type_id ? txs.filter(t => t.unit_type_id === Number(w.unit_type_id)) : txs
      const latest = filtered[0] || null
      current_price = latest ? latest.price : c.recent_price
      current_date = latest ? latest.deal_date : c.recent_date
    }
    let achievement_rate = null
    if (w.target_price && current_price) {
      achievement_rate = Number(((w.target_price / current_price) * 100).toFixed(1))
    }
    out.push({
      id: w.id,
      complex_id: c.id,
      unit_type_id: w.unit_type_id ?? null,
      target_price: w.target_price ?? null,
      alert_types: w.alert_types || [],
      is_active: w.is_active ?? true,
      created_at: w.created_at,
      complex_name: c.name,
      complex_address: c.address,
      dong_code: c.dong_code,
      unit_type_label: ut ? ut.area_type : null,
      exclusive_area: ut ? ut.exclusive_area : null,
      current_price,
      current_date,
      achievement_rate,
    })
  }
  return out
}

export const staticApi = {
  async getCities() {
    const regions = await fetchJson('regions.json')
    return [...new Set(regions.map(r => r.sido))]
  },
  async getDistricts(city) {
    const regions = await fetchJson('regions.json')
    return [...new Set(regions.filter(r => r.sido === city).map(r => r.sigungu))]
  },
  async getDongs(district) {
    const regions = await fetchJson('regions.json')
    return regions.filter(r => r.sigungu === district)
  },
  async getComplexesByDong(dongCode) {
    const complexes = await fetchJson('complexes.json')
    const code = (dongCode || '').trim()
    if (!code) return []
    // 읍·면을 고르면 그 아래 리 단위 법정동코드(예: 4146125021 포곡읍 삼계리)로 저장된
    // 단지도 포함한다. 동 단위 코드(4113510300)에는 같은 앞 8자리 리 코드가 없어 변화가 없다.
    const parentPrefix = code.length === 10 && code.endsWith('00') ? code.slice(0, 8) : null
    return complexes
      .filter(c => {
        const cCode = (c.dong_code || '').trim()
        if (cCode === code) return true
        return !!parentPrefix && cCode.slice(0, 8) === parentPrefix
      })
      .sort((a, b) => (b.recent_price || 0) - (a.recent_price || 0))
  },
  async searchComplexes({ q = '', lawd_cd = '', max_price, limit = 60 } = {}) {
    const complexes = await fetchJson('search_index.json').catch(() => fetchJson('complexes.json'))
    const query = (q || '').trim().toLowerCase()
    const lawd = (lawd_cd || '').slice(0, 5)
    let list = complexes
    if (query) {
      list = list.filter(c =>
        (c.name || '').toLowerCase().includes(query) ||
        (c.address || '').toLowerCase().includes(query)
      )
    }
    if (lawd) {
      list = list.filter(c => (c.dong_code || '').startsWith(lawd))
    }
    if (max_price != null && max_price > 0) {
      list = list.filter(c => c.recent_price != null && c.recent_price <= max_price)
    }
    return list
      .slice()
      .sort((a, b) => (b.tx_count || 0) - (a.tx_count || 0) || (b.recent_price || 0) - (a.recent_price || 0))
      .slice(0, limit)
  },
  async getComplexDetail(id) {
    const complexes = await fetchJson('complexes.json')
    const c = complexes.find(x => x.id === Number(id))
    if (!c) throw new Error('단지를 찾을 수 없습니다.')
    const txs = await getTxForComplex(c.id)
    return {
      ...c,
      recent_transactions: txs.slice(0, 50),
    }
  },
  async getComplexProfiles() {
    return fetchJson('complex_profiles.json').catch(() => ({}))
  },
  async collectTransactions() {
    return {
      dong_code: '',
      collected: 0,
      message: '정적 라이브 데모 모드입니다. 이미 최신 스냅샷 실거래 데이터가 로드되어 있습니다. (실시간 API 수집은 로컬 서버 실행 시 지원)',
    }
  },
  async getPrices(complexId, { unitTypeId, period, includeDirect = false } = {}) {
    const [txs, meta] = await Promise.all([
      getTxForComplex(complexId),
      fetchJson('meta.json').catch(() => ({})),
    ])
    const refDate = meta.data_latest_deal_date || txs[0]?.deal_date
    return filterTxs(txs, { unitTypeId, period, includeDirect, refDate })
      .slice()
      .reverse()
      .map(t => ({
        deal_date: t.deal_date,
        price: t.price,
        floor: t.floor,
        area: t.area,
        deal_type: t.deal_type,
        unit_type_id: t.unit_type_id,
      }))
  },
  async getPriceSummary(complexId, { unitTypeId, period, includeDirect = false } = {}) {
    const [allWithCanceled, meta] = await Promise.all([
      getTxForComplex(complexId, { includeCanceled: true }),
      fetchJson('meta.json').catch(() => ({})),
    ])
    const allTxs = allWithCanceled.filter(t => !t.is_canceled)
    const refDate = meta.data_latest_deal_date || allTxs[0]?.deal_date
    const m = periodMonths(period)
    const cut = m && refDate ? cutoffDateStr(refDate, m) : null

    const periodAll = allWithCanceled.filter(t => {
      if (unitTypeId != null && t.unit_type_id !== Number(unitTypeId)) return false
      if (cut && (t.deal_date || '') < cut) return false
      return true
    })
    const canceled_count = periodAll.filter(t => t.is_canceled).length
    const direct_count = periodAll.filter(t => !t.is_canceled && t.deal_type === '직거래').length

    const unitTxs = unitTypeId != null ? allTxs.filter(t => t.unit_type_id === Number(unitTypeId)) : allTxs
    const scoped = filterTxs(allTxs, { unitTypeId, period, includeDirect, refDate })
    if (!scoped.length) {
      return {
        recent_price: null, max_price: null, min_price: null, avg_price: null,
        deal_count: 0, from_peak: null, last_deal_date: null,
        canceled_count, direct_count, period_start: cut, period_end: refDate || null,
      }
    }
    const prices = scoped.map(t => t.price)
    const recent_price = scoped[0].price
    const allTimeMax = Math.max(...unitTxs.map(t => t.price))
    const max_price = Math.max(...prices)
    const min_price = Math.min(...prices)
    const avg_price = Math.round(prices.reduce((a, b) => a + b, 0) / prices.length)
    const from_peak = allTimeMax ? Number(((recent_price - allTimeMax) / allTimeMax * 100).toFixed(1)) : null
    return {
      recent_price,
      max_price,
      min_price,
      avg_price,
      deal_count: scoped.length,
      from_peak,
      last_deal_date: scoped[0].deal_date,
      canceled_count,
      direct_count,
      period_start: cut,
      period_end: refDate || scoped[0].deal_date,
    }
  },
  async getCollectStatus() {
    const meta = await fetchJson('meta.json')
    let staleDays = meta.data_stale_days ?? null
    if (staleDays == null && meta.data_latest_deal_date) {
      const diffMs = Date.now() - new Date(meta.data_latest_deal_date + 'T00:00:00').getTime()
      staleDays = Math.max(0, Math.floor(diffMs / 86400000))
    }
    return {
      exported_at: meta.exported_at || null,
      last_collected_at: meta.last_collected_at || meta.exported_at,
      last_dong_code: meta.last_dong_code,
      data_latest_deal_date: meta.data_latest_deal_date || null,
      data_latest_news_date: meta.data_latest_news_date || null,
      data_stale_days: staleDays,
      molit_enabled: meta.molit_enabled ?? null,
    }
  },
  async getBargains({ lawd_cd = '', limit = 10 } = {}) {
    try {
      const data = await fetchJson('bargains.json')
      const list = lawd_cd
        ? (data.by_district?.[lawd_cd.slice(0, 5)] || [])
        : (data.items || [])
      return list.slice(0, limit)
    } catch {
      return []
    }
  },
  async getFloorStats(complexId, { unitTypeId, period = '3y', includeDirect = false } = {}) {
    const [txs, meta] = await Promise.all([
      getTxForComplex(complexId),
      fetchJson('meta.json').catch(() => ({})),
    ])
    const refDate = meta.data_latest_deal_date || txs[0]?.deal_date
    const scoped = filterTxs(txs, { unitTypeId, period, includeDirect, refDate })
    return computeFloorStats(scoped)
  },
  async getRentMetrics(complexId, { unitTypeId, salePrice = null } = {}) {
    const [complexes, meta] = await Promise.all([
      fetchJson('complexes.json'),
      fetchJson('meta.json').catch(() => ({})),
    ])
    const c = complexes.find(x => x.id === Number(complexId))
    if (!c) return computeRentMetrics(null, [])
    const lawd = (c.dong_code || '').slice(0, 5)
    const rule = FRONT_REGION_RULES[lawd] || DEFAULT_REGION_RULE
    const isRegulated = rule.type === '투기과열' || rule.type === '조정대상'
    const ut = unitTypeId != null ? (c.unit_types || []).find(u => u.id === Number(unitTypeId)) : null
    const area = ut?.exclusive_area || 84.9

    // 매매 3개월 중위가 계산(작업 2: 갭 = 매매 중위(3개월) − 전세 중위(3개월))
    let refDate = meta.data_latest_deal_date || null
    let effectiveSalePrice = salePrice
    let salePriceBasis = '매매 3개월 중위가'
    if (effectiveSalePrice == null) {
      const txs = await getTxForComplex(c.id).catch(() => [])
      const validSales = filterTxs(txs, { unitTypeId, period: 'all', includeDirect: false, refDate })
      if (validSales.length) {
        refDate = refDate || validSales[0].deal_date
        const cut3m = cutoffDateStr(refDate, 3)
        const p3m = validSales
          .filter(t => (t.deal_date || '') >= cut3m && t.price > 0)
          .map(t => Number(t.price))
          .sort((a, b) => a - b)
        if (p3m.length) {
          const mid = Math.floor(p3m.length / 2)
          effectiveSalePrice = Math.round(p3m.length % 2 === 0 ? (p3m[mid - 1] + p3m[mid]) / 2 : p3m[mid])
        } else {
          effectiveSalePrice = validSales[0].price
          salePriceBasis = '최근 매매 실거래가'
        }
      } else {
        effectiveSalePrice = c.recent_price
        salePriceBasis = '최근 매매 실거래가'
      }
    }

    try {
      const bucket = await fetchJson(`rent_${lawd}.json`)
      // 구 단위 수집 월 수 계산(6개월 미만이면 전세가율 미표시 — 작업 2 원칙)
      const districtMonths = new Set()
      for (const rowsArr of Object.values(bucket || {})) {
        for (const r of rowsArr || []) {
          if (r?.[2] && String(r[2]).length >= 7) districtMonths.add(String(r[2]).slice(0, 7))
        }
      }
      const rows = (bucket[String(c.id)] || []).map(r => ({
        id: r[0],
        unit_type_id: r[1],
        deal_date: r[2],
        deposit: r[3],
        monthly_rent: r[4] || 0,
        floor: r[5],
        area: r[6],
        is_canceled: 0,
      }))
      const scoped = unitTypeId != null ? rows.filter(r => r.unit_type_id === Number(unitTypeId)) : rows
      return computeRentMetrics(effectiveSalePrice, scoped, refDate, 90, {
        minMonths: 6,
        coverageMonths: districtMonths.size,
        area,
        isNoHome: true,
        isRegulated,
        salePriceBasis,
      })
    } catch {
      return computeRentMetrics(effectiveSalePrice, [], refDate, 90, {
        minMonths: 6,
        coverageMonths: 0,
        area,
        isNoHome: true,
        isRegulated,
        salePriceBasis,
      })
    }
  },

  // Watchlist (localStorage)
  async getWatchlist() {
    const raw = await loadRawWatchlist()
    return hydrateWatchlist(raw)
  },
  async addWatchlist(body) {
    const raw = await loadRawWatchlist()
    const nextId = raw.reduce((m, x) => Math.max(m, x.id), 0) + 1
    const item = {
      id: nextId,
      complex_id: Number(body.complex_id),
      unit_type_id: body.unit_type_id ? Number(body.unit_type_id) : null,
      target_price: body.target_price ? Number(body.target_price) : null,
      alert_types: body.alert_types || [],
      is_active: true,
      created_at: new Date().toISOString(),
    }
    raw.push(item)
    saveRawWatchlist(raw)
    const [hydrated] = await hydrateWatchlist([item])
    return hydrated
  },
  async updateWatchlist(id, body) {
    const raw = await loadRawWatchlist()
    const idx = raw.findIndex(x => x.id === Number(id))
    if (idx < 0) throw new Error('항목을 찾을 수 없습니다.')
    raw[idx] = { ...raw[idx], ...body }
    saveRawWatchlist(raw)
    const [hydrated] = await hydrateWatchlist([raw[idx]])
    return hydrated
  },
  async deleteWatchlist(id) {
    const raw = await loadRawWatchlist()
    saveRawWatchlist(raw.filter(x => x.id !== Number(id)))
    return { ok: true }
  },

  async getAlertLogs(limit = 30) {
    try {
      const data = await fetchJson('alerts.json')
      return (data.items || []).slice(0, limit)
    } catch {
      return []
    }
  },

  // Simulator & Budget & HoldVsBuy
  async simulate(body) {
    return simulateLocal(body)
  },
  async holdVsBuy(body) {
    return calcHoldVsBuy(body)
  },
  async compareCost(body) {
    return calcTotalCostCompare(body)
  },
  async getSimulatorRegions() {
    return Object.entries(REGION_RULES).map(([code, info]) => ({
      code,
      name: info.name,
      type: info.type,
    }))
  },

  // Prediction (스냅샷 + 브라우저 선형추세 근사 예측)
  async getPrediction(complexId, unitTypeId) {
    return getPredictionMerged(complexId, unitTypeId)
  },
  async runPrediction(complexId, unitTypeId) {
    const txs = (await getTxForComplex(complexId)).filter(t => t.unit_type_id === Number(unitTypeId) && t.deal_date)
    if (txs.length < 12) {
      const res = { confidence: '불가', reason: `데이터 부족 (${txs.length}건, 최소 12건 필요)` }
      saveLocalPrediction(`${complexId}:${unitTypeId}`, res)
      return { ...res, message: '예측 불가 (데이터 부족)' }
    }
    const monthly = new Map()
    for (const t of txs) {
      const ym = t.deal_date.slice(0, 7)
      if (!monthly.has(ym)) monthly.set(ym, [])
      monthly.get(ym).push(t.price)
    }
    const months = [...monthly.keys()].sort()
    const ys = months.map(ym => {
      const arr = monthly.get(ym)
      return arr.reduce((a, b) => a + b, 0) / arr.length
    })
    const n = ys.length
    const xs = ys.map((_, i) => i)
    const mx = xs.reduce((a, b) => a + b, 0) / n
    const my = ys.reduce((a, b) => a + b, 0) / n
    let num = 0, den = 0
    for (let i = 0; i < n; i++) {
      num += (xs[i] - mx) * (ys[i] - my)
      den += (xs[i] - mx) * (xs[i] - mx)
    }
    const slope = den ? num / den : 0
    const intercept = my - slope * mx
    const residuals = ys.map((y, i) => y - (intercept + slope * i))
    const std = Math.sqrt(residuals.reduce((a, r) => a + r * r, 0) / Math.max(1, n - 2)) || my * 0.05

    const at = (h) => {
      const mid = Math.max(0, Math.round(intercept + slope * (n - 1 + h)))
      const band = Math.round(std * Math.sqrt(1 + h / 12) * 1.28)
      return { mid, low: Math.max(0, mid - band), high: mid + band }
    }
    const p3 = at(3), p6 = at(6), p12 = at(12)
    const confidence = n >= PRED_CONF_HIGH_MONTHS ? '높음' : n >= PRED_CONF_MID_MONTHS ? '보통' : '낮음'
    const tgtDate = new Date()
    tgtDate.setMonth(tgtDate.getMonth() + 12)
    const pred = {
      confidence,
      reason: '정적 데모 모드: 월평균 실거래 선형추세 기반 근사 예측 (로컬 서버 실행 시 Prophet 모델 적용)',
      pred_3m: p3.mid, pred_3m_low: p3.low, pred_3m_high: p3.high,
      pred_6m: p6.mid, pred_6m_low: p6.low, pred_6m_high: p6.high,
      pred_12m: p12.mid, pred_12m_low: p12.low, pred_12m_high: p12.high,
      pred_target: p12.mid,
      pred_target_date: tgtDate.toISOString().slice(0, 7) + '-01',
      created_at: new Date().toISOString(),
    }
    saveLocalPrediction(`${complexId}:${unitTypeId}`, pred)
    return {
      confidence,
      reason: pred.reason,
      pred_12m: p12.mid,
      message: `예측 완료 (신뢰도: ${confidence})`,
    }
  },

  // News
  async getNews({ region, sentiment, limit = 30 } = {}) {
    const data = await fetchJson('news.json')
    let items = data.items || []
    if (region && region !== '전체') items = items.filter(n => (n.region || '').includes(region))
    if (sentiment && sentiment !== '전체') items = items.filter(n => n.sentiment === sentiment)
    return items.slice(0, limit)
  },
  async getRegionSummary() {
    const data = await fetchJson('news.json')
    return data.region_summary || []
  },
  async getNewsByComplex(complexId, limit = 4) {
    const [complexes, data] = await Promise.all([
      fetchJson('complexes.json'),
      fetchJson('news.json'),
    ])
    const c = complexes.find(x => x.id === Number(complexId))
    const rule = REGION_RULES[(c?.dong_code || '').slice(0, 5)]
    if (!rule?.sigungu) return []
    return (data.items || []).filter(n => (n.region || '').includes(rule.sigungu)).slice(0, limit)
  },
  async collectNews() {
    return { collected: 0, message: '정적 데모 모드에서는 스냅샷 뉴스가 제공됩니다. (실시간 RSS 수집은 로컬 서버에서 지원)' }
  },
  async testTelegram() {
    return {
      ok: false,
      stage: 'config',
      error: '텔레그램 알림 테스트는 로컬 백엔드 서버 실행 시에만 사용할 수 있습니다.',
      fix: 'GitHub 저장소를 클론한 뒤 backend/.env에 TELEGRAM_BOT_TOKEN과 TELEGRAM_CHAT_ID를 설정하고 start.bat으로 실행해 주세요.',
    }
  },

  // Admin
  async getBackfillStatus() {
    const meta = await fetchJson('meta.json')
    return {
      ...meta.backfill_status,
      canceled_count: meta.canceled_count ?? 0,
      direct_deal_count: meta.direct_deal_count ?? 0,
      total_transactions: meta.total_transactions ?? null,
      total_transactions_unique: meta.total_transactions_unique ?? null,
      prediction_coverage: meta.prediction_coverage ?? null,
      data_latest_deal_date: meta.data_latest_deal_date ?? null,
      data_stale_days: meta.data_stale_days ?? null,
    }
  },
  async getTxStats() {
    const meta = await fetchJson('meta.json')
    return meta.tx_stats || []
  },

  // District Compare
  async getDistrictCompare() {
    const data = await fetchJson('districts.json')
    return data.compare || []
  },
  async getDistrictVolumeMatrix() {
    const data = await fetchJson('districts.json')
    return data.volume_matrix || { months: [], max_count: 0, rows: [] }
  },
  async getDistrictTopComplexes(code) {
    const data = await fetchJson('districts.json')
    return (data.top_complexes && data.top_complexes[code]) || []
  },

  // Unit Side-by-Side Compare
  async getCompare(complexUnitIds, params = {}) {
    const [complexes, newsData] = await Promise.all([
      fetchJson('complexes.json'),
      fetchJson('news.json'),
    ])
    const cMap = new Map(complexes.map(c => [c.id, c]))
    const out = []

    for (const part of complexUnitIds.slice(0, 3)) {
      const [cidS, utidS] = String(part).split(':')
      const cid = Number(cidS)
      const utid = utidS && utidS !== 'null' && utidS !== '0' ? Number(utidS) : null
      const c = cMap.get(cid)
      if (!c) continue
      const ut = utid ? c.unit_types.find(u => u.id === utid) : null
      const allTxs = await getTxForComplex(cid)
      const txs = utid ? allTxs.filter(t => t.unit_type_id === utid) : allTxs

      const latest = txs[0] || null
      const current_price = latest ? latest.price : null
      const price_per_pyeong = latest && latest.area > 0 ? Math.round(current_price / (latest.area / PYEONG)) : null
      const max_price = txs.length ? Math.max(...txs.map(t => t.price)) : null
      const from_peak = max_price && current_price ? Number(((current_price - max_price) / max_price * 100).toFixed(1)) : null

      const avgInRange = (fromS, toS) => {
        const arr = txs.filter(t => (t.deal_date || '') >= fromS && (t.deal_date || '') <= toS)
        return arr.length ? Math.round(arr.reduce((a, b) => a + b.price, 0) / arr.length) : null
      }
      const refDate = latest?.deal_date || new Date().toISOString().slice(0, 10)
      const d3 = cutoffDateStr(refDate, 3)
      const d6 = cutoffDateStr(refDate, 6)
      const d12 = cutoffDateStr(refDate, 12)
      const d15 = cutoffDateStr(refDate, 15)
      const refAvg = avgInRange(d3, refDate) || current_price
      const prev3 = avgInRange(d6, d3)
      const prev6 = avgInRange(d12, d6)
      const prev12 = avgInRange(d15, d12)

      const pred = utid ? await getPredictionMerged(cid, utid) : null
      const score = await computeScoreLocal(cid, utid, params)
      const rule = REGION_RULES[(c.dong_code || '').slice(0, 5)] || DEFAULT_RULE

      let loan_simulation = null
      if (params.annual_income && current_price) {
        const sim = simulateLocal({
          property_price: current_price,
          cash: Number(params.cash || 0),
          annual_income: Number(params.annual_income),
          existing_monthly: Number(params.existing_monthly || 0),
          is_no_home: params.is_no_home ?? true,
          interest_rate: Number(params.interest_rate || 3.5),
          loan_period: Number(params.loan_period || 30),
          region_code: (c.dong_code || '').slice(0, 5),
        })
        loan_simulation = {
          max_loan: sim.max_loan,
          required_cash: sim.required_cash,
          monthly_payment: Math.round(sim.monthly_payment),
          dsr: sim.dsr,
          ltv_pct: sim.ltv_pct,
          affordability: score.affordability,
        }
      }

      // 월별 추이 (최근 18개월)
      const mMap = new Map()
      for (const t of txs) {
        if (!t.deal_date) continue
        const ym = t.deal_date.slice(0, 7)
        if (!mMap.has(ym)) mMap.set(ym, [])
        mMap.get(ym).push(t.price)
      }
      const price_history = [...mMap.keys()].sort().slice(-18).map(month => {
        const arr = mMap.get(month)
        return { month, price: Math.round(arr.reduce((a, b) => a + b, 0) / arr.length) }
      })

      const latestNewsDate = newsData.items?.[0]?.published_at?.slice(0, 10)
      const newsCut = cutoffDateStr(latestNewsDate, 1)
      const nearby_news_count_7d = rule.sigungu
        ? (newsData.items || []).filter(n => (n.region || '').includes(rule.sigungu) && (n.published_at || '').slice(0, 10) >= newsCut).length
        : 0

      // 표본 수(분모) 병기 — 평균·변동률이 몇 건으로 계산됐는지 백엔드와 같은 형식으로 내려 준다.
      const countSince = (fromS) =>
        txs.filter(t => (t.deal_date || '') >= fromS && (t.deal_date || '') <= refDate).length
      const sample_counts = {
        all: txs.length,
        m3: countSince(d3),
        m6: countSince(d6),
        m12: countSince(d12),
      }
      const latest_deal_date = latest ? (latest.deal_date || null) : null
      // 경과일은 '오늘(KST)' 기준 — 데이터가 멈춘 기간도 그대로 드러나야 한다
      // (refDate 는 최근 거래일 자신이라 그 기준으로 빼면 항상 0일이 된다).
      const nowKst = new Date(Date.now() + (9 * 60 + new Date().getTimezoneOffset()) * 60000)
      const todayKst = `${nowKst.getFullYear()}-${String(nowKst.getMonth() + 1).padStart(2, '0')}-${String(nowKst.getDate()).padStart(2, '0')}`
      const days_since_deal = latest_deal_date
        ? Math.max(0, Math.round((new Date(todayKst) - new Date(latest_deal_date)) / 86400000))
        : null

      out.push({
        complex_id: cid,
        unit_type_id: utid,
        complex_name: c.name,
        unit_type_label: ut ? ut.area_type : null,
        exclusive_area: ut ? ut.exclusive_area : null,
        build_year: c.build_year,
        current_price,
        latest_deal_date,
        days_since_deal,
        sample_counts,
        price_per_pyeong,
        from_peak,
        price_3m_change: refAvg && prev3 ? Number(((refAvg - prev3) / prev3 * 100).toFixed(1)) : null,
        price_6m_change: refAvg && prev6 ? Number(((refAvg - prev6) / prev6 * 100).toFixed(1)) : null,
        price_1y_change: refAvg && prev12 ? Number(((refAvg - prev12) / prev12 * 100).toFixed(1)) : null,
        prediction_12m: pred?.pred_12m ?? null,
        prediction_confidence: pred && pred.confidence !== '미실행' ? pred.confidence : null,
        recommend_score: score,
        loan_simulation,
        district_regulation: rule.regulation_type,
        nearby_news_count_7d,
        walk_to_subway: null,
        walk_to_school: null,
        price_history,
      })
    }
    return out
  },

  // Recommend / Score
  async getTopRecommend(params = {}) {
    const limit = params.limit || 10
    const watchlist = await staticApi.getWatchlist()
    const results = []
    for (const item of watchlist) {
      if (!item.is_active) continue
      const score = await computeScoreLocal(item.complex_id, item.unit_type_id, params)
      const pred = item.unit_type_id ? await getPredictionMerged(item.complex_id, item.unit_type_id) : null
      results.push({
        watchlist_id: item.id,
        complex_id: item.complex_id,
        complex_name: item.complex_name,
        dong_code: item.dong_code,
        unit_type_id: item.unit_type_id,
        unit_type_label: item.unit_type_label,
        exclusive_area: item.exclusive_area,
        current_price: item.current_price,
        pred_12m: pred?.pred_12m ?? null,
        target_price: item.target_price,
        score,
      })
    }
    results.sort((a, b) => b.score.total - a.score.total)
    return results.slice(0, limit)
  },
  async getScore(complexId, unitTypeId, params = {}) {
    return computeScoreLocal(complexId, unitTypeId, params)
  },
}
