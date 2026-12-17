import { useState, useEffect, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, IS_STATIC_MODE } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import ComplexDetailModal from '../components/ComplexDetailModal'
import { formatPrice, getProfileMaxBudget, getRegionRule, NEWS_HIGHLIGHT_MIN_IMPACT, REGION_RULE_LIST } from '../constants/regionRules'
import { SAVED_FILTER_KEY } from './Explorer'
import { getListingsIndex, getListingsHistory, listingSourceLabel } from '../api/listings'
import { buildListingChangesSummary, formatCompactEok } from '../utils/listingChanges'
import { getScheduleDelayInfo } from '../utils/marketAnalytics'
import DataSourceNote from '../components/DataSourceNote'
import MarketPulseCard from '../components/MarketPulseCard'
import { useBackGuardModal } from '../hooks/useBackGuard'

// ─── 원형 점수 게이지 ──────────────────────────────────────────────────────────
function ScoreGauge({ score, size = 68 }) {
  const r = size / 2 - 8
  const circ = 2 * Math.PI * r
  const fill = circ * Math.min(1, score / 100)
  const color = score >= 80 ? '#22c55e' : score >= 60 ? '#eab308' : '#6b7280'

  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="flex-shrink-0">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1f2937" strokeWidth={7} />
      <circle
        cx={size / 2} cy={size / 2} r={r}
        fill="none" stroke={color} strokeWidth={7}
        strokeDasharray={`${fill} ${circ - fill}`}
        strokeLinecap="round"
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
      />
      <text
        x={size / 2} y={size / 2 + 1}
        textAnchor="middle" dominantBaseline="middle"
        fill={color} fontSize={size * 0.22} fontWeight="700"
      >
        {Math.round(score)}
      </text>
    </svg>
  )
}

