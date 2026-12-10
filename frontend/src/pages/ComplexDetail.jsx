import { useState, useEffect, useMemo } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  RadarChart,
  Radar,
  PolarGrid,
  PolarAngleAxis,
} from 'recharts'
import { api } from '../api/client'
import DataSourceNote from '../components/DataSourceNote'
import { useProfile } from '../context/ProfileContext'
import WatchlistModal from '../components/WatchlistModal'
import LivingCheckCard from '../components/LivingCheckCard'
import { attachTxDiscounts, computeFloorStats, getSameFloorRecent } from '../utils/marketAnalytics'
import { getComplexListings, getComplexRentListings, listingSourceLabel } from '../api/listings'

const SENTIMENT_STYLE = {
  호재: { badge: 'bg-green-900/40 border-green-700 text-green-300' },
  악재: { badge: 'bg-red-900/40 border-red-700 text-red-300' },
  중립: { badge: 'bg-gray-800 border-gray-700 text-gray-300' },
}

function RelatedNews({ complexId }) {
  const [news, setNews] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    api.getNewsByComplex(complexId, 4)
      .then(setNews)
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [complexId])

  if (loading) return <p className="text-xs text-gray-400 py-2">불러오는 중...</p>
  if (news.length === 0) return (
    <p className="text-xs text-gray-400 py-2">관련 뉴스가 없습니다. 뉴스 페이지에서 수집하세요.</p>
  )

  return (
    <div className="space-y-2">
      {news.map(item => {
        const style = SENTIMENT_STYLE[item.sentiment] || SENTIMENT_STYLE['중립']
        return (
          <a
            key={item.id}
            href={item.url || '#'}
            target="_blank"
            rel="noopener noreferrer"
            className="block px-3 py-2 rounded-lg bg-gray-800/40 hover:bg-gray-800/70 transition-colors group"
          >
            <div className="flex items-start gap-2">
              <span className={`flex-shrink-0 mt-0.5 px-1.5 py-0.5 text-xs rounded border ${style.badge}`}>
                {item.sentiment}
              </span>
              <p className="text-xs text-gray-200 line-clamp-2 group-hover:text-blue-300 transition-colors leading-snug">
                {item.title}
              </p>
            </div>
            {item.published_at && (
              <p className="text-xs text-gray-400 mt-1">
                {new Date(item.published_at).toLocaleDateString('ko-KR', { month: 'short', day: 'numeric' })}
              </p>
            )}
          </a>
        )
      })}
    </div>
  )
}

