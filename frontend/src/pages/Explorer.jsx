import { useState, useCallback, useMemo, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import RegionSelector from '../components/RegionSelector'
import ComplexCard from '../components/ComplexCard'
import ComplexDetailModal from '../components/ComplexDetailModal'
import { api, IS_STATIC_MODE } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import {
  REGION_RULE_LIST,
  formatPrice,
  getAffordability,
  getProfileMaxBudget,
} from '../constants/regionRules'

const PERIOD_OPTIONS = [
  { label: '3개월',  months: 3 },
  { label: '6개월',  months: 6 },
  { label: '1년',    months: 12 },
  { label: '2년',    months: 24 },
  { label: '3년',    months: 36 },
]

function Spinner({ size = 'md' }) {
  const cls = size === 'sm' ? 'w-4 h-4' : size === 'lg' ? 'w-8 h-8' : 'w-5 h-5'
  return (
    <svg className={`${cls} animate-spin text-blue-500`} fill="none" viewBox="0 0 24 24">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
    </svg>
  )
}

export default function Explorer() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { profile, openProfileModal } = useProfile()

  const initialBudgetOnly = searchParams.get('budget') === '1'
  const [mode, setMode] = useState(initialBudgetOnly ? 'search' : 'region') // 'search' | 'region'

  // 전역 검색 & 예산 필터 상태
  const [globalQuery, setGlobalQuery] = useState('')
  const [districtFilter, setDistrictFilter] = useState('')
  const [budgetOnly, setBudgetOnly] = useState(initialBudgetOnly)
  const [sortBy, setSortBy] = useState('price_desc') // 'price_desc' | 'price_asc' | 'year_desc'
  const [globalResults, setGlobalResults] = useState([])
  const [loadingGlobal, setLoadingGlobal] = useState(false)

  // 동 단위 지역 탐색 상태
  const [viewDong, setViewDong] = useState(null)
  const [selectedDongs, setSelectedDongs] = useState([])
  const [dongComplexes, setDongComplexes] = useState([])
  const [dongQuery, setDongQuery] = useState('')
  const [loadingDong, setLoadingDong] = useState(false)

  // 로컬 API 수집 상태
  const [months, setMonths] = useState(12)
  const [collectState, setCollectState] = useState(null)
  const [error, setError] = useState(null)
  const [selectedComplexId, setSelectedComplexId] = useState(null)

  const hasProfile = profile.annual_income > 0
  const maxBudget = useMemo(() => getProfileMaxBudget(profile), [profile])

  // 전역 검색/예산 필터 자동 로드
  useEffect(() => {
    if (mode !== 'search') return
    let cancelled = false
    const timer = setTimeout(async () => {
      setLoadingGlobal(true)
      setError(null)
      try {
        const list = await api.searchComplexes({
          q: globalQuery.trim(),
          lawd_cd: districtFilter,
          max_price: budgetOnly && hasProfile && maxBudget > 0 ? maxBudget : undefined,
          limit: 120,
        })
        if (!cancelled) setGlobalResults(list)
      } catch (e) {
        if (!cancelled) setError(e.message)
      } finally {
        if (!cancelled) setLoadingGlobal(false)
      }
    }, 180)
    return () => { cancelled = true; clearTimeout(timer) }
  }, [mode, globalQuery, districtFilter, budgetOnly, hasProfile, maxBudget])

  async function loadComplexes(dong) {
    if (!dong) { setDongComplexes([]); return }
    setLoadingDong(true)
    setError(null)
    try {
      const data = await api.getComplexesByDong(dong.dong_code)
      setDongComplexes(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoadingDong(false)
    }
  }

  const handleViewDong = useCallback((dong) => {
    setViewDong(dong)
    setDongQuery('')
    setCollectState(null)
    loadComplexes(dong)
  }, [])

  const handleSelectionChange = useCallback((dongs) => {
    setSelectedDongs(dongs)
  }, [])

  async function handleCollect() {
    if (selectedDongs.length === 0) return
    setError(null)
    const total = selectedDongs.length
    const results = []
    setCollectState({ progress: 0, total, results: [], done: false })

    for (let i = 0; i < selectedDongs.length; i++) {
      const dong = selectedDongs[i]
      setCollectState(prev => ({ ...prev, progress: i + 1, currentDong: dong.dong }))
      try {
        const res = await api.collectTransactions(dong.dong_code, months)
        results.push({ dong: dong.dong, collected: res.collected, error: false })
      } catch (e) {
        results.push({ dong: dong.dong, collected: 0, error: true, msg: e.message })
      }
    }

    const totalCollected = results.reduce((s, r) => s + r.collected, 0)
    setCollectState({ progress: total, total, results, done: true, totalCollected })

    if (viewDong) loadComplexes(viewDong)
  }

  // 결과 필터링 + 정렬
  const displayedComplexes = useMemo(() => {
    let list = mode === 'search' ? globalResults : dongComplexes
    if (mode === 'region' && dongQuery.trim()) {
      const q = dongQuery.trim().toLowerCase()
      list = list.filter(c => (c.name || '').toLowerCase().includes(q))
    }
    if (budgetOnly && hasProfile) {
      list = list.filter(c => {
        const aff = getAffordability(c.recent_price, c.dong_code, profile)
        return aff === 'ok' || aff === 'tight'
      })
    }
    const sorted = [...list]
    if (sortBy === 'price_desc') sorted.sort((a, b) => (b.recent_price || 0) - (a.recent_price || 0))
    else if (sortBy === 'price_asc') sorted.sort((a, b) => (a.recent_price || Infinity) - (b.recent_price || Infinity))
    else if (sortBy === 'year_desc') sorted.sort((a, b) => (b.build_year || 0) - (a.build_year || 0))
    return sorted
  }, [mode, globalResults, dongComplexes, dongQuery, budgetOnly, hasProfile, profile, sortBy])

  const isCollecting = collectState && !collectState.done
  const loading = mode === 'search' ? loadingGlobal : loadingDong

  function handleBudgetToggle() {
    if (!hasProfile) {
      openProfileModal()
      return
    }
    const next = !budgetOnly
    setBudgetOnly(next)
    if (next) {
      setMode('search')
      setSearchParams({ budget: '1' })
    } else {
      setSearchParams({})
    }
  }

  return (
    <>
      {selectedComplexId && (
        <ComplexDetailModal
          complexId={selectedComplexId}
          onClose={() => setSelectedComplexId(null)}
        />
      )}
      <div className="space-y-4 sm:space-y-5">
        <div className="flex items-start justify-between gap-3 flex-wrap">
          <div>
            <h1 className="text-lg sm:text-xl font-bold text-gray-100">지역 탐색</h1>
            <p className="text-xs sm:text-sm text-gray-500 mt-0.5">성남시 · 용인시 아파트 실거래가 조회</p>
          </div>
          {/* 탐색 모드 스위처 */}
          <div className="grid grid-cols-2 gap-1 p-1 bg-gray-900 border border-gray-800 rounded-xl w-full sm:w-auto">
            <button
              type="button"
              onClick={() => setMode('search')}
              className={`px-3.5 py-2 sm:py-1.5 text-xs font-medium rounded-lg transition-colors ${
                mode === 'search' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              🔍 전체 검색 · 예산필터
            </button>
            <button
              type="button"
              onClick={() => setMode('region')}
              className={`px-3.5 py-2 sm:py-1.5 text-xs font-medium rounded-lg transition-colors ${
                mode === 'region' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              🗺️ 시·구·동 선택
            </button>
          </div>
        </div>

        {/* 모드 1: 전역 검색 + 구 필터 + 예산 필터 */}
        {mode === 'search' && (
          <div className="card space-y-3">
            <div className="flex items-center gap-2 px-3 py-2 rounded-lg border border-gray-700 bg-gray-800 focus-within:border-blue-500 transition-colors">
              <svg className="w-4 h-4 text-gray-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                  d="M21 21l-4.35-4.35M17 11A6 6 0 111 11a6 6 0 0116 0z" />
              </svg>
              <input
                type="search"
                value={globalQuery}
                onChange={e => setGlobalQuery(e.target.value)}
                placeholder="단지명 또는 도로명 검색 (예: 래미안, 판교, 동천)"
                className="flex-1 bg-transparent text-base sm:text-sm text-gray-100 placeholder-gray-500 outline-none"
              />
              {globalQuery && (
                <button
                  type="button"
                  onClick={() => setGlobalQuery('')}
                  className="text-xs px-2 py-0.5 text-gray-400 hover:text-gray-200 bg-gray-700 rounded"
                >
                  초기화
                </button>
              )}
            </div>

            {/* 구별 빠른 필터 칩 */}
            <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5 sm:flex-wrap">
              <button
                type="button"
                onClick={() => setDistrictFilter('')}
                className={`flex-shrink-0 px-3 py-1.5 rounded-full text-xs border transition-colors ${
                  districtFilter === ''
                    ? 'bg-blue-600 border-blue-600 text-white font-medium'
                    : 'bg-gray-800 border-gray-700 text-gray-400 hover:text-gray-200'
                }`}
              >
                전체 6개 구
              </button>
              {REGION_RULE_LIST.map(r => (
                <button
                  type="button"
                  key={r.code}
                  onClick={() => setDistrictFilter(r.code)}
                  className={`flex-shrink-0 px-3 py-1.5 rounded-full text-xs border transition-colors whitespace-nowrap ${
                    districtFilter === r.code
                      ? 'bg-blue-600 border-blue-600 text-white font-medium'
                      : 'bg-gray-800 border-gray-700 text-gray-400 hover:text-gray-200'
                  }`}
                >
                  {r.shortFullName}
                </button>
              ))}
            </div>

            {/* 예산 필터 토글 */}
            <div className="flex items-center justify-between gap-2 pt-2 border-t border-gray-800 flex-wrap">
              <button
                type="button"
                onClick={handleBudgetToggle}
                className={`flex items-center gap-2 px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  budgetOnly && hasProfile
                    ? 'bg-green-900/30 border-green-600 text-green-400'
                    : 'bg-gray-800 border-gray-700 text-gray-300 hover:border-gray-500'
                }`}
              >
                <span>{budgetOnly && hasProfile ? '✅' : '💰'}</span>
                {hasProfile
                  ? `내 예산 이내만 보기 (최대 ${formatPrice(maxBudget)})`
                  : '내 정보 등록 후 예산 맞춤 필터 켜기'}
              </button>

              <select
                value={sortBy}
                onChange={e => setSortBy(e.target.value)}
                className="px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-xs text-gray-300 focus:outline-none focus:border-blue-500"
              >
                <option value="price_desc">최근 거래가 높은순</option>
                <option value="price_asc">최근 거래가 낮은순</option>
                <option value="year_desc">신축순 (준공연도)</option>
              </select>
            </div>
          </div>
        )}

        {/* 모드 2: 시·구·동 계층 선택 */}
        {mode === 'region' && (
          <>
            <div className="card">
              <RegionSelector
                onViewDong={handleViewDong}
                onSelectionChange={handleSelectionChange}
              />
            </div>

            {/* 로컬 API 전용 수집 컨트롤 (정적 데모에서는 숨김) */}
            {!IS_STATIC_MODE && selectedDongs.length > 0 && (
              <div className="card space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="text-xs text-gray-500 mr-1">수집 기간</span>
                    {PERIOD_OPTIONS.map(opt => (
                      <button
                        type="button"
                        key={opt.months}
                        onClick={() => setMonths(opt.months)}
                        className={`px-3 py-1.5 sm:py-1 rounded-lg text-xs border transition-colors ${
                          months === opt.months
                            ? 'bg-blue-600 border-blue-600 text-white'
                            : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>

                  <button
                    type="button"
                    className="w-full sm:w-auto flex-shrink-0 flex items-center justify-center gap-2 px-4 py-2.5 sm:py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm font-medium rounded-lg transition-colors"
                    onClick={handleCollect}
                    disabled={isCollecting}
                  >
                    {isCollecting ? (
                      <>
                        <Spinner size="sm" />
                        {collectState.currentDong} 수집 중... ({collectState.progress}/{collectState.total})
                      </>
                    ) : (
                      <>
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                            d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                        </svg>
                        {selectedDongs.length}개 동 수집
                      </>
                    )}
                  </button>
                </div>

                {collectState && (
                  <div>
                    <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-blue-600 rounded-full transition-all duration-300"
                        style={{ width: `${(collectState.progress / collectState.total) * 100}%` }}
                      />
                    </div>
                    {collectState.done && (
                      <div className="mt-2 space-y-1">
                        <p className="text-xs text-green-400 font-medium">
                          수집 완료 — 총 {collectState.totalCollected}건 신규 추가
                          {collectState.totalCollected === 0 && ' (이미 수집된 데이터이거나 해당 기간 거래 없음)'}
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {collectState.results.map((r, i) => (
                            <span
                              key={i}
                              className={`px-2 py-0.5 text-xs rounded border ${
                                r.error
                                  ? 'bg-red-900/30 border-red-800 text-red-400'
                                  : r.collected > 0
                                    ? 'bg-green-900/30 border-green-800 text-green-400'
                                    : 'bg-gray-800 border-gray-700 text-gray-500'
                              }`}
                            >
                              {r.dong} {r.error ? '오류' : `${r.collected}건`}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* 동 내 필터/정렬 */}
            {!loadingDong && dongComplexes.length > 0 && (
              <div className="flex flex-col sm:flex-row gap-2">
                <div className="flex-1 flex items-center gap-2 px-3 py-2 rounded-lg border border-gray-700 bg-gray-900">
                  <svg className="w-4 h-4 text-gray-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                      d="M21 21l-4.35-4.35M17 11A6 6 0 111 11a6 6 0 0116 0z" />
                  </svg>
                  <input
                    type="search"
                    value={dongQuery}
                    onChange={e => setDongQuery(e.target.value)}
                    placeholder={`${viewDong?.dong || ''} 단지명 필터`}
                    className="flex-1 bg-transparent text-base sm:text-sm text-gray-200 placeholder-gray-500 outline-none"
                  />
                </div>
                <div className="flex items-center gap-2">
                  {hasProfile && (
                    <button
                      type="button"
                      onClick={() => setBudgetOnly(v => !v)}
                      className={`px-3 py-2 rounded-lg text-xs border transition-colors whitespace-nowrap ${
                        budgetOnly
                          ? 'bg-green-900/30 border-green-600 text-green-400'
                          : 'bg-gray-900 border-gray-700 text-gray-400'
                      }`}
                    >
                      {budgetOnly ? '✅ 예산 이내' : '💰 예산 필터'}
                    </button>
                  )}
                  <select
                    value={sortBy}
                    onChange={e => setSortBy(e.target.value)}
                    className="flex-1 sm:flex-none px-2.5 py-2 bg-gray-900 border border-gray-700 rounded-lg text-xs text-gray-300"
                  >
                    <option value="price_desc">고가순</option>
                    <option value="price_asc">저가순</option>
                    <option value="year_desc">신축순</option>
                  </select>
                </div>
              </div>
            )}
          </>
        )}

        {error && (
          <div className="flex items-center gap-2 px-4 py-3 bg-red-900/30 border border-red-700 rounded-lg text-red-400 text-sm">
            {error}
          </div>
        )}

        {/* 로딩 */}
        {loading && (
          <div className="flex items-center justify-center py-14">
            <Spinner size="lg" />
            <span className="ml-3 text-sm text-gray-400">단지 목록 불러오는 중...</span>
          </div>
        )}

        {/* 지역 모드 빈 상태 */}
        {!loading && mode === 'region' && !viewDong && (
          <div className="card text-center py-10 space-y-2">
            <p className="text-sm text-gray-400">위에서 시 · 구 · 동을 선택해 단지를 조회하세요.</p>
            <p className="text-xs text-gray-500">
              또는 상단 <strong className="text-blue-400">전체 검색 · 예산필터</strong> 탭에서 바로 검색할 수 있습니다.
            </p>
          </div>
        )}

        {!loading && mode === 'region' && viewDong && dongComplexes.length === 0 && !error && (
          <div className="card flex flex-col items-center justify-center py-12 text-center">
            <p className="text-gray-400 text-sm">{viewDong.dong}의 실거래 데이터가 아직 없습니다.</p>
            <p className="text-gray-500 text-xs mt-1">
              {IS_STATIC_MODE
                ? '스냅샷에 거래 이력이 없는 지역입니다. 다른 동을 선택해 보세요.'
                : '위에서 기간을 선택 후 "수집" 버튼을 눌러 실거래가를 가져오세요.'}
            </p>
          </div>
        )}

        {/* 결과 카운트 + 카드 그리드 */}
        {!loading && (mode === 'search' || (mode === 'region' && dongComplexes.length > 0)) && (
          <>
            <div className="flex items-center justify-between text-xs sm:text-sm text-gray-400">
              <span>
                {mode === 'region' && viewDong ? `${viewDong.dong} · ` : ''}
                <strong className="text-blue-400">{displayedComplexes.length}개</strong> 단지
                {budgetOnly && hasProfile ? ' (예산 매수가능/빠듯 기준)' : ''}
              </span>
            </div>

            {displayedComplexes.length === 0 ? (
              <div className="card flex flex-col items-center justify-center py-12 text-center">
                <p className="text-gray-400 text-sm">조건에 맞는 단지가 없습니다.</p>
                {budgetOnly && (
                  <button
                    type="button"
                    onClick={() => setBudgetOnly(false)}
                    className="mt-2 text-xs text-blue-400 hover:underline"
                  >
                    예산 필터 해제하기
                  </button>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
                {displayedComplexes.map(c => (
                  <ComplexCard
                    key={c.id}
                    complex={c}
                    onSelect={setSelectedComplexId}
                    showRegion={mode === 'search'}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </>
  )
}