function StatCard({ label, value, sub, accent, onClick }) {
  return (
    <div
      onClick={onClick}
      className={`card flex-1 min-w-0 ${onClick ? 'cursor-pointer hover:border-blue-600/60 active:bg-gray-800/70 transition-colors' : ''}`}
    >
      <p className="text-xs text-gray-400 mb-1">{label}</p>
      <p className={`text-base sm:text-lg font-bold truncate tabular-nums ${accent || 'text-gray-100'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5 leading-snug truncate">{sub}</p>}
    </div>
  )
}

// ─── 전역 빠른 단지 검색 바 ────────────────────────────────────────────────────
function QuickComplexSearch({ onSelect }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [searching, setSearching] = useState(false)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const q = query.trim()
    if (!q) {
      setResults([])
      setOpen(false)
      return
    }
    let cancelled = false
    const timer = setTimeout(async () => {
      setSearching(true)
      try {
        const list = await api.searchComplexes({ q, limit: 8 })
        if (!cancelled) {
          setResults(list)
          setOpen(true)
        }
      } catch {
        if (!cancelled) setResults([])
      } finally {
        if (!cancelled) setSearching(false)
      }
    }, 180)
    return () => { cancelled = true; clearTimeout(timer) }
  }, [query])

  return (
    <div className="relative">
      <div className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl border border-gray-700 bg-gray-900 focus-within:border-blue-500 transition-colors">
        <svg className="w-4 h-4 text-gray-400 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
            d="M21 21l-4.35-4.35M17 11A6 6 0 111 11a6 6 0 0116 0z" />
        </svg>
        <input
          type="search"
          value={query}
          onChange={e => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setOpen(true)}
          placeholder="성남·용인 아파트 빠른 검색 (예: 판교, 성복, 래미안)"
          className="flex-1 bg-transparent text-base sm:text-sm text-gray-100 placeholder-gray-400 outline-none"
        />
        {searching && (
          <svg className="w-4 h-4 animate-spin text-blue-400 flex-shrink-0" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
        )}
        {query && !searching && (
          <button
            type="button"
            onClick={() => { setQuery(''); setResults([]); setOpen(false) }}
            className="text-xs text-gray-400 hover:text-gray-200 px-1.5 py-0.5 rounded bg-gray-800"
          >
            ✕
          </button>
        )}
      </div>

      {open && (
        <div className="absolute z-30 mt-1.5 w-full bg-gray-900 border border-gray-700 rounded-xl shadow-2xl overflow-hidden">
          {results.length === 0 ? (
            <p className="px-4 py-3 text-xs text-gray-500">검색 결과가 없습니다.</p>
          ) : (
            <ul className="divide-y divide-gray-800 max-h-72 overflow-y-auto">
              {results.map(c => {
                const rule = getRegionRule(c.dong_code)
                return (
                  <li key={c.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setOpen(false)
                        onSelect(c.id)
                      }}
                      className="w-full text-left px-3.5 py-2.5 hover:bg-gray-800 active:bg-gray-800 flex items-center justify-between gap-2 transition-colors"
                    >
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-gray-100 truncate">{c.name}</p>
                        <p className="text-xs text-gray-500 truncate">
                          {rule.shortFullName}{c.build_year ? ` · ${c.build_year}년` : ''}
                        </p>
                      </div>
                      <span className="text-sm font-bold text-blue-400 flex-shrink-0">
                        {formatPrice(c.recent_price)}
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

// ─── 점수 기준 안내 모달 ────────────────────────────────────────────────────────
function ScoreInfoModal({ onClose }) {
  useBackGuardModal(true, onClose)
  const items = [
    {
      label: 'A. 가격 예측',
      max: '35점',
      rows: [
        { cond: '+15% 이상', pts: '35점' },
        { cond: '+10~15%',   pts: '28점' },
        { cond: '+5~10%',    pts: '21점' },
        { cond: '0~+5%',     pts: '12점' },
        { cond: '하락 예측',  pts: '0점' },
      ],
    },
    {
      label: 'B. 지역 뉴스',
      max: '20점',
      rows: [
        { cond: '호재 impact 합 − 악재 impact 합 (net)을 50 기준으로 정규화', pts: '0~20점' },
        { cond: '뉴스 데이터 없음', pts: '0점' },
      ],
    },
    {
      label: 'C. 전고점 대비',
      max: '25점',
      rows: [
        { cond: '전고점 대비 −20% 이하', pts: '25점' },
        { cond: '−10~−20%',              pts: '18점' },
        { cond: '−5~−10%',               pts: '11점' },
        { cond: '0~−5%',                 pts: '5점' },
        { cond: '전고점 초과',            pts: '0점' },
      ],
    },
    {
      label: 'D. 예산 적합도',
      max: '20점',
      rows: [
        { cond: '여유 매수 가능 (DSR ≤37%)', pts: '20점' },
        { cond: '빠듯하게 가능 (DSR ≤40%)', pts: '11점' },
        { cond: '매수 불가 또는 미입력',      pts: '0점' },
      ],
    },
  ]

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/65 backdrop-blur-sm sm:px-4" onClick={onClose}>
      <div
        className="bg-gray-900 border-t sm:border border-gray-700 rounded-t-2xl sm:rounded-xl shadow-2xl w-full sm:max-w-lg p-5 pb-safe space-y-4 max-h-[90dvh] overflow-y-auto"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-gray-100">추천 점수 계산 기준</h2>
          <button className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-800" onClick={onClose}>✕</button>
        </div>

        <p className="text-xs text-gray-400 leading-relaxed">
          총점 = (A 35 + B 20 + C 25 + D 20) × 신뢰도 보정 · 100점 만점
        </p>

        <div className="space-y-3">
          {items.map(it => (
            <div key={it.label} className="bg-gray-800/60 rounded-lg p-3">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold text-gray-200">{it.label}</span>
                <span className="text-xs text-blue-400 font-medium">최대 {it.max}</span>
              </div>
              <div className="space-y-1">
                {it.rows.map(r => (
                  <div key={r.cond} className="flex items-start justify-between gap-2">
                    <span className="text-xs text-gray-400">{r.cond}</span>
                    <span className="text-xs text-gray-300 font-medium flex-shrink-0">{r.pts}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="bg-gray-800/60 rounded-lg p-3 space-y-1">
          <p className="text-xs font-semibold text-gray-200 mb-2">신뢰도 보정</p>
          <div className="flex justify-between"><span className="text-xs text-gray-400">예측 신뢰도 낮음</span><span className="text-xs text-gray-300">× 0.8</span></div>
          <div className="flex justify-between"><span className="text-xs text-gray-400">예측 신뢰도 보통/높음</span><span className="text-xs text-gray-300">× 1.0</span></div>
        </div>

        <div className="bg-gray-800/60 rounded-lg p-3 space-y-1">
          <p className="text-xs font-semibold text-gray-200 mb-2">종합 판정</p>
          <div className="flex justify-between"><span className="text-xs text-green-400">80점 이상</span><span className="text-xs text-gray-300">매수 적극 검토</span></div>
          <div className="flex justify-between"><span className="text-xs text-yellow-400">60~79점</span><span className="text-xs text-gray-300">조건부 검토</span></div>
          <div className="flex justify-between"><span className="text-xs text-gray-400">60점 미만</span><span className="text-xs text-gray-300">관망 권장</span></div>
        </div>
      </div>
    </div>
  )
}

// ─── TOP 추천 카드 ─────────────────────────────────────────────────────────────
function TopRecommendCard({ item, rank, onSelect }) {
  const { score } = item
  const pred12pct = item.pred_12m && item.current_price
    ? ((item.pred_12m - item.current_price) / item.current_price * 100).toFixed(1)
    : null

  const verdictStyle =
    score.total >= 80 ? 'bg-green-900/30 text-green-400' :
    score.total >= 60 ? 'bg-yellow-900/30 text-yellow-400' :
    'bg-gray-800 text-gray-400'

  const verdictLabel =
    score.total >= 80 ? '✅ 매수 적극 검토' :
    score.total >= 60 ? '🟡 조건부 검토' : '⏳ 관망 권장'

  return (
    <div
      className="card cursor-pointer hover:border-gray-600 active:bg-gray-800/70 transition-all space-y-3"
      onClick={() => onSelect(item.complex_id)}
    >
      <div className="flex items-start gap-3">
        <div className="relative flex-shrink-0">
          <ScoreGauge score={score.total} size={64} />
          <span className="absolute -top-1 -left-1 w-5 h-5 rounded-full bg-gray-700 text-xs text-gray-200 flex items-center justify-center font-bold">
            {rank}
          </span>
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-gray-100 line-clamp-1">{item.complex_name}</p>
          {item.unit_type_label && (
            <p className="text-xs text-gray-400 mt-0.5">
              {item.unit_type_label}
              {item.exclusive_area ? ` (${item.exclusive_area.toFixed(0)}㎡)` : ''}
            </p>
          )}
          <div className="flex items-end gap-3 mt-2 flex-wrap">
            <div>
              <p className="text-xs text-gray-400">현재가</p>
              <p className="text-sm font-bold text-blue-400 tabular-nums">{formatPrice(item.current_price)}</p>
            </div>
            {item.pred_12m && (
              <div>
                <p className="text-xs text-gray-400">12개월 예측</p>
                <p className="text-sm font-bold text-orange-400 tabular-nums">{formatPrice(item.pred_12m)}</p>
              </div>
            )}
            {pred12pct !== null && (
              <div>
                <p className="text-xs text-gray-400">예측 등락</p>
                <p className={`text-sm font-bold tabular-nums ${parseFloat(pred12pct) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                  {parseFloat(pred12pct) >= 0 ? '+' : ''}{pred12pct}%
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
      <span className={`inline-block px-2.5 py-0.5 text-xs rounded-full font-medium ${verdictStyle}`}>
        {verdictLabel}
      </span>
    </div>
  )
}

// ─── 관심 단지 미니 카드 ────────────────────────────────────────────────────────
function WatchlistMiniCard({ item, onSelect, listing }) {
  const pct = item.achievement_rate != null ? Math.min(100, item.achievement_rate) : null
  const achieved = item.achievement_rate != null && item.achievement_rate >= 100
  const hasListingNews = Boolean(
    listing && ((listing.new_count || 0) > 0 || (listing.cut_count || 0) > 0 || (listing.bargain_count || 0) > 0)
  )

  return (
    <div
      className="card cursor-pointer hover:border-gray-600 active:bg-gray-800/70 transition-colors"
      onClick={() => onSelect(item.complex_id)}
    >
      <div className="flex items-start justify-between gap-2 mb-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-gray-200 line-clamp-1">{item.complex_name}</p>
          {item.unit_type_label && (
            <p className="text-xs text-gray-400">{item.unit_type_label}</p>
          )}
        </div>
        <p className="text-xs font-bold text-blue-400 flex-shrink-0 tabular-nums">{formatPrice(item.current_price)}</p>
      </div>

      {/* 매물(호가) 배지 — listings_index.json만 사용 (작업 5) */}
      {hasListingNews && (
        <div className="flex items-center gap-1 flex-wrap mb-2">
          {(listing.new_count || 0) > 0 && (
            <span className="px-1.5 py-0.5 text-xs rounded border bg-blue-900/40 border-blue-700 text-blue-300 tabular-nums">
              신규 {listing.new_count}
            </span>
          )}
          {(listing.cut_count || 0) > 0 && (
            <span className="px-1.5 py-0.5 text-xs rounded border bg-emerald-900/40 border-emerald-700 text-emerald-300 tabular-nums">
              인하 {listing.cut_count}
            </span>
          )}
          {(listing.bargain_count || 0) > 0 && (
            <span className="px-1.5 py-0.5 text-xs rounded border bg-red-900/40 border-red-700 text-red-300 tabular-nums">
              🔥 급매 {listing.bargain_count}
            </span>
          )}
        </div>
      )}

      {pct !== null ? (
        <div>
          <div className="flex justify-between text-xs text-gray-400 mb-1">
            <span>목표가 달성률</span>
            <span className={achieved ? 'text-blue-400 font-bold tabular-nums' : 'tabular-nums'}>
              {achieved ? '🎉 달성!' : `${item.achievement_rate.toFixed(0)}%`}
            </span>
          </div>
          <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${achieved ? 'bg-blue-500' : pct >= 80 ? 'bg-green-500' : pct >= 50 ? 'bg-orange-500' : 'bg-red-500'}`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      ) : (
        <p className="text-xs text-gray-400">목표가 미설정</p>
      )}
    </div>
  )
}

// ─── 뉴스 하이라이트 카드 ────────────────────────────────────────────────────────
const NEWS_STYLE = {
  호재: { badge: 'bg-green-900/40 border-green-700 text-green-300', text: 'text-green-300' },
  악재: { badge: 'bg-red-900/40 border-red-700 text-red-300',       text: 'text-red-300' },
  중립: { badge: 'bg-gray-800 border-gray-700 text-gray-300',       text: 'text-gray-300' },
}

function NewsHighlightCard({ item }) {
  const s = NEWS_STYLE[item.sentiment] || NEWS_STYLE['중립']
  return (
    <a
      href={item.url || '#'}
      target="_blank"
      rel="noopener noreferrer"
      className="block px-3 py-2.5 rounded-lg bg-gray-800/40 hover:bg-gray-800/70 transition-colors"
    >
      <div className="flex items-center gap-2 mb-1 flex-wrap">
        <span className={`px-1.5 py-0.5 text-xs font-medium rounded border ${s.badge}`}>{item.sentiment}</span>
        {item.region && <span className="text-xs text-gray-400">{item.region}</span>}
        {item.impact_score != null && (
          <span className="text-xs text-gray-400 tabular-nums">impact {item.impact_score}</span>
        )}
      </div>
      <p className="text-xs text-gray-200 line-clamp-2 leading-snug">{item.title}</p>
    </a>
  )
}

// ─── 메인 대시보드 ─────────────────────────────────────────────────────────────
export default function Dashboard() {
  const { profile, openProfileModal } = useProfile()
  const navigate = useNavigate()

  const [topItems, setTopItems] = useState([])
  const [watchlist, setWatchlist] = useState([])
  const [bargains, setBargains] = useState([])
  const [bargainDistrict, setBargainDistrict] = useState('')
  const [news, setNews] = useState([])
  const [alerts, setAlerts] = useState([])
  const [listingIndex, setListingIndex] = useState({ available: false, complexes: {} })
  const [listingHistory, setListingHistory] = useState({ schema: 1, days: [], summary: { latest: null, days: 0 } })
  const [collectStatus, setCollectStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [selectedComplexId, setSelectedComplexId] = useState(null)
  const [showScoreInfo, setShowScoreInfo] = useState(false)
  const [showAllJeonseBoard, setShowAllJeonseBoard] = useState(false)

  const profileParams = useMemo(() => ({
    annual_income: profile.annual_income || undefined,
    cash: profile.cash || undefined,
    is_no_home: profile.is_no_home,
    existing_monthly: profile.existing_monthly || undefined,
    interest_rate: profile.interest_rate || 3.5,
    loan_period: profile.loan_period || 30,
  }), [profile])

  useEffect(() => {
    setLoading(true)
    Promise.all([
      api.getTopRecommend({ limit: 5, ...profileParams }),
      api.getWatchlist(),
      api.getNews({ limit: 50 }),
      api.getAlertLogs(50),
      api.getCollectStatus().catch(() => null),
    ])
      .then(([top, wl, allNews, logs, status]) => {
        setTopItems(top)
        setWatchlist(wl)
        setCollectStatus(status)
        setNews(
          allNews
            .filter(n => (n.impact_score || 0) >= NEWS_HIGHLIGHT_MIN_IMPACT)
            .sort((a, b) => (b.impact_score || 0) - (a.impact_score || 0))
            .slice(0, 3)
        )
        const now = new Date()
        const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
        setAlerts(logs.filter(l => l.sent_at && l.sent_at.startsWith(thisMonth)))
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [profileParams])

  useEffect(() => {
    api.getBargains({ lawd_cd: bargainDistrict, limit: 5 })
      .then(setBargains)
      .catch(() => setBargains([]))
  }, [bargainDistrict])

  useEffect(() => {
    getListingsIndex()
      .then(setListingIndex)
      .catch(() => setListingIndex({ available: false, complexes: {} }))
    getListingsHistory()
      .then(setListingHistory)
      .catch(() => setListingHistory({ schema: 1, days: [], summary: { latest: null, days: 0 } }))
  }, [])

  const listingChanges = useMemo(
    () => buildListingChangesSummary(listingHistory, listingIndex),
    [listingHistory, listingIndex]
  )

  const hasProfile = profile.annual_income > 0
  const maxBudget = useMemo(() => getProfileMaxBudget(profile), [profile])
  const budgetSuitable = topItems.filter(i => ['ok', 'tight'].includes(i.score?.affordability)).length
  const scheduleDelay = useMemo(
    () => getScheduleDelayInfo(collectStatus?.exported_at),
    [collectStatus?.exported_at]
  )
  const savedFilter = useMemo(() => {
    try {
      return JSON.parse(localStorage.getItem(SAVED_FILTER_KEY) || 'null')
    } catch {
      return null
    }
  }, [])

  return (
    <>
      {selectedComplexId && (
        <ComplexDetailModal complexId={selectedComplexId} onClose={() => setSelectedComplexId(null)} />
      )}

      <div className="space-y-5 sm:space-y-6">
        {/* 헤더 + 데이터 신선도 배지 */}
        <div className="flex items-start justify-between gap-2 flex-wrap">
          <div>
            <h1 className="text-lg sm:text-xl font-bold text-gray-100">대시보드</h1>
            <p className="text-xs sm:text-sm text-gray-400 mt-0.5">성남·용인 내 집 마련 분석 리포트</p>
            {collectStatus?.data_latest_deal_date && (
              <div className="flex items-center gap-2 flex-wrap mt-1.5">
                {(() => {
                  const d = collectStatus.data_stale_days ?? 0
                  const badgeCls =
                    d <= 3
                      ? 'bg-green-900/30 border-green-800 text-green-300'
                      : d <= 30
                        ? 'bg-gray-800 border-gray-700 text-gray-300'
                        : 'bg-red-900/30 border-red-700 text-red-300'
                  return (
                    <>
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded border tabular-nums ${badgeCls}`}>
                        데이터 기준 {collectStatus.data_latest_deal_date} · {d}일 전
                      </span>
                      {scheduleDelay?.isDelayed && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded border bg-amber-900/30 border-amber-700/80 text-amber-300 tabular-nums">
                          {scheduleDelay.label}
                        </span>
                      )}
                      {d > 30 && (
                        <a
                          href="https://github.com/hyosungkwon/sweethome/actions/workflows/update-snapshot.yml"
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-xs text-red-300 underline hover:text-red-200"
                        >
                          갱신이 멈췄습니다 — Update Snapshot Data 실행 필요 ↗
                        </a>
                      )}
                    </>
                  )
                })()}
                {/* 데이터셋 출처·기준·다음 갱신·신고 지연을 공통 형식으로(P1) */}
                <DataSourceNote
                  dataset="sale"
                  asOf={collectStatus.data_latest_deal_date}
                  staleDays={collectStatus.data_stale_days ?? null}
                  className="mt-1"
                />
              </div>
            )}
          </div>
          {loading && (
            <svg className="w-5 h-5 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
          )}
        </div>

        {/* 전역 빠른 단지 검색 */}
        <QuickComplexSearch onSelect={setSelectedComplexId} />

        {/* 저장된 내 조건 맞춤 필터 카드 (B-4) */}
        {savedFilter && (
          <div className="flex items-center justify-between gap-3 px-4 py-2.5 rounded-xl border border-indigo-800/60 bg-indigo-950/20">
            <div className="min-w-0">
              <p className="text-xs font-semibold text-indigo-300">🔖 내 조건 저장됨 ({savedFilter.savedAt})</p>
              <p className="text-xs text-gray-400 truncate mt-0.5">{savedFilter.summary}</p>
            </div>
            <button
              type="button"
              onClick={() => navigate(`/explorer${savedFilter.query ? `?${savedFilter.query}` : ''}`)}
              className="flex-shrink-0 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium rounded-lg transition-colors"
            >
              바로 보기 →
            </button>
          </div>
        )}

        {/* 프로필 미등록 안내 배너 */}
        {!hasProfile && (
          <div className="flex items-center justify-between gap-3 px-4 py-3 rounded-xl border border-blue-800/60 bg-blue-950/30">
            <div className="min-w-0">
              <p className="text-xs sm:text-sm font-semibold text-blue-300">내 현금·연소득을 입력해보세요</p>
              <p className="text-xs text-gray-400 mt-0.5">예산 상한, 매수 가능 단지 필터, 100점 종합점수가 자동 계산됩니다.</p>
            </div>
            <button
              type="button"
              onClick={openProfileModal}
              className="flex-shrink-0 min-h-[44px] sm:min-h-0 px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg transition-colors"
            >
              내 정보 입력
            </button>
          </div>
        )}

        {/* 상단 요약 바 */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5 sm:gap-3">
          <StatCard
            label="보유 현금"
            value={hasProfile ? formatPrice(profile.cash) : '미등록'}
            sub={hasProfile ? '탭하여 수정' : '탭하여 등록'}
            accent={hasProfile ? 'text-blue-400' : 'text-gray-300'}
            onClick={openProfileModal}
          />
          <StatCard
            label="관심 단지"
            value={`${watchlist.length}개`}
            sub="즐겨찾기 등록"
            onClick={() => navigate('/watchlist')}
          />
          {IS_STATIC_MODE ? (
            <StatCard
              label="최대 매수 예산"
              value={hasProfile && maxBudget > 0 ? formatPrice(maxBudget) : '-'}
              sub={hasProfile ? '내 예산 단지 보기 →' : '예산계산기 확인'}
              accent={hasProfile && maxBudget > 0 ? 'text-orange-400' : 'text-gray-300'}
              onClick={() => navigate(hasProfile ? '/explorer?budget=1' : '/calculator')}
            />
          ) : (
            <StatCard
              label="이달 알림"
              value={`${alerts.length}건`}
              sub={`${new Date().getMonth() + 1}월 수신`}
              onClick={() => navigate('/alerts')}
            />
          )}
          <StatCard
            label="예산 적합"
            value={hasProfile ? `${budgetSuitable}개` : '-'}
            sub={hasProfile ? '관심 중 매입 가능' : '프로필 등록 후 확인'}
            accent={hasProfile && budgetSuitable > 0 ? 'text-green-400' : undefined}
            onClick={() => navigate(hasProfile ? '/explorer?budget=1' : '/calculator')}
          />
        </div>

        {/* 「서울 선행 · 기흥구 거래절벽 · 관망 신호」 (v1.27.0) */}
        <MarketPulseCard />

        {/* 섹션 1: 추천 단지 TOP 5 */}
        <section>
          <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-gray-200">
                관심 단지 점수순
                {topItems.length > 0 && (
                  <span className="ml-1.5 text-xs font-normal text-gray-400">{topItems.length}개</span>
                )}
              </h2>
              <button
                onClick={() => setShowScoreInfo(true)}
                className="min-w-[44px] min-h-[44px] sm:min-w-0 sm:min-h-0 -my-2 -mx-1 sm:my-0 sm:mx-0 flex items-center justify-center flex-shrink-0 group"
                title="점수 계산 기준 보기"
                aria-label="점수 계산 기준 보기"
              >
                <span className="w-6 h-6 rounded-full bg-gray-800 group-hover:bg-gray-700 text-gray-300 group-hover:text-white text-xs flex items-center justify-center transition-colors">
                  ?
                </span>
              </button>
            </div>
            {hasProfile && (
              <button
                onClick={() => navigate('/explorer?budget=1')}
                className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
              >
                내 예산 맞춤 단지 찾기 →
              </button>
            )}
          </div>
          {showScoreInfo && <ScoreInfoModal onClose={() => setShowScoreInfo(false)} />}

          {(collectStatus?.data_stale_days ?? 0) > 3 && (
            <p className={`text-xs mb-2 ${
              collectStatus.data_stale_days > 30 ? 'text-red-400' : 'text-gray-400'
            }`}>
              ※ 최신 실거래 기준일 {collectStatus.data_latest_deal_date} ({collectStatus.data_stale_days}일 경과 · 신고 지연 포함)
            </p>
          )}

          {topItems.length === 0 && !loading ? (
            <div className="card text-center py-8 space-y-2">
              <p className="text-sm text-gray-300">즐겨찾기 단지가 없습니다.</p>
              <p className="text-xs text-gray-400">지역탐색에서 단지를 즐겨찾기에 추가하세요.</p>
              <button
                className="mt-2 min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 text-xs bg-blue-600/20 border border-blue-700 text-blue-300 rounded-lg hover:bg-blue-600/30 transition-colors"
                onClick={() => navigate('/explorer')}
              >
                지역탐색 가기 →
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {topItems.map((item, i) => (
                <TopRecommendCard
                  key={item.watchlist_id}
                  item={item}
                  rank={i + 1}
                  onSelect={setSelectedComplexId}
                />
              ))}
            </div>
          )}
        </section>

        {/* 섹션 1.2: 기흥역세권 6단지 현재 호가(84㎡) 요약 — listings_index.json 단일 소스 (watch:true만) */}
        {listingIndex?.available && Object.entries(listingIndex.complexes || {}).some(([, info]) => info?.watch !== false) && (
          <section>
            <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
              <div>
                <h2 className="text-sm font-semibold text-gray-200">🏠 기흥역세권 6단지 현재 호가 (84㎡)</h2>
                <p className="text-xs text-gray-400 mt-0.5">
                  최저 호가 vs 실거래 3개월 중위가 · {listingSourceLabel(listingIndex.source, { collectedAt: listingIndex.collected_at, refDate: listingIndex.ref_date })}
                  {listingIndex.collected_at ? ` · 수집 ${listingIndex.collected_at}` : ''}
                </p>
              </div>
              <span className="text-xs text-gray-400">카드 클릭 시 호가표·분석 의견 보기</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {Object.entries(listingIndex.complexes)
                .filter(([, info]) => info?.watch !== false)
                .sort(([, a], [, b]) => (a.ask_gap_pct ?? 999) - (b.ask_gap_pct ?? 999))
                .map(([cidStr, info]) => {
                  const gap = info.ask_gap_pct
                  const isBuyerEdge = gap != null && gap <= 0
                  return (
                    <button
                      key={cidStr}
                      type="button"
                      onClick={() => setSelectedComplexId(Number(cidStr))}
                      className="card text-left hover:border-blue-600/70 active:bg-gray-800/70 transition-colors space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            {info.bargain_count > 0 && (
                              <span className="text-xs px-1.5 py-0.5 rounded border bg-red-900/40 border-red-700 text-red-300 font-semibold tabular-nums">
                                🔥 급매 {info.bargain_count}
                              </span>
                            )}
                            {gap != null && (
                              <span className={`text-xs px-1.5 py-0.5 rounded border font-semibold tabular-nums ${
                                isBuyerEdge
                                  ? 'bg-emerald-900/30 border-emerald-700 text-emerald-300'
                                  : 'bg-gray-800 border-gray-700 text-gray-200'
                              }`}>
                                중위 대비 {gap > 0 ? '+' : ''}{gap}%
                              </span>
                            )}
                            {info.stale && (
                              <span className="text-xs px-1.5 py-0.5 rounded border bg-yellow-900/30 border-yellow-700 text-yellow-300">
                                오래됨
                              </span>
                            )}
                          </div>
                          <p className="text-sm font-semibold text-gray-100 line-clamp-1 mt-1">
                            {info.complex_name}
                          </p>
                          <p className="text-xs text-gray-400 tabular-nums">
                            매물 {info.count}건 · 중위 {formatPrice(info.median_asking)}
                            {(info.new_count > 0 || info.cut_count > 0) && (
                              <span className="text-blue-400">
                                {info.new_count > 0 ? ` · 신규 ${info.new_count}` : ''}
                                {info.cut_count > 0 ? ` · 인하 ${info.cut_count}` : ''}
                              </span>
                            )}
                          </p>
                        </div>
                        <div className="text-right flex-shrink-0 tabular-nums">
                          <p className="text-xs text-gray-400">최저 호가</p>
                          <p className="text-sm font-bold text-blue-400 whitespace-nowrap">{formatPrice(info.min_asking)}</p>
                          <p className="text-xs text-gray-400 whitespace-nowrap">
                            실거래 {info.tx_median_3m ? formatPrice(info.tx_median_3m) : '표본 부족'}
                          </p>
                        </div>
                      </div>
                    </button>
                  )
                })}
            </div>
          </section>
        )}

        {/* 섹션 1.25: 최근 7일 호가 변동 · 전세가율 14일 추이 (#listing-changes-card, 작업 10-B) */}
        <section id="listing-changes-card">
          <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
            <div className="min-w-0">
              <h2 className="text-sm font-semibold text-gray-200">
                📉 {listingChanges.totalDays >= 7 ? '최근 7일' : '수집 시작 이후'} 호가 변동 · 전세가율 추이
              </h2>
              <p className="text-xs text-gray-400 mt-0.5 tabular-nums">
                {listingChanges.latestAsOf
                  ? `기준 ${listingChanges.latestAsOf} · 이력 ${listingChanges.totalDays}일 누적 (24단지 · 84㎡)`
                  : '호가 변동 이력 수집 대기 — 07:05 수집 후 자동 누적됩니다'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/screener')}
              className="min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1 text-xs font-medium text-blue-300 hover:text-blue-200 bg-blue-900/20 border border-blue-800/80 rounded-lg transition-colors whitespace-nowrap"
            >
              스크리너에서 보기 →
            </button>
          </div>

          <div className="card space-y-4">
            {/* 4칸 요약: 신규 / 인하 / 소멸 / 재등장 (최근 7일 합계) */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 tabular-nums">
              {[
                { key: 'new', label: '신규', value: listingChanges.totals7d.new, color: 'text-blue-300', note: '최초 수집분 포함' },
                { key: 'cut', label: '인하', value: listingChanges.totals7d.cut, color: 'text-emerald-300' },
                { key: 'removed', label: '소멸', value: listingChanges.totals7d.removed, color: 'text-amber-300' },
                { key: 'relisting', label: '재등장', value: listingChanges.totals7d.relisting, color: 'text-purple-300' },
              ].map(cell => (
                <div key={cell.key} className="bg-gray-800/50 rounded-lg px-3 py-2.5 min-w-0">
                  <p className="text-xs text-gray-400">
                    {cell.label}
                    {cell.note && <span className="ml-1 text-xs text-gray-400">({cell.note})</span>}
                  </p>
                  <p className={`text-base font-bold mt-0.5 ${cell.value != null ? cell.color : 'text-gray-400'}`}>
                    {cell.value != null ? `${cell.value.toLocaleString('ko-KR')}건` : '—'}
                  </p>
                </div>
              ))}
            </div>

            {/* 가장 큰 인하 3건 */}
            <div className="border-t border-gray-800 pt-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-gray-200">가장 큰 인하 3건</h3>
                <span className="text-xs text-gray-400">
                  {listingChanges.totalDays >= 7 ? '최근 7일 기준' : `수집 시작 이후 ${listingChanges.totalDays}일 기준`}
                </span>
              </div>
              {listingChanges.topCuts.length === 0 ? (
                <p className="text-xs text-gray-400 py-1">
                  {listingChanges.totalDays >= 7
                    ? '최근 7일 기록된 호가 인하 매물이 없습니다.'
                    : `수집 시작(약 ${listingChanges.totalDays}일 전) 이후 기록된 호가 인하 매물이 없습니다.`}
                </p>
              ) : (
                <ul className="divide-y divide-gray-800/70">
                  {listingChanges.topCuts.map((cut, i) => (
                    <li key={`${cut.listing_id || cut.complex_id}-${i}`}>
                      <button
                        type="button"
                        onClick={() => setSelectedComplexId(Number(cut.complex_id))}
                        className="w-full min-h-[44px] py-2 text-left flex items-center justify-between gap-2 hover:bg-gray-800/40 rounded-lg px-1.5 transition-colors tabular-nums"
                      >
                        <span className="text-xs text-gray-100 truncate min-w-0">
                          <span className="font-semibold">{cut.complex_name}</span>{' '}
                          <span className="text-gray-400">{cut.area_label || '84'}㎡</span>
                        </span>
                        <span className="text-xs whitespace-nowrap flex-shrink-0">
                          <span className="text-gray-300">
                            {formatCompactEok(cut.prev_asking_price)} → {formatCompactEok(cut.asking_price)}
                          </span>{' '}
                          <span className="font-semibold text-emerald-300">
                            (−{Math.abs(Number(cut.change_amount)).toLocaleString('ko-KR')}만)
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* 전세가율 14일 SVG 스파크라인 (관심 6단지 중 데이터 있는 곳만 · 외부 라이브러리 미사용) */}
            <div className="border-t border-gray-800 pt-3 space-y-2">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <h3 className="text-xs font-semibold text-gray-200">전세가율 14일 추이 (관심 6단지 · 호가 기준)</h3>
                <span className="text-xs text-gray-400 tabular-nums">
                  {listingChanges.sparkline.days.length >= 2
                    ? `${listingChanges.sparkline.days[0].slice(5)} ~ ${listingChanges.sparkline.days[listingChanges.sparkline.days.length - 1].slice(5)}`
                    : listingChanges.sparkline.days.length === 1
                      ? `${listingChanges.sparkline.days[0]} (1일 누적)`
                      : '데이터 없음'}
                </span>
              </div>

              {listingChanges.sparkline.series.length === 0 ? (
                <p className="text-xs text-gray-400 py-1">
                  표본 충족(전세 3건 이상) 관심 단지 이력이 아직 없습니다.
                </p>
              ) : (() => {
                const { days, series, yMin, yMax } = listingChanges.sparkline
                const W = 320
                const H = 88
                const padX = 14
                const padY = 10
                const innerW = W - padX * 2
                const innerH = H - padY * 2
                const xOf = idx => (days.length <= 1 ? W / 2 : padX + (idx / (days.length - 1)) * innerW)
                const yOf = val => padY + ((yMax - val) / (yMax - yMin)) * innerH

                return (
                  <div className="space-y-2">
                    <div className="flex items-center gap-2">
                      <div className="flex flex-col justify-between h-20 text-xs text-gray-400 tabular-nums flex-shrink-0">
                        <span>{yMax}%</span>
                        <span>{yMin}%</span>
                      </div>
                      <div className="flex-1 min-w-0 bg-gray-950/60 rounded-lg px-2 py-1">
                        <svg
                          viewBox={`0 0 ${W} ${H}`}
                          className="w-full h-20 block"
                          role="img"
                          aria-label="관심 6단지 전세가율 14일 추이 스파크라인"
                        >
                          <line x1={padX} y1={padY} x2={W - padX} y2={padY} stroke="#1f2937" strokeDasharray="3 3" />
                          <line x1={padX} y1={H / 2} x2={W - padX} y2={H / 2} stroke="#1f2937" strokeDasharray="3 3" />
                          <line x1={padX} y1={H - padY} x2={W - padX} y2={H - padY} stroke="#1f2937" strokeDasharray="3 3" />
                          {series.map(s => {
                            const coords = s.validPoints.map(pt => `${xOf(pt.dayIdx).toFixed(1)},${yOf(pt.value).toFixed(1)}`).join(' ')
                            const last = s.validPoints[s.validPoints.length - 1]
                            return (
                              <g key={s.cidStr}>
                                {s.validPoints.length >= 2 && (
                                  <polyline
                                    fill="none"
                                    stroke={s.color}
                                    strokeWidth="2"
                                    strokeLinejoin="round"
                                    strokeLinecap="round"
                                    points={coords}
                                  />
                                )}
                                <circle
                                  cx={xOf(last.dayIdx)}
                                  cy={yOf(last.value)}
                                  r="3.5"
                                  fill={s.color}
                                />
                              </g>
                            )
                          })}
                        </svg>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-x-3 gap-y-1.5 text-xs tabular-nums">
                      {series.map(s => (
                        <button
                          key={s.cidStr}
                          type="button"
                          onClick={() => setSelectedComplexId(s.cid)}
                          className="inline-flex items-center gap-1.5 min-h-[44px] sm:min-h-0 px-1.5 py-1 rounded hover:bg-gray-800/60 text-gray-200 transition-colors"
                        >
                          <span
                            className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                            style={{ backgroundColor: s.color }}
                          />
                          <span className="truncate max-w-[130px]">{s.shortName}</span>
                          <span className="font-semibold text-gray-100">{s.latestValue.toFixed(1)}%</span>
                          {s.delta != null && (
                            <span className={s.delta >= 0 ? 'text-emerald-300' : 'text-red-300'}>
                              ({s.delta >= 0 ? '+' : ''}{s.delta.toFixed(1)}%p)
                            </span>
                          )}
                        </button>
                      ))}
                    </div>

                    {days.length === 1 && (
                      <p className="text-xs text-gray-400">
                        이력 누적 1일 — 2일 이상 수집되면 추이선이 자동으로 연결됩니다.
                      </p>
                    )}
                  </div>
                )
              })()}
            </div>
          </div>
        </section>

        {/* 섹션 1.3: 기흥구 전세가율(호가) 보드 — listings_index.json 단일 소스 (작업 9-4) */}
        {listingIndex?.available && Object.keys(listingIndex.complexes || {}).length > 0 && (() => {
          const allRows = Object.entries(listingIndex.complexes)
            .map(([cidStr, info]) => {
              const jMed = info?.rent?.jeonse?.median_deposit ?? info?.rent_summary?.jeonse_median ?? null
              const jCnt = info?.rent?.jeonse?.count ?? info?.rent_summary?.jeonse_count ?? 0
              return {
                cid: Number(cidStr),
                cidStr,
                name: info.complex_name || `단지 ${cidStr}`,
                watch: info.watch !== false,
                saleMed: info.median_asking ?? null,
                saleCnt: info.count ?? 0,
                jeonseMed: jMed,
                jeonseCnt: jCnt,
                ratio: info.jeonse_ratio_asking_pct ?? null,
                gap: info.gap_asking_manwon ?? null,
                stale: Boolean(info.stale || info?.rent?.jeonse?.stale),
              }
            })
            .sort((a, b) => (a.ratio ?? 999) - (b.ratio ?? 999) || (a.gap ?? 10 ** 9) - (b.gap ?? 10 ** 9))
          const visibleRows = showAllJeonseBoard ? allRows : allRows.slice(0, 8)
          const hasMore = allRows.length > 8

          return (
            <section id="district-jeonse-board">
              <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
                <div>
                  <h2 className="text-sm font-semibold text-gray-200">
                    📊 기흥구 전세가율 보드 (84㎡ · 호가 기준)
                  </h2>
                  <p className="text-xs text-gray-400 mt-0.5">
                    전세가율(호가) 낮은 순 · {allRows.length}개 단지 · 매매·전세 각 3건 이상 산출 (실거래 전세와 별개)
                  </p>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  {Number(collectStatus?.total_rents ?? 0) === 0 && (
                    <span className="text-xs text-gray-400">실거래 전세 없음 — 호가 기준</span>
                  )}
                  <button
                    type="button"
                    onClick={() => navigate('/screener')}
                    className="min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1 text-xs font-medium text-blue-300 hover:text-blue-200 bg-blue-900/20 border border-blue-800/80 rounded-lg transition-colors whitespace-nowrap"
                  >
                    24단지 표로 보기 →
                  </button>
                </div>
              </div>

              <div className="card p-0 overflow-hidden">
                {/* 데스크톱 표 */}
                <div className="hidden sm:block overflow-x-auto">
                  <table className="w-full text-xs tabular-nums">
                    <thead>
                      <tr className="text-gray-400 border-b border-gray-800">
                        <th className="text-left py-2.5 px-4 font-medium">단지</th>
                        <th className="text-right py-2.5 px-3 font-medium">매매 호가 중위</th>
                        <th className="text-right py-2.5 px-3 font-medium">전세 호가 중위</th>
                        <th className="text-right py-2.5 px-3 font-medium">전세가율(호가)</th>
                        <th className="text-right py-2.5 px-4 font-medium">갭(호가)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/60">
                      {visibleRows.map(row => (
                        <tr
                          key={row.cidStr}
                          onClick={() => setSelectedComplexId(row.cid)}
                          className="cursor-pointer hover:bg-gray-800/40 transition-colors"
                        >
                          <td className="py-2.5 px-4 text-gray-100 font-medium">
                            <span className="inline-flex items-center gap-1.5">
                              <span className="truncate max-w-[200px]">{row.name}</span>
                              {row.watch && (
                                <span className="px-1.5 py-0.5 text-xs rounded bg-blue-900/40 border border-blue-800 text-blue-300">
                                  역세권
                                </span>
                              )}
                            </span>
                          </td>
                          <td className="py-2.5 px-3 text-right text-gray-200 whitespace-nowrap">
                            {row.saleMed != null ? formatPrice(row.saleMed) : '—'}
                            <span className="text-gray-400 ml-1">({row.saleCnt})</span>
                          </td>
                          <td className="py-2.5 px-3 text-right text-gray-200 whitespace-nowrap">
                            {row.jeonseMed != null ? formatPrice(row.jeonseMed) : '—'}
                            <span className="text-gray-400 ml-1">({row.jeonseCnt})</span>
                          </td>
                          <td className="py-2.5 px-3 text-right whitespace-nowrap">
                            {row.ratio != null ? (
                              <span className="font-semibold text-emerald-400">{row.ratio}%</span>
                            ) : (
                              <span className="text-gray-400">— 표본 부족</span>
                            )}
                          </td>
                          <td className="py-2.5 px-4 text-right whitespace-nowrap">
                            {row.gap != null ? (
                              <span className="font-semibold text-orange-400">{formatPrice(row.gap)}</span>
                            ) : (
                              <span className="text-gray-400">— 표본 부족</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* 모바일 2줄 리스트 (가로 넘침 0 · 44px 터치 타깃) */}
                <ul className="sm:hidden divide-y divide-gray-800/60">
                  {visibleRows.map(row => (
                    <li key={row.cidStr}>
                      <button
                        type="button"
                        onClick={() => setSelectedComplexId(row.cid)}
                        className="w-full text-left px-3.5 py-3 min-h-[44px] hover:bg-gray-800/40 active:bg-gray-800/60 transition-colors space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-gray-100 truncate min-w-0">
                            {row.name}
                          </span>
                          <span className="text-xs font-semibold tabular-nums whitespace-nowrap flex-shrink-0">
                            {row.ratio != null ? (
                              <span className="text-emerald-400">{row.ratio}%</span>
                            ) : (
                              <span className="text-gray-400">— 표본 부족</span>
                            )}
                          </span>
                        </div>
                        <div className="flex items-center justify-between gap-2 text-xs text-gray-400 tabular-nums">
                          <span className="truncate">
                            매매 {row.saleMed != null ? formatPrice(row.saleMed) : '—'} · 전세 {row.jeonseMed != null ? formatPrice(row.jeonseMed) : '—'}
                          </span>
                          <span className="whitespace-nowrap flex-shrink-0">
                            {row.gap != null ? (
                              <span className="text-orange-400 font-medium">갭 {formatPrice(row.gap)}</span>
                            ) : (
                              <span>갭 —</span>
                            )}
                          </span>
                        </div>
                      </button>
                    </li>
                  ))}
                </ul>

                {hasMore && (
                  <div className="border-t border-gray-800 p-2 text-center">
                    <button
                      type="button"
                      onClick={() => setShowAllJeonseBoard(v => !v)}
                      className="min-h-[44px] sm:min-h-0 px-4 py-2 sm:py-1.5 text-xs font-medium text-blue-400 hover:text-blue-300 transition-colors"
                    >
                      {showAllJeonseBoard ? '접기 ▲' : `더 보기 (${allRows.length - 8}개 단지) ▼`}
                    </button>
                  </div>
                )}
              </div>
            </section>
          )
        })()}

        {/* 섹션 1.5: 오늘의 급매 TOP 5 (B-2) */}
        <section>
          <div className="flex items-center justify-between gap-2 mb-3 flex-wrap">
            <div>
              <h2 className="text-sm font-semibold text-gray-200">🔥 최근 30일 급매 TOP 5</h2>
              <p className="text-xs text-gray-400 mt-0.5">
                동일 단지·평형 직전 3개월 중위가 대비 할인율 상위 (표본 3건 이상)
              </p>
            </div>
            <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar max-w-full">
              <button
                type="button"
                onClick={() => setBargainDistrict('')}
                className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-2.5 sm:py-1 text-xs rounded-md border flex-shrink-0 transition-colors ${
                  bargainDistrict === ''
                    ? 'bg-red-900/40 border-red-700 text-red-200 font-medium'
                    : 'bg-gray-900 border-gray-800 text-gray-300 hover:text-white'
                }`}
              >
                전체
              </button>
              {REGION_RULE_LIST.map(r => (
                <button
                  key={r.code}
                  type="button"
                  onClick={() => setBargainDistrict(r.code)}
                  className={`min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-2.5 sm:py-1 text-xs rounded-md border flex-shrink-0 transition-colors ${
                    bargainDistrict === r.code
                      ? 'bg-red-900/40 border-red-700 text-red-200 font-medium'
                      : 'bg-gray-900 border-gray-800 text-gray-300 hover:text-white'
                  }`}
                >
                  {r.shortName}
                </button>
              ))}
            </div>
          </div>
          {bargains.length === 0 ? (
            <div className="card text-center py-5 text-xs text-gray-400">
              최근 30일 조건 충족 급매(직전 3개월 중위가 대비 2% 이상 할인 · 표본 3건+)가 없습니다.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {bargains.map((b, idx) => {
                const rule = getRegionRule(b.dong_code)
                const isHot = b.discount_pct >= 5
                return (
                  <button
                    type="button"
                    key={`${b.complex_id}-${b.tx_id || idx}`}
                    onClick={() => setSelectedComplexId(b.complex_id)}
                    className="card text-left hover:border-red-700/70 active:bg-gray-800/70 transition-colors space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-xs px-1.5 py-0.5 rounded bg-gray-800 text-gray-300">
                            {rule.shortName}
                          </span>
                          <span className={`text-xs px-1.5 py-0.5 rounded border font-semibold tabular-nums ${
                            isHot
                              ? 'bg-red-900/40 border-red-700 text-red-300'
                              : 'bg-emerald-900/30 border-emerald-700 text-emerald-300'
                          }`}>
                            {isHot ? '🔥 급매' : '저렴'} -{b.discount_pct}%
                          </span>
                        </div>
                        <p className="text-sm font-semibold text-gray-100 line-clamp-1 mt-1">{b.complex_name}</p>
                        <p className="text-xs text-gray-400 tabular-nums">
                          {b.unit_type_label ? `${b.unit_type_label}㎡` : ''}
                          {b.floor != null ? ` · ${b.floor}층` : ''} · {b.deal_date}
                        </p>
                      </div>
                      <div className="text-right flex-shrink-0 tabular-nums">
                        <p className="text-sm font-bold text-blue-400 whitespace-nowrap">{formatPrice(b.price)}</p>
                        <p className="text-xs text-gray-400 whitespace-nowrap">기준 {formatPrice(b.ref_price)}</p>
                        <p className="text-xs text-gray-400 whitespace-nowrap">표본 {b.sample_count}건</p>
                      </div>
                    </div>
                  </button>
                )
              })}
            </div>
          )}
        </section>

        {/* 섹션 2: 관심 단지 모니터링 */}
        {watchlist.length > 0 && (
          <section>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-gray-200">관심 단지 모니터링</h2>
              <button
                className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
                onClick={() => navigate('/watchlist')}
              >
                전체 보기 →
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {watchlist.slice(0, 6).map(item => (
                <WatchlistMiniCard
                  key={item.id}
                  item={item}
                  onSelect={setSelectedComplexId}
                  listing={listingIndex.complexes?.[String(item.complex_id)]}
                />
              ))}
            </div>
          </section>
        )}

        {/* 섹션 3: 뉴스 하이라이트 */}
        <section>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-gray-200">뉴스 하이라이트 (impact {NEWS_HIGHLIGHT_MIN_IMPACT}+)</h2>
            <button
              className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
              onClick={() => navigate('/news')}
            >
              전체 보기 →
            </button>
          </div>
          {news.length === 0 ? (
            <div className="card text-center py-6">
              <p className="text-sm text-gray-500">impact {NEWS_HIGHLIGHT_MIN_IMPACT}점 이상 뉴스가 없습니다.</p>
              <button
                className="mt-2 text-xs text-blue-400 hover:text-blue-300 transition-colors"
                onClick={() => navigate('/news')}
              >
                뉴스 보기 →
              </button>
            </div>
          ) : (
            <div className="card space-y-2.5">
              {news.map(item => (
                <NewsHighlightCard key={item.id} item={item} />
              ))}
            </div>
          )}
        </section>
      </div>
    </>
  )
}