function formatPrice(manwon) {
  if (manwon == null) return '-'
  if (manwon >= 10000) {
    const eok = Math.floor(manwon / 10000)
    const rem = manwon % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${manwon.toLocaleString()}만`
}

/** 매물 층 표기 — 실제 층이 없고 구간('저층'/'중층'/'고층')만 있으면 구간명을 쓴다. */
function listingFloorText(item, empty = '-') {
  if (!item) return empty
  if (item.floor_label) return item.floor_label
  if (item.floor != null) return `${item.floor}층`
  return empty
}

const PERIODS = [
  { key: '3m', label: '3개월' },
  { key: '6m', label: '6개월' },
  { key: '1y', label: '1년' },
  { key: '3y', label: '3년' },
]

const PAGE_SIZE = 20

// ─── 공유 콘텐츠 컴포넌트 (페이지 & 모달 공용) ────────────────────────────────

export function ComplexDetailContent({ complexId, onClose, isModal = false }) {
  const { profile } = useProfile()
  const [complex, setComplex] = useState(null)
  const [complexProfile, setComplexProfile] = useState(null)
  const [selectedUnitTypeId, setSelectedUnitTypeId] = useState(null)
  const [period, setPeriod] = useState('1y')
  const [includeDirect, setIncludeDirect] = useState(false)
  const [prices, setPrices] = useState([])
  const [summary, setSummary] = useState(null)
  const [floorStats, setFloorStats] = useState(null)
  const [rentMetrics, setRentMetrics] = useState(null)
  const [totalRentsMeta, setTotalRentsMeta] = useState(0)
  const [selectedFloor, setSelectedFloor] = useState('')
  const [chartMode, setChartMode] = useState('auto') // 'auto'(200건+ 월별 중위 축약) | 'all'(전체 점)
  const [page, setPage] = useState(1)
  const [showWatchlistModal, setShowWatchlistModal] = useState(false)
  const [watchlistSaved, setWatchlistSaved] = useState(false)
  const [loadingComplex, setLoadingComplex] = useState(true)
  const [loadingPrices, setLoadingPrices] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    setLoadingComplex(true)
    setComplex(null)
    setError(null)
    setPrices([])
    setSummary(null)
    setSelectedUnitTypeId(null)
    setWatchlistSaved(false)
    api.getComplexDetail(complexId)
      .then(setComplex)
      .catch(e => setError(e.message))
      .finally(() => setLoadingComplex(false))
    api.getComplexProfiles()
      .then(all => setComplexProfile(all?.[String(complexId)] || null))
      .catch(() => setComplexProfile(null))
    api.getCollectStatus()
      .then(st => setTotalRentsMeta(Number(st?.total_rents ?? 0)))
      .catch(() => setTotalRentsMeta(0))
  }, [complexId])

  useEffect(() => {
    if (!complex) return
    setLoadingPrices(true)
    setPage(1)
    const opts = { period, unitTypeId: selectedUnitTypeId, includeDirect }
    Promise.all([
      api.getPrices(complexId, opts),
      api.getPriceSummary(complexId, opts),
      api.getFloorStats(complexId, { unitTypeId: selectedUnitTypeId, period, includeDirect }).catch(() => null),
    ])
      .then(([p, s, fs]) => {
        setPrices(p)
        setSummary(s)
        setFloorStats(fs || computeFloorStats(p))
        api.getRentMetrics(complexId, { unitTypeId: selectedUnitTypeId })
          .then(setRentMetrics)
          .catch(() => setRentMetrics(null))
      })
      .catch(e => setError(e.message))
      .finally(() => setLoadingPrices(false))
  }, [complexId, complex, selectedUnitTypeId, period, includeDirect])

  // 예측
  const [prediction, setPrediction] = useState(null)
  const [predRunning, setPredRunning] = useState(false)

  // 종합 점수
  const [score, setScore] = useState(null)
  const [scoreLoading, setScoreLoading] = useState(false)

  const profileParams = useMemo(() => ({
    annual_income: profile.annual_income || undefined,
    cash: profile.cash || undefined,
    is_no_home: profile.is_no_home,
    existing_monthly: profile.existing_monthly || undefined,
    interest_rate: profile.interest_rate || 3.5,
    loan_period: profile.loan_period || 30,
  }), [profile])

  useEffect(() => {
    setPrediction(null)
    setScore(null)
    if (!selectedUnitTypeId) return
    api.getPrediction(complexId, selectedUnitTypeId)
      .then(setPrediction)
      .catch(() => {})
  }, [complexId, selectedUnitTypeId])

  async function handleRunPrediction() {
    if (!selectedUnitTypeId) return
    setPredRunning(true)
    try {
      await api.runPrediction(complexId, selectedUnitTypeId)
      const p = await api.getPrediction(complexId, selectedUnitTypeId)
      setPrediction(p)
      setScore(null)
    } catch (e) {
      alert(`예측 실패: ${e.message}`)
    } finally {
      setPredRunning(false)
    }
  }

  async function handleLoadScore() {
    if (!selectedUnitTypeId) return
    setScoreLoading(true)
    try {
      const s = await api.getScore(complexId, selectedUnitTypeId, profileParams)
      setScore(s)
    } catch (e) {
      alert(`점수 계산 실패: ${e.message}`)
    } finally {
      setScoreLoading(false)
    }
  }

  const { maxPrice, minPrice } = useMemo(() => {
    if (!prices.length) return {}
    const ps = prices.map(p => p.price)
    return { maxPrice: Math.max(...ps), minPrice: Math.min(...ps) }
  }, [prices])

  const pricesWithDiscount = useMemo(() => attachTxDiscounts(prices), [prices])
  const sortedDesc = useMemo(() => [...pricesWithDiscount].reverse(), [pricesWithDiscount])
  const totalPages = Math.ceil(sortedDesc.length / PAGE_SIZE)
  const pageItems = sortedDesc.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)

  const uniqueFloors = useMemo(() => {
    const s = new Set()
    for (const p of prices) {
      if (p.floor != null) s.add(Number(p.floor))
    }
    return [...s].sort((a, b) => a - b)
  }, [prices])

  const sameFloorRecent = useMemo(() => {
    if (!selectedFloor) return []
    return getSameFloorRecent(prices, Number(selectedFloor), 0)
  }, [prices, selectedFloor])

  const isAggregatedChart = chartMode === 'auto' && prices.length > 200

  // 예측 + 전세 추이 포함 차트 데이터 (200건 초과 시 월별 중위가 라인 + 최근 50건 개별 점, A-3 #2)
  const chartWithPred = useMemo(() => {
    let base
    if (isAggregatedChart) {
      const byMonth = new Map()
      for (const p of prices) {
        const ym = (p.deal_date || '').slice(0, 7)
        if (!ym) continue
        if (!byMonth.has(ym)) byMonth.set(ym, [])
        byMonth.get(ym).push(p.price)
      }
      base = [...byMonth.keys()].sort().map(ym => {
        const arr = [...byMonth.get(ym)].sort((a, b) => a - b)
        const midIdx = Math.floor(arr.length / 2)
        const med = arr.length % 2 === 0 ? Math.round((arr[midIdx - 1] + arr[midIdx]) / 2) : arr[midIdx]
        return {
          deal_date: `${ym}-15`,
          price: med,
          is_monthly_agg: true,
          agg_month: ym,
          agg_min: arr[0],
          agg_max: arr[arr.length - 1],
          agg_count: arr.length,
          recent_dot: null,
          jeonse: null,
          pred: null,
          pred_low: null,
          pred_diff: null,
        }
      })
      const recent50 = prices.slice(-50)
      for (const p of recent50) {
        base.push({
          deal_date: p.deal_date,
          price: null,
          recent_dot: p.price,
          floor: p.floor,
          area: p.area,
          jeonse: null,
          pred: null,
          pred_low: null,
          pred_diff: null,
        })
      }
      base.sort((a, b) => (a.deal_date || '').localeCompare(b.deal_date || ''))
    } else {
      base = prices.map(p => ({
        deal_date: p.deal_date,
        price: p.price,
        floor: p.floor,
        area: p.area,
        recent_dot: null,
        jeonse: null,
        pred: null,
        pred_low: null,
        pred_diff: null,
      }))
    }
    if (rentMetrics?.jeonse_trend?.length) {
      const minDate = prices[0]?.deal_date || ''
      for (const jt of rentMetrics.jeonse_trend) {
        if (!minDate || jt.deal_date >= minDate) {
          base.push({
            deal_date: jt.deal_date, price: null, recent_dot: null, jeonse: jt.jeonse_price, pred: null, pred_low: null, pred_diff: null,
          })
        }
      }
      base.sort((a, b) => (a.deal_date || '').localeCompare(b.deal_date || ''))
    }
    if (!prediction?.pred_3m || prediction.confidence === '불가' || prediction.confidence === '미실행') {
      return base
    }
    const today = new Date()
    const addM = (mo) => {
      const d = new Date(today.getFullYear(), today.getMonth() + mo, 1)
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-01`
    }
    const lastPrice = prices.length ? prices[prices.length - 1].price : 0
    base.push(
      { deal_date: addM(0),  price: null, recent_dot: null, jeonse: null, pred: lastPrice,            pred_low: null, pred_diff: null },
      { deal_date: addM(3),  price: null, recent_dot: null, jeonse: null, pred: prediction.pred_3m,   pred_low: prediction.pred_3m_low,  pred_diff: (prediction.pred_3m_high  - prediction.pred_3m_low)  },
      { deal_date: addM(6),  price: null, recent_dot: null, jeonse: null, pred: prediction.pred_6m,   pred_low: prediction.pred_6m_low,  pred_diff: (prediction.pred_6m_high  - prediction.pred_6m_low)  },
      { deal_date: addM(12), price: null, recent_dot: null, jeonse: null, pred: prediction.pred_12m,  pred_low: prediction.pred_12m_low, pred_diff: (prediction.pred_12m_high - prediction.pred_12m_low) },
    )
    return base
  }, [prices, prediction, rentMetrics, isAggregatedChart])

  const todayStr = useMemo(() => {
    const d = new Date()
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  }, [])

  if (loadingComplex) return (
    <div className="flex items-center justify-center py-24">
      <Spinner size="lg" />
    </div>
  )

  if (error) return (
    <div className="flex flex-col items-center justify-center py-24 gap-3">
      <p className="text-red-400">{error}</p>
      <button className="btn-secondary" onClick={onClose}>닫기</button>
    </div>
  )

  if (!complex) return null

  return (
    <div className="space-y-4 sm:space-y-5 pb-8 sm:pb-6">
      {showWatchlistModal && (
        <WatchlistModal
          complex={complex}
          onClose={() => setShowWatchlistModal(false)}
          onSaved={() => setWatchlistSaved(true)}
        />
      )}

      {/* 헤더 (모달에서는 모바일 스크롤 시 상단 고정) */}
      <div className={`${isModal ? 'sticky top-0 z-20 bg-gray-950/95 sm:bg-gray-900/95 backdrop-blur-md border-b border-gray-800 px-4 py-3 sm:px-6 sm:py-4' : 'px-0 pt-0 pb-2'}`}>
        <div className="flex items-start justify-between gap-2.5">
          <div className="min-w-0 flex-1">
            <h1 className="text-lg sm:text-xl font-bold text-gray-100 leading-tight break-keep">{complex.name}</h1>
            {complex.address && (
              <p className="text-xs sm:text-sm text-gray-400 mt-0.5 truncate">{complex.address}</p>
            )}
          </div>
          <div className="flex items-center gap-1.5 flex-shrink-0">
            <button
              className={`flex items-center gap-1.5 min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium transition-all ${
                watchlistSaved
                  ? 'bg-yellow-600/20 border border-yellow-600 text-yellow-300'
                  : 'bg-gray-800 border border-gray-700 text-gray-200 hover:border-yellow-600 hover:text-yellow-300'
              }`}
              onClick={() => setShowWatchlistModal(true)}
            >
              <svg className="w-3.5 h-3.5" fill={watchlistSaved ? 'currentColor' : 'none'} stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
                  d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
              </svg>
              {watchlistSaved ? '저장됨' : '관심'}
            </button>
            <button
              className="w-11 h-11 sm:w-8 sm:h-8 flex items-center justify-center rounded-lg text-gray-300 hover:text-white hover:bg-gray-800 transition-colors"
              onClick={onClose}
              title="닫기 (Esc)"
              aria-label="닫기"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <div className={`${isModal ? 'px-4 sm:px-6' : ''} space-y-4 sm:space-y-5`}>
      {/* 기본 정보 + 단지 메타 태그 (B-5) */}
      <div className="card space-y-3">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
          <InfoItem label="준공연도" value={complexProfile?.move_in || (complex.build_year ? `${complex.build_year}년` : '-')} />
          <InfoItem label="세대수" value={(complex.total_units || complexProfile?.units) ? `${(complex.total_units || complexProfile.units).toLocaleString()}세대` : '미등록'} />
          <InfoItem label="시공사 / 형태" value={complex.builder || complexProfile?.shape || '-'} />
          <InfoItem label="평형 종류" value={`${complex.unit_types.length}종`} />
        </div>
        {complexProfile ? (
          <div className="pt-2.5 border-t border-gray-800 space-y-1.5">
            <div className="flex items-center gap-1.5 flex-wrap text-xs">
              {complexProfile.station && (
                <span className="px-2 py-0.5 rounded bg-blue-900/30 border border-blue-800 text-blue-300">
                  🚇 {complexProfile.station}{complexProfile.walk_min != null ? ` 도보 ${complexProfile.walk_min}분` : ''}
                </span>
              )}
              {complexProfile.lines?.length > 0 && (
                <span className="px-2 py-0.5 rounded bg-gray-800 border border-gray-700 text-gray-300">
                  {complexProfile.lines.join(' · ')}
                </span>
              )}
              {complexProfile.school && (
                <span className="px-2 py-0.5 rounded bg-emerald-900/30 border border-emerald-800 text-emerald-300">
                  🏫 {complexProfile.school}
                </span>
              )}
              {complexProfile.parking && (
                <span className="px-2 py-0.5 rounded bg-gray-800 border border-gray-700 text-gray-300">
                  🚗 {complexProfile.parking}
                </span>
              )}
            </div>
            {complexProfile.note && (
              <p className="text-xs text-gray-400">{complexProfile.note}</p>
            )}
          </div>
        ) : (
          <p className="text-xs text-gray-400 pt-1 border-t border-gray-800/60">
            역세권·학군·주차 메타 미등록 (기흥역세권 6단지 우선 큐레이션 완료)
          </p>
        )}
      </div>

      {/* 평형 탭 + 예측 실행 */}
      {complex.unit_types.length > 0 && (
        <div className="space-y-2.5">
          <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1 sm:flex-wrap sm:overflow-visible">
            <button
              className={`flex-shrink-0 min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium transition-colors ${
                selectedUnitTypeId === null
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-800 text-gray-300 hover:bg-gray-700 hover:text-white'
              }`}
              onClick={() => setSelectedUnitTypeId(null)}
            >
              전체
            </button>
            {[...complex.unit_types]
              .sort((a, b) => (a.exclusive_area ?? 0) - (b.exclusive_area ?? 0))
              .map(ut => (
                <button
                  key={ut.id}
                  className={`flex-shrink-0 min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium transition-colors whitespace-nowrap ${
                    selectedUnitTypeId === ut.id
                      ? 'bg-blue-600 text-white'
                      : 'bg-gray-800 text-gray-300 hover:bg-gray-700 hover:text-white'
                  }`}
                  onClick={() => setSelectedUnitTypeId(ut.id)}
                >
                  {ut.area_type ?? '-'}
                  <span className="ml-1 text-xs opacity-90">({ut.exclusive_area?.toFixed(0)}㎡)</span>
                </button>
              ))}
          </div>

          {selectedUnitTypeId && (
            <div className="flex items-center gap-2 flex-wrap">
              <button
                onClick={handleRunPrediction}
                disabled={predRunning}
                className="flex-1 sm:flex-none flex items-center justify-center gap-1.5 px-3 py-2 sm:py-1.5 text-xs rounded-lg border border-orange-800/70 text-orange-300 hover:border-orange-500 disabled:opacity-40 transition-colors bg-orange-950/30"
              >
                {predRunning ? (
                  <svg className="w-3.5 h-3.5 animate-spin" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                  </svg>
                ) : '📈'}
                {predRunning ? '예측 중...' : 'AI 시세 예측'}
              </button>
              <button
                onClick={handleLoadScore}
                disabled={scoreLoading}
                className="flex-1 sm:flex-none flex items-center justify-center gap-1.5 px-3 py-2 sm:py-1.5 text-xs rounded-lg border border-blue-800/70 text-blue-300 hover:border-blue-500 disabled:opacity-40 transition-colors bg-blue-950/30"
              >
                {scoreLoading ? (
                  <svg className="w-3.5 h-3.5 animate-spin" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                  </svg>
                ) : '📊'}
                {scoreLoading ? '분석 중...' : '지금 살까요?'}
              </button>
            </div>
          )}
        </div>
      )}

      {/* 기간 버튼 + 직거래 필터 */}
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-1.5 flex-wrap">
          {PERIODS.map(p => (
            <button
              key={p.key}
              className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1 rounded-md text-xs font-medium transition-colors ${
                period === p.key
                  ? 'bg-gray-700 text-white'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
              onClick={() => setPeriod(p.key)}
            >
              {p.label}
            </button>
          ))}
          {loadingPrices && <Spinner size="sm" />}
        </div>
        <div className="flex items-center gap-2 text-xs">
          <label className="inline-flex items-center gap-1.5 min-h-[44px] sm:min-h-0 text-gray-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeDirect}
              onChange={e => setIncludeDirect(e.target.checked)}
              className="w-4 h-4 rounded border-gray-600 bg-gray-800 text-blue-500"
            />
            직거래 포함
          </label>
          {summary && ((summary.canceled_count || 0) > 0 || (!includeDirect && (summary.direct_count || 0) > 0)) && (
            <span className="text-xs text-gray-400 tabular-nums">
              {[
                summary.canceled_count > 0 ? `해제 ${summary.canceled_count}건` : null,
                !includeDirect && summary.direct_count > 0 ? `직거래 ${summary.direct_count}건` : null,
              ].filter(Boolean).join(' · ')} 제외
            </span>
          )}
        </div>
      </div>
      {summary?.period_start && summary?.period_end && (
        <p className="text-xs text-gray-400 -mt-2 tabular-nums">
          조회 구간: {summary.period_start.slice(0, 7)} ~ {summary.period_end.slice(0, 7)}
          {!includeDirect ? ' · 중개거래 기준(해제·직거래 제외)' : ' · 직거래 포함(해제 제외)'}
        </p>
      )}

      {/* 요약 카드 */}
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <SummaryCard label="최근 실거래가" value={formatPrice(summary.recent_price)} sub={summary.last_deal_date ?? ''} />
          <SummaryCard
            label="기간 최고 대비"
            value={summary.from_peak != null ? `${summary.from_peak > 0 ? '+' : ''}${summary.from_peak}%` : '-'}
            valueColor={summary.from_peak == null ? 'text-gray-400' : summary.from_peak < 0 ? 'text-red-400' : summary.from_peak > 0 ? 'text-green-400' : 'text-gray-400'}
            sub={`수집기간 최고 ${formatPrice(summary.max_price)}`}
          />
          <SummaryCard label="기간 평균가" value={formatPrice(summary.avg_price)} sub={`최저 ${formatPrice(summary.min_price)}`} />
          <SummaryCard label="거래 건수" value={summary.deal_count > 0 ? `${summary.deal_count}건` : '-'} sub={PERIODS.find(p => p.key === period)?.label + ' 내'} />
        </div>
      )}

      {/* 현재 등록 매물 · 호가 변동 (작업 5) — 실거래 요약 카드 바로 아래 */}
      <ListingBoard complex={complex} />

      {/* 전월세 호가 (작업 9-4) — 호가 기준 전세가율·갭 (실거래 전세와 분리) */}
      <RentBoard complex={complex} totalRentsMeta={totalRentsMeta} />

      {/* 전월세 실거래: 전세가율 · 갭(매매−전세) 3-스탯 카드 (B-1 / 작업 2) */}
      {rentMetrics && (
        rentMetrics.insufficient_months ? (
          <div className="px-3.5 py-2.5 rounded-xl bg-gray-900 border border-gray-800 flex items-center justify-between gap-2 text-xs text-gray-400">
            <span>
              전월세 실거래: 수집 기간 6개월 미만({rentMetrics.coverage_months ?? 0}개월) — 전세가율·갭 미표시 (추정 금지 · 출처: 국토부 전월세 실거래)
            </span>
          </div>
        ) : rentMetrics.jeonse_price != null && rentMetrics.jeonse_ratio != null ? (
          <div className="space-y-1.5">
            <p className="text-xs font-semibold text-gray-300 px-1">전월세 실거래</p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <div className="rounded-xl p-3.5 bg-emerald-950/20 border border-emerald-800/60">
                <p className="text-xs text-emerald-200">전세가율 (실거래 · 최근 3개월 중위)</p>
                <p className="text-lg font-bold text-emerald-400 mt-0.5 tabular-nums">
                  {`${rentMetrics.jeonse_ratio}%`}
                </p>
                <p className="text-xs text-emerald-200/80 mt-0.5 tabular-nums">
                  전세 {formatPrice(rentMetrics.jeonse_price)} ({rentMetrics.jeonse_count}건)
                </p>
              </div>
              <div className="rounded-xl p-3.5 bg-gray-900 border border-gray-800">
                <p className="text-xs text-gray-300">갭 (실거래 매매 중위 − 전세 중위)</p>
                <p className="text-lg font-bold text-gray-100 mt-0.5 tabular-nums">
                  {formatPrice(rentMetrics.gap)}
                </p>
                <p className="text-xs text-gray-400 mt-0.5 tabular-nums">
                  {rentMetrics.monthly_convert
                    ? `월세 환산보증금 ${formatPrice(rentMetrics.monthly_convert)}`
                    : `${rentMetrics.sale_price_basis || '매매 3개월 중위가'} ${formatPrice(rentMetrics.sale_price_used)} 기준`}
                </p>
              </div>
              <div className="rounded-xl p-3.5 bg-gray-900 border border-gray-800">
                <p className="text-xs text-gray-300">갭 매수 필요현금 (실거래 기준)</p>
                <p className="text-lg font-bold text-orange-400 mt-0.5 tabular-nums">
                  {formatPrice(rentMetrics.gap_cash)}
                </p>
                <p className="text-xs text-gray-400 mt-0.5 tabular-nums">
                  취득세·중개보수(VAT) {formatPrice(rentMetrics.closing_cost)} 포함 (B-1 정본)
                </p>
              </div>
            </div>
            <DataSourceNote
              dataset="rent"
              asOf={rentMetrics.as_of}
              overrides={rentMetrics.source ? { source: rentMetrics.source } : undefined}
              className="px-1"
            />
          </div>
        ) : (
          <div className="px-3.5 py-2.5 rounded-xl bg-gray-900 border border-gray-800 flex items-center justify-between gap-2 text-xs text-gray-400">
            <span>전월세 실거래 데이터 없음 — 국토부 아파트 전월세 API(RTMSDataSvcAptRent) 수집 후 실거래 전세가율·갭이 자동 표시됩니다.</span>
          </div>
        )
      )}

      {/* 시세 차트 */}
      <div className="card">
        <div className="flex items-center justify-between gap-2 flex-wrap mb-4">
          <div className="flex items-center gap-2 flex-wrap">
            <h2 className="text-sm font-semibold text-gray-200">시세 추이</h2>
            {isAggregatedChart && (
              <span className="px-2 py-0.5 text-xs rounded bg-blue-900/30 border border-blue-800/60 text-blue-300 tabular-nums">
                월별 중위 + 최근 50건 ({prices.length}건 축약)
              </span>
            )}
          </div>
          {prices.length > 200 && (
            <div className="flex items-center gap-1 text-xs bg-gray-800/60 rounded-lg p-0.5">
              <button
                onClick={() => setChartMode('auto')}
                className={`min-h-[44px] sm:min-h-0 px-2.5 py-1.5 sm:py-1 rounded ${chartMode === 'auto' ? 'bg-blue-600 text-white' : 'text-gray-300 hover:text-white'}`}
              >
                월별 중위
              </button>
              <button
                onClick={() => setChartMode('all')}
                className={`min-h-[44px] sm:min-h-0 px-2.5 py-1.5 sm:py-1 rounded tabular-nums ${chartMode === 'all' ? 'bg-blue-600 text-white' : 'text-gray-300 hover:text-white'}`}
              >
                전체 {prices.length}건
              </button>
            </div>
          )}
        </div>
        {loadingPrices && prices.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 gap-2.5 text-gray-300 text-xs">
            <Spinner size="md" />
            <span>36개월 실거래 불러오는 중...</span>
          </div>
        ) : !loadingPrices && prices.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-10 text-gray-400 text-sm">
            이 기간의 거래 데이터가 없습니다.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={260}>
            <ComposedChart data={chartWithPred} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
              <XAxis dataKey="deal_date" tick={{ fill: '#9ca3af', fontSize: 11 }} tickLine={false} axisLine={{ stroke: '#374151' }} interval="preserveStartEnd" minTickGap={28} />
              <YAxis tickFormatter={v => `${(v / 10000).toFixed(0)}억`} tick={{ fill: '#9ca3af', fontSize: 11 }} tickLine={false} axisLine={false} width={44} />
              <Tooltip
                content={<PriceTooltip />}
                allowEscapeViewBox={{ x: false, y: true }}
                wrapperStyle={{ pointerEvents: 'none', zIndex: 30 }}
              />
              {/* 예측 신뢰구간 (stacked area hack) */}
              <Area type="linear" stackId="ci" dataKey="pred_low"  fill="transparent" stroke="none" connectNulls isAnimationActive={false} />
              <Area type="linear" stackId="ci" dataKey="pred_diff" fill="rgba(249,115,22,0.15)" stroke="none" connectNulls isAnimationActive={false} />
              {/* 실거래가(또는 월별 중위가) 라인 */}
              <Line type="monotone" dataKey="price" stroke="#3b82f6" strokeWidth={isAggregatedChart ? 2 : 1.5}
                connectNulls
                dot={isAggregatedChart ? { r: 3, fill: '#3b82f6', strokeWidth: 0 } : (props) => <PriceDot {...props} maxPrice={maxPrice} minPrice={minPrice} />}
                activeDot={{ r: 6, fill: '#60a5fa', strokeWidth: 0 }} isAnimationActive={false} />
              {/* 월별 축약 모드에서 최근 50건 개별 거래 점 */}
              {isAggregatedChart && (
                <Line type="monotone" dataKey="recent_dot" stroke="none" strokeWidth={0}
                  dot={(props) => <RecentScatterDot {...props} maxPrice={maxPrice} minPrice={minPrice} />}
                  activeDot={{ r: 5, fill: '#93c5fd', strokeWidth: 0 }} isAnimationActive={false} />
              )}
              {/* 전세 시세 라인 (B-1) */}
              {rentMetrics?.jeonse_trend?.length > 0 && (
                <Line type="monotone" dataKey="jeonse" name="전세 중위가" stroke="#10b981" strokeWidth={1.5}
                  strokeDasharray="4 2" dot={{ r: 3, fill: '#10b981', strokeWidth: 0 }} connectNulls isAnimationActive={false} />
              )}
              {/* 예측 라인 */}
              {prediction?.pred_3m && prediction.confidence !== '불가' && (
                <Line type="linear" dataKey="pred" stroke="#f97316" strokeWidth={1.5} strokeDasharray="5 3"
                  dot={{ r: 4, fill: '#f97316', strokeWidth: 0 }} isAnimationActive={false} connectNulls />
              )}
              {/* 현재 기준선 */}
              <ReferenceLine x={todayStr} stroke="#4b5563" strokeDasharray="3 2" />
            </ComposedChart>
          </ResponsiveContainer>
        )}
        {prices.length > 0 && (
          <div className="flex items-center gap-x-3 gap-y-1 flex-wrap mt-3 text-xs text-gray-400 tabular-nums">
            <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
              <span className="w-2.5 h-2.5 rounded-full bg-red-500 flex-shrink-0" />
              전고점 {formatPrice(maxPrice)}
            </span>
            <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
              <span className="w-2.5 h-2.5 rounded-full bg-blue-400 flex-shrink-0" />
              최저가 {formatPrice(minPrice)}
            </span>
            {prediction?.pred_3m && prediction.confidence !== '불가' && (
              <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
                <span className="w-2.5 h-2.5 rounded-full bg-orange-500 flex-shrink-0" />
                예측 (점선)
              </span>
            )}
          </div>
        )}
      </div>

      {/* 층수 구간별 시세 (B-3) */}
      {floorStats && floorStats.total_count > 0 && (
        <div className="card space-y-4">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <div>
              <h2 className="text-sm font-semibold text-gray-200">층수 구간별 시세</h2>
              <p className="text-xs text-gray-400 mt-0.5">
                선택 기간·평형 거래 {floorStats.total_count}건 기준 · 저/중/고층 및 상위 20% 로얄층
              </p>
            </div>
            {floorStats.floor_premium_pct != null && (
              <span className={`px-2 py-0.5 text-xs rounded border font-medium tabular-nums ${
                floorStats.floor_premium_pct >= 0
                  ? 'bg-orange-900/30 border-orange-700 text-orange-300'
                  : 'bg-blue-900/30 border-blue-700 text-blue-300'
              }`}>
                고층 프리미엄 {floorStats.floor_premium_pct >= 0 ? '+' : ''}{floorStats.floor_premium_pct}%
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
            {floorStats.tiers.map(t => {
              const maxMed = Math.max(...floorStats.tiers.map(x => x.median_price || 0), 1)
              const barPct = t.median_price ? Math.round((t.median_price / maxMed) * 100) : 0
              return (
                <div key={t.key} className="rounded-lg p-3 bg-gray-800/50 space-y-1.5">
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-xs font-medium text-gray-200 truncate">{t.label}</span>
                    <span className="text-xs text-gray-400 flex-shrink-0 tabular-nums">{t.count}건</span>
                  </div>
                  {t.insufficient ? (
                    <p className="text-xs text-gray-400 py-2">표본 부족 ({t.count}건)</p>
                  ) : (
                    <>
                      <p className="text-base font-bold text-blue-400 tabular-nums">{formatPrice(t.median_price)}</p>
                      <div className="h-1.5 bg-gray-900 rounded-full overflow-hidden">
                        <div className="h-full bg-blue-500 rounded-full" style={{ width: `${barPct}%` }} />
                      </div>
                      <p className="text-xs text-gray-400 tabular-nums">
                        평균 {formatPrice(t.avg_price)} · 최저 {formatPrice(t.min_price)}
                      </p>
                    </>
                  )}
                </div>
              )
            })}
          </div>

          {/* 같은 층 최근 5건 */}
          {uniqueFloors.length > 0 && (
            <div className="pt-3 border-t border-gray-800 space-y-2">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="text-xs font-medium text-gray-300">같은 층 최근 거래 5건 조회</span>
                <select
                  value={selectedFloor}
                  onChange={e => setSelectedFloor(e.target.value)}
                  className="min-h-[44px] sm:min-h-0 px-2.5 py-2 sm:py-1 bg-gray-800 border border-gray-700 rounded-lg text-xs text-gray-200 focus:outline-none focus:border-blue-500"
                >
                  <option value="">층 선택...</option>
                  {uniqueFloors.map(fl => (
                    <option key={fl} value={fl}>{fl}층</option>
                  ))}
                </select>
              </div>
              {selectedFloor && (
                sameFloorRecent.length === 0 ? (
                  <p className="text-xs text-gray-400">선택한 {selectedFloor}층 거래가 없습니다.</p>
                ) : (
                  <div className="overflow-x-auto h-scroll-hint">
                    <table className="w-full text-xs tabular-nums">
                      <thead>
                        <tr className="text-gray-400 border-b border-gray-800">
                          <th className="text-left pb-1.5">거래일</th>
                          <th className="text-right pb-1.5">층</th>
                          <th className="text-right pb-1.5">면적</th>
                          <th className="text-right pb-1.5">거래금액</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-800/50">
                        {sameFloorRecent.map((tx, i) => (
                          <tr key={i}>
                            <td className="py-1.5 text-gray-300">{tx.deal_date}</td>
                            <td className="py-1.5 text-right text-gray-200">{tx.floor}층</td>
                            <td className="py-1.5 text-right text-gray-300">{tx.area != null ? `${tx.area.toFixed(1)}㎡` : '-'}</td>
                            <td className="py-1.5 text-right font-semibold text-blue-400">{formatPrice(tx.price)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              )}
            </div>
          )}
        </div>
      )}

      {/* 예측 섹션 */}
      {selectedUnitTypeId && (
        <PredictionSection prediction={prediction} predRunning={predRunning} onRun={handleRunPrediction} currentPrice={summary?.recent_price} />
      )}

      {/* 종합 점수 카드 */}
      {score && (
        <ScoreCard score={score} onReload={handleLoadScore} loading={scoreLoading} />
      )}

      {/* 실거래 테이블 */}
      <div className="card">
        <div className="flex items-center justify-between gap-2 flex-wrap mb-4">
          <h2 className="text-sm font-semibold text-gray-200">
            실거래 목록
            {summary?.deal_count > 0 && (
              <span className="ml-2 text-xs text-gray-400 font-normal tabular-nums">총 {summary.deal_count}건</span>
            )}
          </h2>
          {totalPages > 1 && <Pagination page={page} totalPages={totalPages} onChange={setPage} />}
        </div>
        {pageItems.length === 0 ? (
          <p className="text-sm text-gray-400 py-6 text-center">거래 데이터가 없습니다.</p>
        ) : (
          <div className="overflow-x-auto h-scroll-hint">
            <table className="w-full text-sm tabular-nums">
              <thead>
                <tr className="text-xs text-gray-400 border-b border-gray-800">
                  <th className="text-left pb-2 font-medium">거래일</th>
                  <th className="text-right pb-2 font-medium">층</th>
                  <th className="text-right pb-2 font-medium">전용면적</th>
                  <th className="text-right pb-2 font-medium">거래금액</th>
                  <th className="text-right pb-2 font-medium">직전3M 대비</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {pageItems.map((tx, i) => (
                  <tr key={i} className="hover:bg-gray-800/30 transition-colors">
                    <td className="py-2 text-gray-300 whitespace-nowrap">
                      <span>{tx.deal_date ?? '-'}</span>
                      {tx.deal_type === '직거래' && (
                        <span className="ml-1.5 px-1.5 py-0.5 text-xs rounded bg-yellow-900/40 border border-yellow-700/60 text-yellow-300">
                          직거래
                        </span>
                      )}
                    </td>
                    <td className="py-2 text-right text-gray-300 whitespace-nowrap">{tx.floor != null ? `${tx.floor}층` : '-'}</td>
                    <td className="py-2 text-right text-gray-300 whitespace-nowrap">{tx.area != null ? `${tx.area.toFixed(1)}㎡` : '-'}</td>
                    <td className="py-2 text-right font-semibold text-blue-400 whitespace-nowrap">{formatPrice(tx.price)}</td>
                    <td className="py-2 text-right text-xs whitespace-nowrap">
                      {tx.discount_pct != null ? (
                        <span className={
                          tx.discount_pct >= 5 ? 'text-red-400 font-semibold' :
                          tx.discount_pct >= 2 ? 'text-emerald-400' :
                          tx.discount_pct <= -5 ? 'text-purple-300 font-semibold' : 'text-gray-400'
                        }>
                          {tx.discount_pct >= 5 ? '🔥 ' : ''}
                          {tx.discount_pct > 0 ? `-${tx.discount_pct}%` : `+${Math.abs(tx.discount_pct)}%`}
                        </span>
                      ) : (
                        <span className="text-gray-400">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {totalPages > 1 && (
          <div className="mt-4 flex justify-center">
            <Pagination page={page} totalPages={totalPages} onChange={setPage} />
          </div>
        )}
      </div>

      {/* 실거주 체크카드 + 통학/출퇴근/생활권 메모 (B-4) */}
      <LivingCheckCard
        complexId={complex.id}
        complexName={complex.name}
        complexProfile={complexProfile}
      />

      {/* 관련 뉴스 */}
      <div className="card">
        <h2 className="text-sm font-semibold text-gray-300 mb-3">관련 뉴스</h2>
        <RelatedNews complexId={complexId} />
      </div>
      </div>
    </div>
  )
}

// ─── 라우트 페이지 (URL 직접 접근용) ─────────────────────────────────────────

export default function ComplexDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  return <ComplexDetailContent complexId={id} onClose={() => navigate(-1)} />
}

// ─── 서브 컴포넌트 ────────────────────────────────────────────────────────────

function InfoItem({ label, value }) {
  return (
    <div>
      <p className="text-xs text-gray-400 mb-0.5">{label}</p>
      <p className="text-sm font-medium text-gray-100">{value}</p>
    </div>
  )
}

function SummaryCard({ label, value, sub, valueColor = 'text-blue-400' }) {
  return (
    <div className="card">
      <p className="text-xs text-gray-400 mb-1">{label}</p>
      <p className={`text-lg font-bold tabular-nums ${valueColor}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{sub}</p>}
    </div>
  )
}

// ─── 현재 등록 매물 · 호가 변동 (작업 5) ─────────────────────────────────────
const LISTING_STATUS_STYLE = {
  신규: 'bg-blue-900/40 border-blue-700 text-blue-300',
  하락: 'bg-emerald-900/40 border-emerald-700 text-emerald-300',
  상승: 'bg-orange-900/40 border-orange-700 text-orange-300',
  유지: 'bg-gray-800 border-gray-700 text-gray-300',
  삭제: 'bg-gray-800 border-gray-700 text-gray-300',
}

function formatSigned(manwon) {
  if (manwon == null) return '-'
  return `${manwon > 0 ? '+' : ''}${manwon.toLocaleString()}만`
}

function medianOf(values) {
  if (!values.length) return null
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  return sorted.length % 2 === 0
    ? Math.round((sorted[mid - 1] + sorted[mid]) / 2)
    : sorted[mid]
}

function ListingBadges({ item }) {
  return (
    <span className="inline-flex items-center gap-1 flex-wrap">
      {item.is_bargain && (
        <span className="px-1.5 py-0.5 text-xs rounded border bg-red-900/40 border-red-700 text-red-300 font-semibold whitespace-nowrap">
          🔥 급매
        </span>
      )}
      {item.status && (
        <span
          className={`px-1.5 py-0.5 text-xs rounded border whitespace-nowrap ${
            LISTING_STATUS_STYLE[item.status] || 'bg-gray-800 border-gray-700 text-gray-300'
          }`}
        >
          {item.status === '삭제' ? '내림' : item.status}
        </span>
      )}
    </span>
  )
}

/** 현재 등록 매물(호가) · 실거래 대비 분석 의견 — 수집 실패면 '매물 정보 없음'만 띄운다(추정 금지). */
function ListingBoard({ complex }) {
  const [state, setState] = useState({ loading: true, error: false, available: false, block: null, reason: null })
  const [bargainOnly, setBargainOnly] = useState(false)
  const [groupSameUnit, setGroupSameUnit] = useState(true)
  const [sortBy, setSortBy] = useState('price') // 'price' | 'gap'

  useEffect(() => {
    let alive = true
    setState({ loading: true, error: false, available: false, block: null, reason: null })
    getComplexListings(complex.id, complex.dong_code)
      .then(res => {
        if (alive) setState({ loading: false, error: false, ...res })
      })
      .catch(() => {
        if (alive) setState({ loading: false, error: true, available: false, block: null, reason: null })
      })
    return () => { alive = false }
  }, [complex.id, complex.dong_code])

  if (state.loading) {
    return (
      <div className="card flex items-center gap-2 text-xs text-gray-300">
        <Spinner size="sm" /> 등록 매물(호가) 불러오는 중...
      </div>
    )
  }

  if (state.error) {
    return (
      <div className="card space-y-1">
        <h2 className="text-sm font-semibold text-gray-200">현재 등록 매물 · 호가 변동</h2>
        <p className="text-xs text-red-300">매물 정보를 불러오지 못했습니다. 잠시 후 새로고침해 주세요.</p>
      </div>
    )
  }

  const block = state.block
  if (!state.available || !block) {
    return (
      <div className="card space-y-1">
        <h2 className="text-sm font-semibold text-gray-200">현재 등록 매물 · 호가 변동</h2>
        <p className="text-xs text-gray-400">매물 정보 없음 — 매일 07:00 수집(현재 수집 실패/미지원)</p>
        {state.reason && (
          <p className="text-xs text-gray-400" title={state.reason}>
            사유: {String(state.reason).split(';')[0]}{String(state.reason).includes(';') ? ' 외' : ''}
          </p>
        )}
      </div>
    )
  }

  const all = block.listings || []
  const active = all.filter(l => l.status !== '삭제')
  const groupedAll = (() => {
    if (!groupSameUnit) return all
    const map = new Map()
    for (const item of all) {
      const unitKey = item.dong || item.floor != null || item.floor_label
        ? `${item.status === '삭제' ? 'del' : 'act'}:${item.dong || ''}:${item.floor ?? item.floor_label ?? ''}:${Number(item.area || 0).toFixed(0)}:${item.asking_price || 0}`
        : `id:${item.listing_id}`
      const existing = map.get(unitKey)
      if (!existing) {
        map.set(unitKey, { ...item, _grouped_count: 1 })
      } else {
        existing._grouped_count += 1
        existing.realtor_count = Math.max(existing.realtor_count || 0, item.realtor_count || 0, existing._grouped_count)
        if ((item.confirmed_date || '') > (existing.confirmed_date || '')) {
          existing.confirmed_date = item.confirmed_date
        }
        if (item.is_bargain) existing.is_bargain = true
      }
    }
    return [...map.values()]
  })()
  const visible = bargainOnly ? groupedAll.filter(l => l.is_bargain) : groupedAll
  const sorted = [...visible].sort((a, b) => {
    const delDiff = (a.status === '삭제' ? 1 : 0) - (b.status === '삭제' ? 1 : 0)
    if (delDiff !== 0) return delDiff
    if (sortBy === 'gap') {
      return (a.gap_pct ?? 999) - (b.gap_pct ?? 999) || (a.asking_price || 0) - (b.asking_price || 0)
    }
    return (a.asking_price || 0) - (b.asking_price || 0)
  })
  const prices = active.map(l => l.asking_price).filter(v => v != null)
  const askMin = prices.length ? Math.min(...prices) : null
  const askMedian = medianOf(prices)
  const txMedian = block.tx_median_3m ?? null
  const txCount = block.tx_median_3m_count ?? 0
  const askGap = askMin != null && txMedian ? Math.round(((askMin - txMedian) / txMedian) * 1000) / 10 : null
  const sourceLabel = listingSourceLabel(block.source, { collectedAt: block.collected_at, refDate: block.as_of })

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-2 flex-wrap">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h2 className="text-sm font-semibold text-gray-200">현재 등록 매물 · 호가 변동</h2>
            {block.stale && (
              <span
                className="px-2 py-0.5 text-xs rounded border bg-yellow-900/30 border-yellow-700/70 text-yellow-300"
                title={block.stale_reason || '최신 수집 실패로 이전 데이터를 유지 중입니다.'}
              >
                ⚠️ 오래된 호가 데이터 ({block.as_of || '-'})
              </span>
            )}
          </div>
          <p className="text-xs text-gray-400 mt-0.5">
            전용 {block.unit_area ?? 84}㎡ 매매 매물 · 중개사 등록 호가 기준
          </p>
        </div>
        <div className="flex items-center gap-1.5 flex-wrap">
          <button
            type="button"
            onClick={() => setSortBy(s => (s === 'price' ? 'gap' : 'price'))}
            className="min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-2.5 sm:py-1 text-xs rounded-lg border bg-gray-800 border-gray-700 text-gray-200 hover:border-blue-500 transition-colors"
          >
            {sortBy === 'price' ? '정렬: 호가순' : '정렬: 갭순'}
          </button>
          <button
            type="button"
            onClick={() => setGroupSameUnit(v => !v)}
            className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-2.5 sm:py-1 text-xs rounded-lg border transition-colors ${
              groupSameUnit
                ? 'bg-blue-900/30 border-blue-700 text-blue-200'
                : 'bg-gray-900 border-gray-700 text-gray-300 hover:text-white'
            }`}
          >
            동일 호실 묶기
          </button>
          <button
            type="button"
            onClick={() => setBargainOnly(v => !v)}
            className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-2.5 sm:py-1 text-xs rounded-lg border transition-colors ${
              bargainOnly
                ? 'bg-red-900/40 border-red-700 text-red-200'
                : 'bg-gray-900 border-gray-700 text-gray-300 hover:text-white'
            }`}
          >
            🔥 급매만
          </button>
        </div>
      </div>

      {block.stale && block.stale_reason && (
        <p className="text-xs text-yellow-300 bg-yellow-950/30 rounded-lg px-3 py-2">
          ⚠️ 오래된 호가 데이터 표시 중 — {block.stale_reason}
        </p>
      )}

      {/* 4스탯 */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
        <div className="rounded-lg p-3 bg-gray-800/50">
          <p className="text-xs text-gray-400">매물 수</p>
          <p className="text-base font-bold text-gray-100 tabular-nums">{active.length}건</p>
          {block.as_of && <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{block.as_of} 기준</p>}
        </div>
        <div className="rounded-lg p-3 bg-gray-800/50">
          <p className="text-xs text-gray-400">최저 호가</p>
          <p className="text-base font-bold text-blue-400 tabular-nums whitespace-nowrap">{formatPrice(askMin)}</p>
          <p className="text-xs text-gray-400 mt-0.5">중개사 등록 호가</p>
        </div>
        <div className="rounded-lg p-3 bg-gray-800/50">
          <p className="text-xs text-gray-400">호가 중위</p>
          <p className="text-base font-bold text-gray-100 tabular-nums whitespace-nowrap">{formatPrice(askMedian)}</p>
          <p className="text-xs text-gray-400 mt-0.5 tabular-nums">표본 {prices.length}건</p>
        </div>
        <div className="rounded-lg p-3 bg-gray-800/50">
          <p className="text-xs text-gray-400">실거래 3개월 중위</p>
          <p className="text-base font-bold text-emerald-400 tabular-nums whitespace-nowrap">
            {txMedian != null ? formatPrice(txMedian) : '표본 부족'}
          </p>
          <p className="text-xs text-gray-400 mt-0.5 tabular-nums">
            {askGap != null ? `최저 호가 갭 ${askGap > 0 ? '+' : ''}${askGap}%` : `표본 ${txCount}건(3건 미만)`}
          </p>
        </div>
      </div>

      {/* 호가 vs 실거래 분석 의견 */}
      <div className="rounded-lg px-3.5 py-3 bg-indigo-950/35 space-y-1">
        <p className="text-xs font-semibold text-indigo-300">호가 vs 실거래 분석 의견</p>
        <p className="text-xs text-gray-100 leading-relaxed">{block.complex_opinion || '의견 없음'}</p>
        <p className="text-xs text-gray-400 tabular-nums">
          표본 {txCount}건 · {sourceLabel}
          {block.collected_at ? ` · 수집 ${block.collected_at}` : ''}
        </p>
        <DataSourceNote dataset="listing" asOf={block.as_of} />
      </div>

      {all.length === 0 ? (
        <p className="text-xs text-gray-400 py-4 text-center">조건에 맞는 등록 매물이 없습니다.</p>
      ) : (
        <>
          {/* 데스크톱 표 */}
          <div className="hidden sm:block overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left pb-2 font-medium w-16">동</th>
                  <th className="text-right pb-2 font-medium w-16">층</th>
                  <th className="text-right pb-2 font-medium w-16">전용</th>
                  <th className="text-right pb-2 font-medium w-24">호가</th>
                  <th className="text-right pb-2 font-medium w-28">전일 대비</th>
                  <th className="text-right pb-2 font-medium w-24">실거래 중위 대비</th>
                  <th className="text-right pb-2 font-medium w-24">확인일</th>
                  <th className="text-left pb-2 pl-2 font-medium">비고</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {sorted.map(item => (
                  <tr
                    key={item.listing_id}
                    className={item.status === '삭제' ? 'text-gray-400 opacity-75' : 'hover:bg-gray-800/30 transition-colors'}
                    title={item.summary_opinion || undefined}
                  >
                    <td className="py-2 whitespace-nowrap">{item.dong ? `${item.dong}동` : '-'}</td>
                    <td className="py-2 text-right whitespace-nowrap">
                      {listingFloorText(item)}
                      {item.total_floor ? <span className="text-gray-400">/{item.total_floor}</span> : null}
                    </td>
                    <td className="py-2 text-right text-gray-300 whitespace-nowrap">
                      {item.area != null ? `${Number(item.area).toFixed(1)}㎡` : '-'}
                    </td>
                    <td className="py-2 text-right font-semibold text-blue-400 whitespace-nowrap">{formatPrice(item.asking_price)}</td>
                    <td className="py-2 text-right whitespace-nowrap">
                      {item.change_amount != null ? (
                        <span className={item.change_amount < 0 ? 'text-emerald-400' : item.change_amount > 0 ? 'text-orange-400' : 'text-gray-400'}>
                          {formatSigned(item.change_amount)}
                          {item.change_pct != null ? ` (${item.change_pct > 0 ? '+' : ''}${item.change_pct}%)` : ''}
                        </span>
                      ) : (
                        <span className="text-gray-400">-</span>
                      )}
                    </td>
                    <td className="py-2 text-right whitespace-nowrap">
                      {item.gap_pct != null ? (
                        <span className={item.gap_pct <= 0 ? 'text-emerald-400 font-semibold' : 'text-gray-200'}>
                          {item.gap_pct > 0 ? '+' : ''}{item.gap_pct}%
                        </span>
                      ) : (
                        <span className="text-gray-400" title="실거래 3개월 표본 3건 미만">-</span>
                      )}
                    </td>
                    <td className="py-2 text-right text-gray-400 whitespace-nowrap">{item.confirmed_date || '-'}</td>
                    <td className="py-2 pl-2">
                      <span className="inline-flex items-center gap-1 flex-wrap">
                        <ListingBadges item={item} />
                        {(item.realtor_count || 0) > 1 && (
                          <span className="text-xs text-gray-400">중개사 {item.realtor_count}</span>
                        )}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* 모바일 2줄 카드형 (가로 스크롤 없음 · tabular-nums · 가격/갭 잘림 방지) */}
          <ul className="sm:hidden divide-y divide-gray-800/60">
            {sorted.map(item => (
              <li key={item.listing_id} className="py-3 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-xs font-medium min-w-0 truncate ${item.status === '삭제' ? 'text-gray-400 line-through' : 'text-gray-200'}`}>
                    {item.dong ? `${item.dong}동 ` : ''}{listingFloorText(item)}
                    <span className="text-gray-400"> · {item.area != null ? `${Number(item.area).toFixed(0)}㎡` : '-'}</span>
                    {(item.realtor_count || 0) > 1 && (
                      <span className="text-gray-400"> · 중개사 {item.realtor_count}</span>
                    )}
                  </span>
                  <div className="flex-shrink-0">
                    <ListingBadges item={item} />
                  </div>
                </div>
                <div className="flex items-baseline justify-between gap-2 tabular-nums">
                  <span className="text-sm font-bold text-blue-400 whitespace-nowrap flex-shrink-0">
                    {formatPrice(item.asking_price)}
                  </span>
                  <div className="flex items-center justify-end gap-1.5 flex-wrap text-xs text-right">
                    <span className={item.change_amount < 0 ? 'text-emerald-400' : item.change_amount > 0 ? 'text-orange-400' : 'text-gray-400'}>
                      {item.change_amount != null
                        ? `${formatSigned(item.change_amount)}${item.change_pct != null ? ` (${item.change_pct > 0 ? '+' : ''}${item.change_pct}%)` : ''}`
                        : '변동 없음'}
                    </span>
                    {item.gap_pct != null && (
                      <span className={`whitespace-nowrap font-medium ${item.gap_pct <= 0 ? 'text-emerald-400' : 'text-gray-300'}`}>
                        · 중위 {item.gap_pct > 0 ? '+' : ''}{item.gap_pct}%
                      </span>
                    )}
                  </div>
                </div>
                {item.status === '삭제' && (
                  <p className="text-xs text-gray-400">목록에서 내려감(계약 여부와 무관)</p>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

// ─── 전월세 호가 섹션 (작업 9-4) — 실거래 전세와 분리 ─────────────────────────
function RentListingBadge({ item, isMonthly }) {
  if (!item?.status) return null
  const isDepositCut = (item.change_amount ?? 0) < 0
  const isRentCut = isMonthly && (item.rent_change_amount ?? 0) < 0
  const label =
    item.status === '삭제'
      ? '내림'
      : item.status === '하락'
        ? isDepositCut
          ? '보증금 인하'
          : isRentCut
            ? '월세 인하'
            : '하락'
        : item.status
  return (
    <span
      className={`px-1.5 py-0.5 text-xs rounded border whitespace-nowrap ${
        LISTING_STATUS_STYLE[item.status] || 'bg-gray-800 border-gray-700 text-gray-300'
      }`}
    >
      {label}
    </span>
  )
}

function RentBoard({ complex, totalRentsMeta = 0 }) {
  const [state, setState] = useState({
    loading: true,
    error: false,
    available: false,
    block: null,
    indexEntry: null,
    reason: null,
    as_of: null,
  })
  const [tab, setTab] = useState('jeonse') // 'jeonse' | 'monthly'

  useEffect(() => {
    let alive = true
    setState({
      loading: true,
      error: false,
      available: false,
      block: null,
      indexEntry: null,
      reason: null,
      as_of: null,
    })
    getComplexRentListings(complex.id, complex.dong_code)
      .then(res => {
        if (alive) setState({ loading: false, error: false, ...res })
      })
      .catch(() => {
        if (alive) {
          setState({
            loading: false,
            error: true,
            available: false,
            block: null,
            indexEntry: null,
            reason: null,
            as_of: null,
          })
        }
      })
    return () => { alive = false }
  }, [complex.id, complex.dong_code])

  if (state.loading) {
    return (
      <div className="card flex items-center gap-2 text-xs text-gray-300">
        <Spinner size="sm" /> 전월세 호가 불러오는 중...
      </div>
    )
  }

  if (state.error) {
    return (
      <div className="card space-y-1">
        <h2 className="text-sm font-semibold text-gray-200">전월세 호가</h2>
        <p className="text-xs text-red-300">전월세 호가 정보를 불러오지 못했습니다. 잠시 후 새로고침해 주세요.</p>
      </div>
    )
  }

  const block = state.block
  if (!state.available || !block) {
    return (
      <div className="card space-y-1">
        <h2 className="text-sm font-semibold text-gray-200">전월세 호가</h2>
        <p className="text-xs text-gray-400">전월세 호가 없음 — 매일 07:05 수집(현재 수집 실패/미지원)</p>
        {totalRentsMeta === 0 && (
          <p className="text-xs text-gray-400">실거래 전세 데이터 없음(활용신청 대기) — 호가만 표시</p>
        )}
      </div>
    )
  }

  const isMonthly = tab === 'monthly'
  const jBlock = block.jeonse || null
  const mBlock = block.monthly || null
  const curBlock = isMonthly ? mBlock : jBlock
  const rawList = curBlock?.listings || []
  const sorted = [...rawList].sort((a, b) => {
    const delDiff = (a.status === '삭제' ? 1 : 0) - (b.status === '삭제' ? 1 : 0)
    if (delDiff !== 0) return delDiff
    return (a.deposit || 0) - (b.deposit || 0) || (a.monthly_rent || 0) - (b.monthly_rent || 0)
  })

  const asOf = curBlock?.as_of || block.as_of || state.as_of || '-'
  const jCount = jBlock?.count ?? 0
  const mCount = mBlock?.count ?? 0
  const idx = state.indexEntry || {}
  const ratioAsking = idx.jeonse_ratio_asking_pct ?? null
  const gapAsking = idx.gap_asking_manwon ?? null
  const saleMed = idx.rent_basis?.sale_median_asking ?? idx.median_asking ?? null
  const footnote = `표본 ${isMonthly ? mCount : jCount}건 · 호가 기준 · ${asOf}`

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-2 flex-wrap">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h2 className="text-sm font-semibold text-gray-200">전월세 호가</h2>
            {curBlock?.stale && (
              <span
                className="px-2 py-0.5 text-xs rounded border bg-yellow-900/30 border-yellow-700/70 text-yellow-300"
                title={curBlock.stale_reason || '최신 수집 실패로 이전 데이터를 유지 중입니다.'}
              >
                ⚠️ 오래된 호가 ({asOf})
              </span>
            )}
          </div>
          <p className="text-xs text-gray-400 mt-0.5">
            전용 {block.unit_area ?? 84}㎡ 중개사 등록 호가 기준 · 실거래 전세와 별도
          </p>
        </div>

        {/* 전세 / 월세 토글 (로컬 상태 · 모바일 44px 터치 타깃) */}
        <div className="inline-flex items-center gap-1 bg-gray-800/70 rounded-lg p-0.5">
          <button
            type="button"
            onClick={() => setTab('jeonse')}
            className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-3 sm:py-1 text-xs font-medium rounded-md transition-colors tabular-nums ${
              !isMonthly ? 'bg-blue-600 text-white' : 'text-gray-300 hover:text-white'
            }`}
          >
            전세 ({jCount})
          </button>
          <button
            type="button"
            onClick={() => setTab('monthly')}
            className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-3 sm:py-1 text-xs font-medium rounded-md transition-colors tabular-nums ${
              isMonthly ? 'bg-blue-600 text-white' : 'text-gray-300 hover:text-white'
            }`}
          >
            월세 ({mCount})
          </button>
        </div>
      </div>

      {totalRentsMeta === 0 && (
        <p className="text-xs text-gray-400">
          실거래 전세 데이터 없음(활용신청 대기) — 호가만 표시
        </p>
      )}

      {curBlock?.stale && curBlock?.stale_reason && (
        <p className="text-xs text-yellow-300 bg-yellow-950/30 rounded-lg px-3 py-2">
          ⚠️ 오래된 전월세 호가 표시 중 — {curBlock.stale_reason}
        </p>
      )}

      {/* 4스탯 */}
      {!isMonthly ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">전세 최저 보증금</p>
            <p className="text-base font-bold text-blue-400 tabular-nums whitespace-nowrap">
              {jBlock?.min_deposit != null ? formatPrice(jBlock.min_deposit) : '—'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{footnote}</p>
          </div>
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">전세 중위</p>
            <p className="text-base font-bold text-gray-100 tabular-nums whitespace-nowrap">
              {jBlock?.median_deposit != null ? formatPrice(jBlock.median_deposit) : '—'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{footnote}</p>
          </div>
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">전세가율(호가)</p>
            <p className="text-base font-bold text-emerald-400 tabular-nums whitespace-nowrap">
              {ratioAsking != null ? `${ratioAsking}%` : '표본 부족'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">
              {ratioAsking != null
                ? footnote
                : jCount < 3
                  ? `전세 표본 ${jCount}건(3건 미만) · 호가 기준`
                  : `매매 표본 ${idx.count ?? 0}건(3건 미만) · 호가 기준`}
            </p>
          </div>
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">갭(호가)</p>
            <p className="text-base font-bold text-orange-400 tabular-nums whitespace-nowrap">
              {gapAsking != null ? formatPrice(gapAsking) : '표본 부족'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">
              {gapAsking != null && saleMed != null
                ? `매매 중위 ${formatPrice(saleMed)} − 전세 중위 · 호가 기준`
                : `매매·전세 각 3건 이상 필요 · 호가 기준`}
            </p>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">최저 보증금</p>
            <p className="text-base font-bold text-blue-400 tabular-nums whitespace-nowrap">
              {mBlock?.min_deposit != null ? formatPrice(mBlock.min_deposit) : '—'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{footnote}</p>
          </div>
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">중위 보증금</p>
            <p className="text-base font-bold text-gray-100 tabular-nums whitespace-nowrap">
              {mBlock?.median_deposit != null ? formatPrice(mBlock.median_deposit) : '—'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{footnote}</p>
          </div>
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">최저 월세</p>
            <p className="text-base font-bold text-emerald-400 tabular-nums whitespace-nowrap">
              {mBlock?.min_monthly_rent != null ? `${mBlock.min_monthly_rent.toLocaleString()}만` : '—'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{footnote}</p>
          </div>
          <div className="rounded-lg p-3 bg-gray-800/50">
            <p className="text-xs text-gray-400">중위 월세</p>
            <p className="text-base font-bold text-orange-400 tabular-nums whitespace-nowrap">
              {mBlock?.median_monthly_rent != null ? `${mBlock.median_monthly_rent.toLocaleString()}만` : '—'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5 tabular-nums">{footnote}</p>
          </div>
        </div>
      )}

      {sorted.length === 0 ? (
        <p className="text-xs text-gray-400 py-4 text-center">
          현재 등록된 {isMonthly ? '월세' : '전세'} 호가가 없습니다.
        </p>
      ) : (
        <>
          {/* 데스크톱 표 */}
          <div className="hidden sm:block overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left pb-2 font-medium w-16">동</th>
                  <th className="text-right pb-2 font-medium w-16">층</th>
                  <th className="text-right pb-2 font-medium w-16">전용</th>
                  <th className="text-right pb-2 font-medium w-24">보증금</th>
                  {isMonthly && <th className="text-right pb-2 font-medium w-20">월세</th>}
                  <th className="text-right pb-2 font-medium w-28">전일 대비</th>
                  <th className="text-right pb-2 font-medium w-24">확인일</th>
                  <th className="text-left pb-2 pl-2 font-medium">배지</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {sorted.map(item => (
                  <tr
                    key={item.listing_id}
                    className={item.status === '삭제' ? 'text-gray-400 opacity-75' : 'hover:bg-gray-800/30 transition-colors'}
                  >
                    <td className="py-2 whitespace-nowrap">{item.dong ? `${item.dong}동` : '-'}</td>
                    <td className="py-2 text-right whitespace-nowrap">
                      {listingFloorText(item)}
                      {item.total_floor ? <span className="text-gray-400">/{item.total_floor}</span> : null}
                    </td>
                    <td className="py-2 text-right text-gray-300 whitespace-nowrap">
                      {item.area != null ? `${Number(item.area).toFixed(1)}㎡` : '-'}
                    </td>
                    <td className="py-2 text-right font-semibold text-blue-400 whitespace-nowrap">
                      {formatPrice(item.deposit)}
                    </td>
                    {isMonthly && (
                      <td className="py-2 text-right font-semibold text-emerald-400 whitespace-nowrap">
                        {item.monthly_rent != null ? `${item.monthly_rent.toLocaleString()}만` : '-'}
                      </td>
                    )}
                    <td className="py-2 text-right whitespace-nowrap">
                      {item.change_amount != null && item.change_amount !== 0 ? (
                        <span className={item.change_amount < 0 ? 'text-emerald-400' : 'text-orange-400'}>
                          {formatSigned(item.change_amount)}
                          {item.change_pct != null ? ` (${item.change_pct > 0 ? '+' : ''}${item.change_pct}%)` : ''}
                        </span>
                      ) : isMonthly && item.rent_change_amount != null && item.rent_change_amount !== 0 ? (
                        <span className={item.rent_change_amount < 0 ? 'text-emerald-400' : 'text-orange-400'}>
                          월세 {formatSigned(item.rent_change_amount)}
                        </span>
                      ) : (
                        <span className="text-gray-400">-</span>
                      )}
                    </td>
                    <td className="py-2 text-right text-gray-400 whitespace-nowrap">{item.confirmed_date || '-'}</td>
                    <td className="py-2 pl-2">
                      <span className="inline-flex items-center gap-1 flex-wrap">
                        <RentListingBadge item={item} isMonthly={isMonthly} />
                        {(item.realtor_count || 0) > 1 && (
                          <span className="text-xs text-gray-400">중개사 {item.realtor_count}</span>
                        )}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* 모바일 2줄 카드형 (가로 스크롤 없음 · 44px 터치 · tabular-nums) */}
          <ul className="sm:hidden divide-y divide-gray-800/60">
            {sorted.map(item => (
              <li key={item.listing_id} className="py-3 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-xs font-medium min-w-0 truncate ${item.status === '삭제' ? 'text-gray-400 line-through' : 'text-gray-200'}`}>
                    {item.dong ? `${item.dong}동 ` : ''}{listingFloorText(item)}
                    <span className="text-gray-400"> · {item.area != null ? `${Number(item.area).toFixed(0)}㎡` : '-'}</span>
                    {item.confirmed_date && (
                      <span className="text-gray-400"> · {item.confirmed_date.slice(5)}</span>
                    )}
                  </span>
                  <div className="flex-shrink-0">
                    <RentListingBadge item={item} isMonthly={isMonthly} />
                  </div>
                </div>
                <div className="flex items-baseline justify-between gap-2 tabular-nums">
                  <span className="text-sm font-bold text-blue-400 whitespace-nowrap flex-shrink-0">
                    {formatPrice(item.deposit)}
                    {isMonthly && (
                      <span className="text-emerald-400 font-semibold">
                        {' / '}{item.monthly_rent != null ? `${item.monthly_rent.toLocaleString()}만` : '-'}
                      </span>
                    )}
                  </span>
                  <div className="flex items-center justify-end gap-1.5 flex-wrap text-xs text-right">
                    {item.change_amount != null && item.change_amount !== 0 ? (
                      <span className={item.change_amount < 0 ? 'text-emerald-400' : 'text-orange-400'}>
                        {formatSigned(item.change_amount)}
                        {item.change_pct != null ? ` (${item.change_pct > 0 ? '+' : ''}${item.change_pct}%)` : ''}
                      </span>
                    ) : isMonthly && item.rent_change_amount != null && item.rent_change_amount !== 0 ? (
                      <span className={item.rent_change_amount < 0 ? 'text-emerald-400' : 'text-orange-400'}>
                        월세 {formatSigned(item.rent_change_amount)}
                      </span>
                    ) : (
                      <span className="text-gray-400">변동 없음</span>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

function PriceDot({ cx, cy, payload, maxPrice, minPrice }) {
  if (cx == null || cy == null || payload?.price == null) return null
  const isMax = payload.price === maxPrice
  const isMin = payload.price === minPrice
  return (
    <g>
      <circle cx={cx} cy={cy} r={10} fill="transparent" />
      {isMax ? (
        <circle cx={cx} cy={cy} r={5} fill="#ef4444" stroke="#1f2937" strokeWidth={1.5} />
      ) : isMin ? (
        <circle cx={cx} cy={cy} r={5} fill="#60a5fa" stroke="#1f2937" strokeWidth={1.5} />
      ) : (
        <circle cx={cx} cy={cy} r={2} fill="#374151" strokeWidth={0} />
      )}
    </g>
  )
}

function RecentScatterDot({ cx, cy, payload, maxPrice, minPrice }) {
  if (cx == null || cy == null || payload?.recent_dot == null) return null
  const v = payload.recent_dot
  const fill = v === maxPrice ? '#ef4444' : v === minPrice ? '#60a5fa' : '#93c5fd'
  return (
    <g>
      <circle cx={cx} cy={cy} r={10} fill="transparent" />
      <circle cx={cx} cy={cy} r={3} fill={fill} fillOpacity={0.85} stroke="#111827" strokeWidth={1} />
    </g>
  )
}

function PriceTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  const fmtMan = (v) =>
    v >= 10000
      ? `${Math.floor(v / 10000)}억 ${v % 10000 > 0 ? `${(v % 10000).toLocaleString()}만` : ''}`.trim()
      : `${v.toLocaleString()}만`

  if (d.is_monthly_agg) {
    return (
      <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs shadow-xl">
        <p className="text-gray-400 mb-1">{d.agg_month} 월별 집계 ({d.agg_count}건)</p>
        <p className="font-bold text-blue-400 text-sm">중위 {fmtMan(d.price)}</p>
        <p className="text-gray-400 mt-0.5">최저 {fmtMan(d.agg_min)} · 최고 {fmtMan(d.agg_max)}</p>
      </div>
    )
  }

  const val = d.price ?? d.recent_dot
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs shadow-xl">
      <p className="text-gray-400 mb-1">{d.deal_date}</p>
      {val != null && <p className="font-bold text-blue-400 text-sm">{fmtMan(val)}</p>}
      {d.jeonse != null && <p className="font-bold text-emerald-400 text-sm">전세 {fmtMan(d.jeonse)}</p>}
      {d.pred != null && <p className="font-bold text-orange-400 text-sm">예측 {fmtMan(d.pred)}</p>}
      {d.area != null && <p className="text-gray-500 mt-0.5">{Number(d.area).toFixed(1)}㎡</p>}
      {d.floor != null && <p className="text-gray-500">{d.floor}층</p>}
    </div>
  )
}

function Pagination({ page, totalPages, onChange }) {
  return (
    <div className="flex items-center gap-1 flex-wrap">
      <button className="min-w-[44px] min-h-[44px] sm:min-w-[28px] sm:min-h-[28px] px-2 py-1 text-xs text-gray-300 hover:text-white disabled:opacity-30" disabled={page === 1} onClick={() => onChange(page - 1)} aria-label="이전 페이지">‹</button>
      {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => i + 1).map(p => (
        <button
          key={p}
          className={`min-w-[44px] min-h-[44px] sm:min-w-[28px] sm:min-h-[28px] text-xs rounded-md transition-colors tabular-nums ${p === page ? 'bg-blue-600 text-white' : 'text-gray-300 hover:bg-gray-800 hover:text-white'}`}
          onClick={() => onChange(p)}
        >
          {p}
        </button>
      ))}
      {totalPages > 7 && page < totalPages && (
        <>
          <span className="text-gray-400 text-xs">…</span>
          <button className="min-w-[44px] min-h-[44px] sm:min-w-[28px] sm:min-h-[28px] text-xs text-gray-300 hover:bg-gray-800 rounded-md tabular-nums" onClick={() => onChange(totalPages)}>{totalPages}</button>
        </>
      )}
      <button className="min-w-[44px] min-h-[44px] sm:min-w-[28px] sm:min-h-[28px] px-2 py-1 text-xs text-gray-300 hover:text-white disabled:opacity-30" disabled={page === totalPages} onClick={() => onChange(page + 1)} aria-label="다음 페이지">›</button>
    </div>
  )
}

function Spinner({ size = 'md' }) {
  const cls = { sm: 'w-4 h-4', md: 'w-5 h-5', lg: 'w-8 h-8' }[size]
  return (
    <svg className={`${cls} animate-spin text-blue-500`} fill="none" viewBox="0 0 24 24">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
    </svg>
  )
}

function PredictionSection({ prediction, predRunning, onRun, currentPrice }) {
  if (!prediction) return null

  if (prediction.confidence === '불가') {
    return (
      <div className="card border-dashed border-gray-700">
        <p className="text-sm text-gray-500">
          📊 {prediction.reason || '예측 불가'}
        </p>
      </div>
    )
  }

  if (prediction.confidence === '미실행') {
    return (
      <div className="card border-dashed border-gray-700 flex items-center justify-between gap-4">
        <p className="text-sm text-gray-500">아직 예측이 실행되지 않았습니다.</p>
        <button
          onClick={onRun}
          disabled={predRunning}
          className="flex-shrink-0 px-3 py-1.5 text-xs rounded-lg bg-orange-600/20 border border-orange-700 text-orange-400 hover:bg-orange-600/40 disabled:opacity-40 transition-colors"
        >
          {predRunning ? '예측 중...' : '📈 예측 실행'}
        </button>
      </div>
    )
  }

  const fmt = (v) => {
    if (!v) return '-'
    return v >= 10000 ? `${Math.floor(v / 10000)}억 ${(v % 10000).toLocaleString()}만` : `${v.toLocaleString()}만`
  }
  const pct = (v) => {
    if (!v || !currentPrice) return null
    return ((v - currentPrice) / currentPrice * 100).toFixed(1)
  }

  const CONF_STARS = { 높음: '⭐⭐⭐', 보통: '⭐⭐', 낮음: '⭐' }
  // 표본 건수·기간(P2) — reason 문구("... (128건 · 36개월 기준)")에서 뽑아 별도로 보여 준다.
  const sample = (() => {
    const m = String(prediction.reason || '').match(/(\d[\d,]*)\s*건(?:\s*[·,]?\s*(\d+)\s*개월)?/)
    if (!m) return null
    return { tx: Number(m[1].replace(/,/g, '')), months: m[2] ? Number(m[2]) : null }
  })()
  const sampleLabel = sample
    ? `표본 ${sample.tx.toLocaleString()}건${sample.months ? ` · ${sample.months}개월` : ''}`
    : null
  const targetLabel = prediction.pred_target_date
    ? prediction.pred_target_date.slice(0, 7).replace('-', '년 ') + '월'
    : '목표'

  const p12pct = pct(prediction.pred_12m)

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold text-gray-300">AI 가격 예측</h2>
          <p className="text-xs text-gray-600 mt-0.5" title={prediction.reason || undefined}>
            Prophet 시계열 모델 · 신뢰도 {CONF_STARS[prediction.confidence] || ''}
            {sampleLabel && ` · ${sampleLabel}`}
            {prediction.created_at && ` · ${prediction.created_at.slice(0, 10)} 기준`}
          </p>
        </div>
        <button
          onClick={onRun}
          disabled={predRunning}
          className="flex-shrink-0 px-2.5 py-1 text-xs rounded-lg border border-gray-700 text-gray-500 hover:border-orange-600 hover:text-orange-400 disabled:opacity-40 transition-colors"
        >
          {predRunning ? '재실행 중...' : '재실행'}
        </button>
      </div>

      {/* 하이라이트 카드 (2027-03) */}
      {prediction.pred_target && (
        <div className="rounded-lg bg-orange-900/20 border border-orange-800/50 px-4 py-3 flex items-center justify-between gap-4">
          <div>
            <p className="text-xs text-orange-400/70 mb-0.5">{targetLabel} 예측가</p>
            <p className="text-xl font-bold text-orange-300">{fmt(prediction.pred_target)}</p>
            {pct(prediction.pred_target) && (
              <p className={`text-xs mt-0.5 ${parseFloat(pct(prediction.pred_target)) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                현재 대비 {parseFloat(pct(prediction.pred_target)) >= 0 ? '+' : ''}{pct(prediction.pred_target)}%
              </p>
            )}
          </div>
          <div className="text-right">
            <p className="text-xs text-gray-600 mb-1">신뢰도</p>
            <p className="text-lg">{CONF_STARS[prediction.confidence] || '?'}</p>
          </div>
        </div>
      )}

      {/* 3개월 / 6개월 / 12개월 */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 sm:gap-3">
        {
          [
            { label: '3개월 후', mid: prediction.pred_3m, low: prediction.pred_3m_low, high: prediction.pred_3m_high },
            { label: '6개월 후', mid: prediction.pred_6m, low: prediction.pred_6m_low, high: prediction.pred_6m_high },
            { label: '12개월 후', mid: prediction.pred_12m, low: prediction.pred_12m_low, high: prediction.pred_12m_high },
          ].map(({ label, mid, low, high }) => {
            const p = pct(mid)
            return (
              <div key={label} className="rounded-lg py-2.5 px-3 bg-gray-800/50 tabular-nums">
                <p className="text-xs text-gray-400 mb-1">{label}</p>
                <p className="text-sm font-bold text-orange-400">{fmt(mid)}</p>
                {p && (
                  <p className={`text-xs ${parseFloat(p) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {parseFloat(p) >= 0 ? '+' : ''}{p}%
                  </p>
                )}
                {low && high && (
                  <p className="text-xs text-gray-400 mt-1">
                    {fmt(low)} ~ {fmt(high)}
                  </p>
                )}
              </div>
            )
          })
        }
      </div>

      {/* 산출 방식·오차 범위·면책 상시 표시(P1) — 예측 수치를 확정 시세로 오해하지 않도록. */}
      <p className="text-xs text-gray-500 leading-relaxed mt-3 pt-3 border-t border-gray-800">
        산출: Prophet 시계열(최근 36개월 실거래, {sampleLabel || '표본 12건+ 단지만'}) · 위 <span className="text-gray-400">상·하한</span>은
        신뢰구간으로 실제 거래가가 벗어날 수 있습니다. 예측은 과거 패턴의 연장이며 투자 권유가 아닙니다 —
        정책·금리·공급 변화로 오차가 커질 수 있습니다.
      </p>
    </div>
  )
}

// ─── 종합 점수 카드 ──────────────────────────────────────────────────────────────

function ScoreGaugeLarge({ score }) {
  const r = 44
  const circ = 2 * Math.PI * r
  const fill = circ * Math.min(1, score / 100)
  const color = score >= 80 ? '#22c55e' : score >= 60 ? '#eab308' : '#6b7280'
  return (
    <svg width={108} height={108} viewBox="0 0 108 108" className="flex-shrink-0">
      <circle cx={54} cy={54} r={r} fill="none" stroke="#1f2937" strokeWidth={9} />
      <circle
        cx={54} cy={54} r={r} fill="none" stroke={color} strokeWidth={9}
        strokeDasharray={`${fill} ${circ - fill}`}
        strokeLinecap="round"
        transform="rotate(-90 54 54)"
      />
      <text x={54} y={48} textAnchor="middle" fill={color} fontSize={26} fontWeight="700">{Math.round(score)}</text>
      <text x={54} y={66} textAnchor="middle" fill="#6b7280" fontSize={11}>/ 100</text>
    </svg>
  )
}

function ScoreCard({ score, onReload, loading }) {
  const verdictIcon = score.total >= 80 ? '✅' : score.total >= 60 ? '🟡' : '⏳'
  const verdictColor =
    score.total >= 80 ? 'text-green-400 border-green-800/50 bg-green-900/20' :
    score.total >= 60 ? 'text-yellow-400 border-yellow-800/50 bg-yellow-900/20' :
    'text-gray-400 border-gray-700 bg-gray-800/40'

  const radarData = [
    { axis: '가격예측', value: score.prediction_score / 35 * 100, max: 35 },
    { axis: '호재뉴스', value: score.news_score / 20 * 100, max: 20 },
    { axis: '저평가도', value: score.peak_score / 25 * 100, max: 25 },
    { axis: '예산적합', value: score.budget_score / 20 * 100, max: 20 },
  ]

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold text-gray-300">종합 투자 점수</h2>
          <p className="text-xs text-gray-600 mt-0.5">룰베이스 스코어링 100점 만점</p>
        </div>
        <button
          onClick={onReload}
          disabled={loading}
          className="flex-shrink-0 px-2.5 py-1 text-xs rounded-lg border border-gray-700 text-gray-500 hover:border-blue-600 hover:text-blue-400 disabled:opacity-40 transition-colors"
        >
          {loading ? '계산 중...' : '재계산'}
        </button>
      </div>

      {/* 점수 + 레이더 */}
      <div className="flex flex-col sm:flex-row items-center gap-5 sm:gap-6">
        <div className="flex flex-col items-center gap-2">
          <ScoreGaugeLarge score={score.total} />
          <span className={`px-3 py-1 text-xs rounded-full font-medium border ${verdictColor}`}>
            {verdictIcon} {score.verdict}
          </span>
        </div>

        <div className="w-full sm:flex-1 min-w-[200px]">
          <ResponsiveContainer width="100%" height={180}>
            <RadarChart data={radarData} outerRadius={62}>
              <PolarGrid stroke="#374151" />
              <PolarAngleAxis dataKey="axis" tick={{ fill: '#9ca3af', fontSize: 11 }} />
              <Radar
                dataKey="value"
                stroke="#3b82f6"
                fill="#3b82f6"
                fillOpacity={0.25}
                strokeWidth={1.5}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>

        {/* 항목별 점수 */}
        <div className="w-full sm:w-auto space-y-2 sm:min-w-[140px]">
          {[
            { label: '가격 예측', value: score.prediction_score, max: 35 },
            { label: '호재 뉴스', value: score.news_score, max: 20 },
            { label: '저평가도', value: score.peak_score, max: 25 },
            { label: '예산 적합', value: score.budget_score, max: 20 },
          ].map(({ label, value, max }) => (
            <div key={label}>
              <div className="flex justify-between text-xs text-gray-500 mb-0.5">
                <span>{label}</span>
                <span className="text-gray-300 font-medium">{value} / {max}</span>
              </div>
              <div className="h-1 bg-gray-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-blue-500 rounded-full"
                  style={{ width: `${max > 0 ? value / max * 100 : 0}%` }}
                />
              </div>
            </div>
          ))}
          {score.confidence_factor < 1 && (
            <p className="text-xs text-yellow-500 mt-1">※ 신뢰도 보정 ×{score.confidence_factor}</p>
          )}
        </div>
      </div>

      {/* 긍정 / 주의 요인 */}
      {(score.positives.length > 0 || score.negatives.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {score.positives.length > 0 && (
            <div className="rounded-lg bg-green-900/10 border border-green-800/30 p-3">
              <p className="text-xs font-medium text-green-400 mb-2">👍 긍정 요인</p>
              <ul className="space-y-1">
                {score.positives.map((t, i) => (
                  <li key={i} className="text-xs text-gray-300 flex gap-1.5">
                    <span className="text-green-500 flex-shrink-0">•</span>{t}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {score.negatives.length > 0 && (
            <div className="rounded-lg bg-yellow-900/10 border border-yellow-800/30 p-3">
              <p className="text-xs font-medium text-yellow-400 mb-2">⚠️ 주의 요인</p>
              <ul className="space-y-1">
                {score.negatives.map((t, i) => (
                  <li key={i} className="text-xs text-gray-300 flex gap-1.5">
                    <span className="text-yellow-500 flex-shrink-0">•</span>{t}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
