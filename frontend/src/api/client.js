import { staticApi } from './staticClient'

export const IS_STATIC_MODE =
  import.meta.env.VITE_API_MODE === 'static' ||
  (typeof window !== 'undefined' && window.location.hostname.endsWith('github.io'))

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001/api'

let _profilesPromise = null
function fetchComplexProfiles() {
  if (!_profilesPromise) {
    const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
    _profilesPromise = fetch(`${base}/data/complex_profiles.json`)
      .then(r => (r.ok ? r.json() : {}))
      .catch(() => ({}))
  }
  return _profilesPromise
}

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || '요청 실패')
  }
  return res.json()
}

const httpApi = {
  getCities: () => request('/regions/cities'),
  getDistricts: (city) => request(`/regions/${encodeURIComponent(city)}/districts`),
  getDongs: (district) => request(`/regions/${encodeURIComponent(district)}/dongs`),
  getComplexesByDong: (dongCode) => request(`/complexes/dong/${dongCode}`),
  searchComplexes: ({ q = '', lawd_cd = '', max_price, limit = 60 } = {}) => {
    const p = new URLSearchParams()
    if (q) p.set('q', q)
    if (lawd_cd) p.set('lawd_cd', lawd_cd)
    if (max_price != null && max_price > 0) p.set('max_price', max_price)
    if (limit) p.set('limit', limit)
    return request(`/complexes/search?${p}`)
  },
  getComplexDetail: (id) => request(`/complexes/${id}`),
  getComplexProfiles: () => fetchComplexProfiles(),
  collectTransactions: (dongCode, months = 12) =>
    request(`/collect/${dongCode}?months=${months}`, { method: 'POST' }),
  getPrices: (complexId, { unitTypeId, period, includeDirect = false } = {}) => {
    const params = new URLSearchParams()
    if (unitTypeId != null) params.set('unit_type_id', unitTypeId)
    if (period) params.set('period', period)
    if (includeDirect) params.set('include_direct', 'true')
    const qs = params.toString()
    return request(`/prices/${complexId}${qs ? `?${qs}` : ''}`)
  },
  getPriceSummary: (complexId, { unitTypeId, period, includeDirect = false } = {}) => {
    const params = new URLSearchParams()
    if (unitTypeId != null) params.set('unit_type_id', unitTypeId)
    if (period) params.set('period', period)
    if (includeDirect) params.set('include_direct', 'true')
    const qs = params.toString()
    return request(`/prices/${complexId}/summary${qs ? `?${qs}` : ''}`)
  },
  getCollectStatus: () => request('/collect/status'),
  getBargains: ({ lawd_cd = '', limit = 10 } = {}) => {
    const p = new URLSearchParams()
    if (lawd_cd) p.set('lawd_cd', lawd_cd)
    if (limit) p.set('limit', limit)
    return request(`/market/bargains?${p}`)
  },
  getFloorStats: (complexId, { unitTypeId, period = '3y', includeDirect = false } = {}) => {
    const p = new URLSearchParams()
    if (unitTypeId != null) p.set('unit_type_id', unitTypeId)
    if (period) p.set('period', period)
    if (includeDirect) p.set('include_direct', 'true')
    return request(`/prices/${complexId}/floors?${p}`)
  },
  getRentMetrics: (complexId, { unitTypeId } = {}) => {
    const p = new URLSearchParams()
    if (unitTypeId != null) p.set('unit_type_id', unitTypeId)
    const qs = p.toString()
    return request(`/prices/${complexId}/rent${qs ? `?${qs}` : ''}`)
  },

  // Watchlist
  getWatchlist: () => request('/watchlist'),
  addWatchlist: (body) => request('/watchlist', { method: 'POST', body: JSON.stringify(body) }),
  updateWatchlist: (id, body) => request(`/watchlist/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteWatchlist: (id) => request(`/watchlist/${id}`, { method: 'DELETE' }).catch(() => null),

  // Alert logs
  getAlertLogs: (limit = 30) => request(`/alert-logs?limit=${limit}`),

  // Simulator & Budget
  simulate: (body) => request('/simulator/calculate', { method: 'POST', body: JSON.stringify(body) }),
  calculateBudget: (body) => request('/simulator/budget', { method: 'POST', body: JSON.stringify(body) }),
  holdVsBuy: (body) => request('/simulator/hold-vs-buy', { method: 'POST', body: JSON.stringify(body) }),
  compareCost: (body) => request('/simulator/compare-cost', { method: 'POST', body: JSON.stringify(body) }),
  getSimulatorRegions: () => request('/simulator/regions'),

  // Prediction
  getPrediction: (complexId, unitTypeId) =>
    request(`/prediction/${complexId}/${unitTypeId}`),
  runPrediction: (complexId, unitTypeId) =>
    request(`/prediction/run/${complexId}/${unitTypeId}`, { method: 'POST' }),

  // News
  getNews: ({ region, sentiment, limit = 30 } = {}) => {
    const p = new URLSearchParams()
    if (region && region !== '전체') p.set('region', region)
    if (sentiment && sentiment !== '전체') p.set('sentiment', sentiment)
    p.set('limit', limit)
    return request(`/news?${p}`)
  },
  getRegionSummary: () => request('/news/region-summary'),
  getNewsByComplex: (complexId, limit = 4) =>
    request(`/news/complex/${complexId}?limit=${limit}`),
  collectNews: () => request('/news/collect', { method: 'POST' }),
  testTelegram: () => request('/test/telegram', { method: 'POST' }),

  // Admin
  getBackfillStatus: () => request('/admin/backfill-status'),
  getTxStats: () => request('/admin/tx-stats'),

  // District Compare
  getDistrictCompare: () => request('/districts/compare'),
  getDistrictVolumeMatrix: (months = 36) => request(`/districts/volume-matrix?months=${months}`),
  getDistrictTopComplexes: (code) => request(`/districts/${code}/top-complexes`),

  // Unit Side-by-Side Compare
  getCompare: (complexUnitIds, params = {}) => {
    const p = new URLSearchParams({ complex_unit_ids: complexUnitIds.join(',') })
    if (params.annual_income) p.set('annual_income', params.annual_income)
    if (params.cash) p.set('cash', params.cash)
    if (params.is_no_home != null) p.set('is_no_home', params.is_no_home)
    if (params.existing_monthly) p.set('existing_monthly', params.existing_monthly)
    if (params.interest_rate) p.set('interest_rate', params.interest_rate)
    if (params.loan_period) p.set('loan_period', params.loan_period)
    return request(`/compare?${p}`)
  },

  // Recommend / Score
  getTopRecommend: ({ limit = 10, annual_income, cash, is_no_home, existing_monthly, interest_rate, loan_period } = {}) => {
    const p = new URLSearchParams({ limit })
    if (annual_income) p.set('annual_income', annual_income)
    if (cash) p.set('cash', cash)
    if (is_no_home != null) p.set('is_no_home', is_no_home)
    if (existing_monthly) p.set('existing_monthly', existing_monthly)
    if (interest_rate) p.set('interest_rate', interest_rate)
    if (loan_period) p.set('loan_period', loan_period)
    return request(`/recommend/top?${p}`)
  },
  getScore: (complexId, unitTypeId, { annual_income, cash, is_no_home, existing_monthly, interest_rate, loan_period } = {}) => {
    const p = new URLSearchParams()
    if (annual_income) p.set('annual_income', annual_income)
    if (cash) p.set('cash', cash)
    if (is_no_home != null) p.set('is_no_home', is_no_home)
    if (existing_monthly) p.set('existing_monthly', existing_monthly)
    if (interest_rate) p.set('interest_rate', interest_rate)
    if (loan_period) p.set('loan_period', loan_period)
    const qs = p.toString()
    return request(`/recommend/score/${complexId}/${unitTypeId}${qs ? `?${qs}` : ''}`)
  },
}

export const api = IS_STATIC_MODE ? staticApi : httpApi
