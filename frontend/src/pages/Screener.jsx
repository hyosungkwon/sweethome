import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { getListingsIndex, listingSourceLabel } from '../api/listings'
import { buildScreenerRows, filterRows, sortRows, toCsv } from '../utils/screenerRows'

const SORT_OPTIONS = [
  { key: 'gap_asc', label: '갭 낮은순' },
  { key: 'gap_desc', label: '갭 높은순' },
  { key: 'ratio_desc', label: '전세가율 높은순' },
  { key: 'asking_asc', label: '매매 낮은순' },
  { key: 'asking_desc', label: '매매 높은순' },
  { key: 'yield_desc', label: '월세 수익률순' },
]

const FILTER_OPTIONS = [
  { key: 'all', label: '전체' },
  { key: 'fav', label: '관심' },
  { key: 'jeonse_ok', label: '전세 표본 충족' },
  { key: 'bargain', label: '급매 있음' },
  { key: 'cut', label: '호가 인하' },
]

function formatEok(manwon) {
  if (manwon == null || !Number.isFinite(manwon)) return '—'
  if (Math.abs(manwon) >= 10000) {
    return `${(manwon / 10000).toFixed(1)}억`
  }
  return `${Math.round(manwon).toLocaleString()}만`
}

function formatMonthlyPair(deposit, rent) {
  if (deposit == null || rent == null) return null
  const depStr = deposit >= 10000
    ? `${(deposit / 10000).toFixed(1)}억`
    : `${Math.round(deposit).toLocaleString()}`
  return `${depStr}/${Math.round(rent)}`
}

function formatChangeSummary(row) {
  const parts = []
  if (row.bargain_count > 0) parts.push(`급매 ${row.bargain_count}`)
  if (row.cut_count > 0) parts.push(`인하 ${row.cut_count}`)
  if (row.new_count > 0) parts.push(`신규 ${row.new_count}`)
  if (row.removed_count > 0) parts.push(`소멸 ${row.removed_count}`)
  return parts.length > 0 ? parts.join(' · ') : '변동 없음'
}

export default function Screener() {
  const navigate = useNavigate()
  const [listingsIndex, setListingsIndex] = useState(null)
  const [loading, setLoading] = useState(true)
  const [sortKey, setSortKey] = useState('gap_asc')
  const [filterKey, setFilterKey] = useState('all')
  const [favoriteIds, setFavoriteIds] = useState(null)
  const [watchlistAvailable, setWatchlistAvailable] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    getListingsIndex()
      .then(data => {
        if (!cancelled) setListingsIndex(data)
      })
      .catch(() => {
        if (!cancelled) setListingsIndex({ available: false, complexes: {} })
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    let cancelled = false
    api.getWatchlist()
      .then(items => {
        if (cancelled) return
        if (Array.isArray(items)) {
          setFavoriteIds(new Set(items.map(item => String(item.complex_id))))
          setWatchlistAvailable(true)
        } else {
          setFavoriteIds(null)
          setWatchlistAvailable(false)
        }
      })
      .catch(() => {
        if (cancelled) return
        setFavoriteIds(null)
        setWatchlistAvailable(false)
      })
    return () => { cancelled = true }
  }, [])

  const { rows: allRows, summary } = useMemo(
    () => buildScreenerRows(listingsIndex),
    [listingsIndex]
  )

  const displayedRows = useMemo(() => {
    const filtered = filterRows(allRows, filterKey, watchlistAvailable ? favoriteIds : null)
    return sortRows(filtered, sortKey)
  }, [allRows, filterKey, favoriteIds, watchlistAvailable, sortKey])

  function handleExportCsv() {
    const csv = toCsv(displayedRows)
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const dateTag = summary.as_of || new Date().toISOString().slice(0, 10)
    const a = document.createElement('a')
    a.href = url
    a.download = `sweethome-screener-${dateTag}.csv`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  const hasData = !loading && allRows.length > 0

  return (
    <div className="space-y-4 sm:space-y-5">
      {/* 헤더 */}
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div className="min-w-0">
          <h1 className="text-lg sm:text-xl font-bold text-gray-100">
            기흥구 24단지 통합 스크리너 (84㎡)
          </h1>
          <p className="text-xs sm:text-sm text-gray-400 mt-0.5">
            매매·전세·월세 호가 기준 비교 · {listingSourceLabel(summary.source, { collectedAt: summary.collected_at, refDate: summary.ref_date })}
            {summary.collected_at ? ` · 수집 ${summary.collected_at}` : ''}
          </p>
        </div>
        <button
          type="button"
          onClick={handleExportCsv}
          disabled={displayedRows.length === 0}
          className="min-h-[44px] px-3.5 py-2 rounded-lg border border-gray-700 bg-gray-800 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed text-xs sm:text-sm font-medium text-gray-100 transition-colors whitespace-nowrap"
        >
          CSV 내보내기 ({displayedRows.length})
        </button>
      </div>

      {/* 상단 요약 3칸 */}
      <div className="grid grid-cols-3 gap-2 sm:gap-3">
        <div className="card p-2.5 sm:p-4 min-w-0">
          <p className="text-xs text-gray-400 truncate">대상 단지</p>
          <p className="text-base sm:text-xl font-bold text-gray-100 tabular-nums mt-1">
            {summary.total_count}단지
          </p>
          <p className="text-xs text-gray-400 truncate mt-0.5 tabular-nums">
            표본 충족 {summary.jeonse_valid_count}
          </p>
        </div>
        <div className="card p-2.5 sm:p-4 min-w-0">
          <p className="text-xs text-gray-400 truncate">전세가율 중위</p>
          <p className="text-base sm:text-xl font-bold text-emerald-400 tabular-nums mt-1">
            {summary.median_jeonse_ratio_pct != null ? `${summary.median_jeonse_ratio_pct}%` : '—'}
          </p>
          <p className="text-xs text-gray-400 truncate mt-0.5">
            호가 · 3건+
          </p>
        </div>
        <div className="card p-2.5 sm:p-4 min-w-0">
          <p className="text-xs text-gray-400 truncate">갭 중위</p>
          <p className="text-base sm:text-xl font-bold text-orange-400 tabular-nums mt-1">
            {summary.median_gap_manwon != null ? formatEok(summary.median_gap_manwon) : '—'}
          </p>
          <p className="text-xs text-gray-400 truncate mt-0.5">
            매매−전세
          </p>
        </div>
      </div>

      {/* 정렬(6종) & 필터(5종) — 44px 터치 타깃 */}
      <div className="card space-y-3">
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-gray-400">정렬</p>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="정렬 기준">
            {SORT_OPTIONS.map(opt => {
              const active = sortKey === opt.key
              return (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setSortKey(opt.key)}
                  aria-pressed={active}
                  className={`min-h-[44px] px-3 py-2 rounded-lg text-xs font-medium border transition-colors whitespace-nowrap ${
                    active
                      ? 'bg-blue-600 border-blue-500 text-white'
                      : 'bg-gray-800 border-gray-700 text-gray-200 hover:bg-gray-700'
                  }`}
                >
                  {opt.label}
                </button>
              )
            })}
          </div>
        </div>

        <div className="pt-2.5 border-t border-gray-800 space-y-1.5">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <p className="text-xs font-medium text-gray-400">필터</p>
            <p className="text-xs text-gray-400 tabular-nums">
              표시 <span className="text-gray-100 font-semibold">{displayedRows.length}</span> / {allRows.length}단지
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="필터 조건">
            {FILTER_OPTIONS.map(opt => {
              const active = filterKey === opt.key
              const label = opt.key === 'fav' && !watchlistAvailable ? '관심 6단지' : opt.label
              return (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setFilterKey(opt.key)}
                  aria-pressed={active}
                  className={`min-h-[44px] px-3 py-2 rounded-lg text-xs font-medium border transition-colors whitespace-nowrap ${
                    active
                      ? 'bg-emerald-700 border-emerald-600 text-white'
                      : 'bg-gray-800 border-gray-700 text-gray-200 hover:bg-gray-700'
                  }`}
                >
                  {label}
                </button>
              )
            })}
          </div>
        </div>
      </div>

      {/* 로딩 / 빈 상태 / 데이터 목록 */}
      {loading ? (
        <div className="card text-center py-10 text-sm text-gray-400">
          24단지 호가 데이터를 불러오는 중...
        </div>
      ) : !hasData ? (
        <div className="card text-center py-10 space-y-2">
          <p className="text-sm text-gray-200">
            이 지역 단지 데이터가 아직 없습니다 — 07:05 수집 후 채워집니다.
          </p>
        </div>
      ) : displayedRows.length === 0 ? (
        <div className="card text-center py-10 space-y-3">
          <p className="text-sm text-gray-200">선택한 필터 조건에 맞는 단지가 없습니다.</p>
          <button
            type="button"
            onClick={() => setFilterKey('all')}
            className="min-h-[44px] px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors"
          >
            전체 단지 보기
          </button>
        </div>
      ) : (
        <div className="card p-0 overflow-hidden">
          {/* 390px 미만~639px: 2~3줄 카드 리스트 (가로 넘침 0) */}
          <ul className="sm:hidden divide-y divide-gray-800/80" data-testid="screener-mobile-list">
            {displayedRows.map(row => {
              const isFav = watchlistAvailable && favoriteIds?.has(row.id)
              const monthlyPair = formatMonthlyPair(row.monthly_deposit, row.monthly_rent)
              const line3Parts = []
              if (monthlyPair) line3Parts.push(`월세 ${monthlyPair}`)
              if (row.monthly_yield_pct != null) line3Parts.push(`수익률 ${row.monthly_yield_pct}%`)
              if (row.bargain_count > 0) line3Parts.push(`급매 ${row.bargain_count}`)
              if (row.cut_count > 0) line3Parts.push(`인하 ${row.cut_count}`)
              if (row.tx_reason) line3Parts.push(row.tx_reason)

              return (
                <li key={row.id}>
                  <button
                    type="button"
                    onClick={() => navigate(`/complex/${row.id}`)}
                    className="w-full text-left px-3.5 py-3 min-h-[44px] hover:bg-gray-800/40 active:bg-gray-800/60 transition-colors space-y-1"
                  >
                    {/* 1줄: 단지명 + 즐겨찾기 별 */}
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-gray-100 truncate min-w-0">
                        {row.complex_name}
                      </span>
                      <div className="flex items-center gap-1.5 flex-shrink-0">
                        {row.watch && (
                          <span className="px-1.5 py-0.5 text-xs rounded bg-gray-800 border border-gray-700 text-blue-300">
                            역세권
                          </span>
                        )}
                        {watchlistAvailable && (
                          <span
                            aria-label={isFav ? '관심 단지' : '일반 단지'}
                            className={`text-sm leading-none ${isFav ? 'text-amber-300' : 'text-gray-400'}`}
                          >
                            {isFav ? '★' : '☆'}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* 2줄: 매매 · 전세 · 갭 · 전세가율 (표본 부족 시 — + 사유) */}
                    <p className="text-xs text-gray-300 tabular-nums leading-relaxed break-words">
                      매매 <span className="text-gray-100 font-medium">{formatEok(row.median_asking)}</span>
                      {' · '}
                      전세 <span className="text-gray-100 font-medium">{formatEok(row.jeonse_median)}</span>
                      {' · '}
                      갭 <span className={row.gap_manwon != null ? 'text-orange-400 font-medium' : 'text-gray-400'}>
                        {formatEok(row.gap_manwon)}
                      </span>
                      {' · '}
                      {row.jeonse_ratio_pct != null ? (
                        <>전세가율 <span className="text-emerald-400 font-semibold">{row.jeonse_ratio_pct}%</span></>
                      ) : (
                        <span className="text-gray-400">전세가율 — ({row.jeonse_reason || '표본 부족'})</span>
                      )}
                    </p>

                    {/* 3줄: 월세 · 수익률 · 급매 (있는 항목만 표시) */}
                    {line3Parts.length > 0 && (
                      <p className="text-xs text-gray-400 tabular-nums leading-snug break-words">
                        {line3Parts.join(' · ')}
                      </p>
                    )}
                  </button>
                </li>
              )
            })}
          </ul>

          {/* 640px 이상: 11컬럼 비교 표 (sticky 없음) */}
          <div className="hidden sm:block overflow-x-auto" data-testid="screener-desktop-table">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800 bg-gray-900">
                  <th className="text-left py-2.5 px-3 font-medium">단지</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">매매</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">전세</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">갭</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">전세가율</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">월세</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">수익률</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">실거래 3M</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">괴리</th>
                  <th className="text-right py-2.5 px-2 font-medium whitespace-nowrap">변동</th>
                  <th className="text-right py-2.5 px-3 font-medium whitespace-nowrap">기준일</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/70">
                {displayedRows.map(row => {
                  const isFav = watchlistAvailable && favoriteIds?.has(row.id)
                  const monthlyPair = formatMonthlyPair(row.monthly_deposit, row.monthly_rent)
                  return (
                    <tr
                      key={row.id}
                      onClick={() => navigate(`/complex/${row.id}`)}
                      className="cursor-pointer hover:bg-gray-800/40 transition-colors"
                    >
                      <td className="py-2.5 px-3 text-gray-100 font-medium">
                        <div className="flex items-center gap-1.5 min-w-0">
                          {watchlistAvailable && (
                            <span
                              aria-label={isFav ? '관심 단지' : '일반 단지'}
                              className={`flex-shrink-0 ${isFav ? 'text-amber-300' : 'text-gray-400'}`}
                            >
                              {isFav ? '★' : '☆'}
                            </span>
                          )}
                          <span className="truncate max-w-[160px]">{row.complex_name}</span>
                        </div>
                      </td>
                      <td className="py-2.5 px-2 text-right text-gray-200 whitespace-nowrap">
                        {formatEok(row.median_asking)}
                      </td>
                      <td className="py-2.5 px-2 text-right">
                        {row.jeonse_median != null ? (
                          <span className="text-gray-200 whitespace-nowrap">{formatEok(row.jeonse_median)}</span>
                        ) : (
                          <div className="text-gray-400">
                            <span>—</span>
                            {row.jeonse_reason && (
                              <p className="text-xs text-gray-400 leading-tight">{row.jeonse_reason}</p>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right whitespace-nowrap">
                        {row.gap_manwon != null ? (
                          <span className="font-semibold text-orange-400">{formatEok(row.gap_manwon)}</span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right whitespace-nowrap">
                        {row.jeonse_ratio_pct != null ? (
                          <span className="font-semibold text-emerald-400">{row.jeonse_ratio_pct}%</span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right">
                        {monthlyPair ? (
                          <span className="text-gray-200 whitespace-nowrap">{monthlyPair}</span>
                        ) : (
                          <div className="text-gray-400">
                            <span>—</span>
                            {row.monthly_reason && (
                              <p className="text-xs text-gray-400 leading-tight">{row.monthly_reason}</p>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right whitespace-nowrap">
                        {row.monthly_yield_pct != null ? (
                          <span className="text-blue-300 font-medium">{row.monthly_yield_pct}%</span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right">
                        {row.tx_median_3m != null ? (
                          <span className="text-gray-200 whitespace-nowrap">{formatEok(row.tx_median_3m)}</span>
                        ) : (
                          <div className="text-gray-400">
                            <span>—</span>
                            {row.tx_reason && (
                              <p className="text-xs text-gray-400 leading-tight">{row.tx_reason}</p>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right whitespace-nowrap">
                        {row.ask_gap_pct != null ? (
                          <span className={row.ask_gap_pct <= 0 ? 'text-emerald-400 font-medium' : 'text-gray-300'}>
                            {row.ask_gap_pct > 0 ? '+' : ''}{row.ask_gap_pct}%
                          </span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-2 text-right text-gray-300 whitespace-nowrap">
                        {formatChangeSummary(row)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-gray-400 whitespace-nowrap">
                        {row.as_of ? row.as_of.slice(5) : '—'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 산출 기준 각주 */}
      <p className="text-xs text-gray-400 leading-relaxed">
        ※ 모든 호가 지표는 네이버 부동산 84㎡ 등록 매물 기준이며 실거래 전세와 분리됩니다.
        표본 3건 미만은 추정하지 않고 — 로 표시하며, 월세 수익률은 보증금을 제외한 연환산 월세(월세×12÷매매 중위) 기준입니다.
      </p>
    </div>
  )
}
