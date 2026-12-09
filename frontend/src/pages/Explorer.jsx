import { useState, useCallback, useMemo, useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import RegionSelector from '../components/RegionSelector'
import ComplexCard from '../components/ComplexCard'
import ComplexDetailModal from '../components/ComplexDetailModal'
import { api, IS_STATIC_MODE } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import {
  REGION_RULE_LIST,
  calcBudgetForRule,
  formatPrice,
  getAffordability,
  getProfileMaxBudget,
  getRegionRule,
} from '../constants/regionRules'

export const SAVED_FILTER_KEY = 'sweethome_saved_filter_v1'

const PERIOD_OPTIONS = [
  { label: '3개월', months: 3 },
  { label: '6개월', months: 6 },
  { label: '1년', months: 12 },
  { label: '2년', months: 24 },
  { label: '3년', months: 36 },
]

const AREA_PRESETS = [
  { key: '', label: '전체 평형' },
  { key: '50-65', label: '59㎡대' },
  { key: '70-80', label: '74㎡대' },
  { key: '80-90', label: '84㎡대' },
  { key: '90-140', label: '100㎡+' },
]

function parseAreaRange(areaStr) {
  if (!areaStr) return null
  const [minS, maxS] = String(areaStr).split('-')
  const min = parseFloat(minS)
  const max = parseFloat(maxS)
  if (isNaN(min) && isNaN(max)) return null
  return { min: isNaN(min) ? 0 : min, max: isNaN(max) ? 9999 : max }
}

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

  const hasInitialQuery = [
    'budget', 'lawd', 'area', 'priceMax', 'ltv', 'discountMin', 'builtAfter', 'walkMax', 'jeonseMin', 'q', 'sort',
  ].some(k => searchParams.has(k))

  const [mode, setMode] = useState(hasInitialQuery ? 'search' : 'region')

  // B-4 URL 쿼리 DSL 상태
  const [globalQuery, setGlobalQuery] = useState(searchParams.get('q') || '')
  const [districtFilter, setDistrictFilter] = useState(searchParams.get('lawd') || '')
  const [areaFilter, setAreaFilter] = useState(searchParams.get('area') || '')
  const [priceMax, setPriceMax] = useState(searchParams.get('priceMax') || '')
  const [budgetOnly, setBudgetOnly] = useState(searchParams.get('budget') === '1' || searchParams.get('ltv') === 'auto')
  const [discountMin, setDiscountMin] = useState(searchParams.get('discountMin') || '')
  const [builtAfter, setBuiltAfter] = useState(searchParams.get('builtAfter') || '')
  const [walkMax, setWalkMax] = useState(searchParams.get('walkMax') || '')
  const [jeonseMin, setJeonseMin] = useState(searchParams.get('jeonseMin') || '')
  const [sortBy, setSortBy] = useState(searchParams.get('sort') || 'price_desc')

  const [filterDrawerOpen, setFilterDrawerOpen] = useState(false)
  const [savedToast, setSavedToast] = useState('')
  const [globalResults, setGlobalResults] = useState([])
  const [loadingGlobal, setLoadingGlobal] = useState(false)
  const [complexProfiles, setComplexProfiles] = useState({})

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
  const maxBudgetAll = useMemo(() => getProfileMaxBudget(profile), [profile])

  // 선택된 구(또는 전체) 기준 프로필 최대 매수가 (A-3 LTV·한도캡·스트레스DSR 반영)
  const districtMaxBudget = useMemo(() => {
    if (!hasProfile) return 0
    if (!districtFilter) return maxBudgetAll
    const rule = getRegionRule(districtFilter)
    return calcBudgetForRule({
      cash: profile.cash || 0,
      annualIncome: profile.annual_income,
      existingMonthly: profile.existing_monthly || 0,
      isNoHome: profile.is_no_home ?? true,
      interestRate: profile.interest_rate || 3.5,
      loanPeriod: profile.loan_period || 30,
      rule,
      dsrCap: 0.40,
      includeClosingCost: true,
    }).maxPrice
  }, [hasProfile, districtFilter, maxBudgetAll, profile])

  // B-5 단지 메타 프로필 로드
  useEffect(() => {
    api.getComplexProfiles().then(setComplexProfiles).catch(() => {})
  }, [])

  // URL 쿼리 동기화 (search 모드일 때 새로고침·공유 재현 가능)
  useEffect(() => {
    if (mode !== 'search') return
    const next = new URLSearchParams()
    if (globalQuery.trim()) next.set('q', globalQuery.trim())
    if (districtFilter) next.set('lawd', districtFilter)
    if (areaFilter) next.set('area', areaFilter)
    if (priceMax) next.set('priceMax', priceMax)
    if (budgetOnly) next.set('ltv', 'auto')
    if (discountMin) next.set('discountMin', discountMin)
    if (builtAfter) next.set('builtAfter', builtAfter)
    if (walkMax) next.set('walkMax', walkMax)
    if (jeonseMin) next.set('jeonseMin', jeonseMin)
    if (sortBy && sortBy !== 'price_desc') next.set('sort', sortBy)
    setSearchParams(next, { replace: true })
  }, [
    mode, globalQuery, districtFilter, areaFilter, priceMax,
    budgetOnly, discountMin, builtAfter, walkMax, jeonseMin, sortBy, setSearchParams,
  ])

  // 전역 검색 로드 (클라이언트 측 고급 필터를 위해 충분히 큰 limit 사용)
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
          limit: 1200,
        })
        if (!cancelled) setGlobalResults(list)
      } catch (e) {
        if (!cancelled) setError(e.message)
      } finally {
        if (!cancelled) setLoadingGlobal(false)
      }
    }, 150)
    return () => { cancelled = true; clearTimeout(timer) }
  }, [mode, globalQuery, districtFilter])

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

  // 활성 조건 배지 목록
  const activeBadges = useMemo(() => {
    const arr = []
    if (districtFilter) {
      arr.push({ key: 'lawd', label: getRegionRule(districtFilter).shortFullName, clear: () => setDistrictFilter('') })
    }
    if (areaFilter) {
      const preset = AREA_PRESETS.find(a => a.key === areaFilter)
      arr.push({ key: 'area', label: `면적 ${preset ? preset.label : `${areaFilter}㎡`}`, clear: () => setAreaFilter('') })
    }
    if (priceMax) {
      arr.push({ key: 'priceMax', label: `최대 ${formatPrice(Number(priceMax))}`, clear: () => setPriceMax('') })
    }
    if (budgetOnly) {
      arr.push({ key: 'ltv', label: `LTV·예산 자동${districtMaxBudget > 0 ? ` (${formatPrice(districtMaxBudget)})` : ''}`, clear: () => setBudgetOnly(false) })
    }
    if (discountMin) {
      arr.push({ key: 'discountMin', label: `할인 ${discountMin}%+`, clear: () => setDiscountMin('') })
    }
    if (builtAfter) {
      arr.push({ key: 'builtAfter', label: `${builtAfter}년 이후`, clear: () => setBuiltAfter('') })
    }
    if (walkMax) {
      arr.push({ key: 'walkMax', label: `역 도보 ${walkMax}분 이내`, clear: () => setWalkMax('') })
    }
    if (jeonseMin) {
      arr.push({ key: 'jeonseMin', label: `전세가율 ${jeonseMin}%+`, clear: () => setJeonseMin('') })
    }
    return arr
  }, [districtFilter, areaFilter, priceMax, budgetOnly, districtMaxBudget, discountMin, builtAfter, walkMax, jeonseMin])

  function resetAllFilters() {
    setGlobalQuery('')
    setDistrictFilter('')
    setAreaFilter('')
    setPriceMax('')
    setBudgetOnly(false)
    setDiscountMin('')
    setBuiltAfter('')
    setWalkMax('')
    setJeonseMin('')
    setSortBy('price_desc')
  }

  function handleSaveFilter() {
    const qs = searchParams.toString()
    const summary = activeBadges.map(b => b.label).join(' · ') || '전체 검색'
    localStorage.setItem(SAVED_FILTER_KEY, JSON.stringify({
      query: qs,
      summary,
      savedAt: new Date().toISOString().slice(0, 10),
    }))
    setSavedToast('내 조건이 저장되었습니다 (대시보드에서 바로 열기 가능)')
    setTimeout(() => setSavedToast(''), 2500)
  }

  function handleCopyLink() {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      navigator.clipboard.writeText(window.location.href).catch(() => {})
      setSavedToast('필터 URL이 복사되었습니다')
      setTimeout(() => setSavedToast(''), 2000)
    }
  }

  // 결과 필터링 + 정렬
  const displayedComplexes = useMemo(() => {
    let list = mode === 'search' ? globalResults : dongComplexes
    if (mode === 'region' && dongQuery.trim()) {
      const q = dongQuery.trim().toLowerCase()
      list = list.filter(c => (c.name || '').toLowerCase().includes(q))
    }

    const areaRange = parseAreaRange(areaFilter)
    const pMaxNum = priceMax ? Number(priceMax) : null
    const discMinNum = discountMin ? Number(discountMin) : null
    const builtNum = builtAfter ? Number(builtAfter) : null
    const walkNum = walkMax ? Number(walkMax) : null
    const jeonseNum = jeonseMin ? Number(jeonseMin) : null

    if (areaRange) {
      list = list.filter(c => {
        if (Array.isArray(c.areas) && c.areas.length > 0) {
          return c.areas.some(ea => Number(ea) >= areaRange.min && Number(ea) <= areaRange.max)
        }
        return (c.unit_types || []).some(u => {
          const ea = Number(u.exclusive_area || 0)
          return ea >= areaRange.min && ea <= areaRange.max
        })
      })
    }
    if (pMaxNum && pMaxNum > 0) {
      list = list.filter(c => c.recent_price != null && c.recent_price <= pMaxNum)
    }
    if (budgetOnly && hasProfile) {
      list = list.filter(c => {
        const aff = getAffordability(c.recent_price, c.dong_code, profile)
        return aff === 'ok' || aff === 'tight'
      })
    }
    if (discMinNum != null && !isNaN(discMinNum)) {
      list = list.filter(c => c.discount_pct != null && c.discount_pct >= discMinNum)
    }
    if (builtNum && !isNaN(builtNum)) {
      list = list.filter(c => c.build_year != null && c.build_year >= builtNum)
    }
    if (walkNum && !isNaN(walkNum)) {
      list = list.filter(c => {
        const meta = complexProfiles?.[String(c.id)]
        return meta?.walk_min != null && meta.walk_min <= walkNum
      })
    }
    if (jeonseNum != null && !isNaN(jeonseNum)) {
      list = list.filter(c => c.jeonse_ratio != null && c.jeonse_ratio >= jeonseNum)
    }

    const sorted = [...list]
    if (sortBy === 'discount') sorted.sort((a, b) => (b.discount_pct ?? -999) - (a.discount_pct ?? -999))
    else if (sortBy === 'price_desc') sorted.sort((a, b) => (b.recent_price || 0) - (a.recent_price || 0))
    else if (sortBy === 'price_asc') sorted.sort((a, b) => (a.recent_price || Infinity) - (b.recent_price || Infinity))
    else if (sortBy === 'year_desc') sorted.sort((a, b) => (b.build_year || 0) - (a.build_year || 0))
    else if (sortBy === 'jeonse_desc') sorted.sort((a, b) => (b.jeonse_ratio ?? -1) - (a.jeonse_ratio ?? -1))
    return sorted
  }, [
    mode, globalResults, dongComplexes, dongQuery,
    areaFilter, priceMax, budgetOnly, hasProfile, profile,
    discountMin, builtAfter, walkMax, jeonseMin, complexProfiles, sortBy,
  ])

  const isCollecting = collectState && !collectState.done
  const loading = mode === 'search' ? loadingGlobal : loadingDong

  function handleBudgetToggle() {
    if (!hasProfile) {
      openProfileModal()
      return
    }
    setMode('search')
    setBudgetOnly(v => !v)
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
            <p className="text-xs sm:text-sm text-gray-500 mt-0.5">성남시 · 용인시 아파트 실거래가 및 내 조건 맞춤 필터</p>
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
              🔍 전체 검색 · 조건필터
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

        {/* 모드 1: 전역 검색 + B-4 내 조건 맞춤 필터 */}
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
                placeholder="단지명 또는 도로명 검색 (예: 기흥역, 래미안, 판교)"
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
                  {r.shortFullName} ({profile.is_no_home ?? true ? r.ltvNoHome : r.ltv1Home}%)
                </button>
              ))}
            </div>

            {/* 핵심 액션 바: 지금 살 수 있는 최대가 + 상세 조건 + 정렬 */}
            <div className="flex items-center justify-between gap-2 pt-2 border-t border-gray-800 flex-wrap">
              <div className="flex items-center gap-2 flex-wrap">
                <button
                  type="button"
                  onClick={handleBudgetToggle}
                  className={`flex items-center gap-1.5 px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                    budgetOnly && hasProfile
                      ? 'bg-green-900/30 border-green-600 text-green-400'
                      : 'bg-gray-800 border-gray-700 text-gray-300 hover:border-gray-500'
                  }`}
                >
                  <span>{budgetOnly && hasProfile ? '✅' : '💰'}</span>
                  {hasProfile
                    ? `${districtFilter ? getRegionRule(districtFilter).shortName : '내'} 최대가 ${formatPrice(districtMaxBudget)}`
                    : '내 정보 등록 후 예산 필터'}
                </button>

                <button
                  type="button"
                  onClick={() => setFilterDrawerOpen(v => !v)}
                  className={`flex items-center gap-1.5 px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                    filterDrawerOpen || activeBadges.length > 0
                      ? 'bg-blue-900/30 border-blue-600 text-blue-300'
                      : 'bg-gray-800 border-gray-700 text-gray-300 hover:border-gray-500'
                  }`}
                >
                  ⚙️ 상세 조건 {activeBadges.length > 0 ? `(${activeBadges.length})` : ''}
                </button>
              </div>

              <select
                value={sortBy}
                onChange={e => setSortBy(e.target.value)}
                className="px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-xs text-gray-300 focus:outline-none focus:border-blue-500"
              >
                <option value="price_desc">최근 거래가 높은순</option>
                <option value="price_asc">최근 거래가 낮은순</option>
                <option value="discount">🔥 할인율 높은순 (급매)</option>
                <option value="year_desc">신축순 (준공연도)</option>
                <option value="jeonse_desc">전세가율 높은순</option>
              </select>
            </div>

            {/* 상세 조건 필터 패널 (면적·최대가·할인율·준공연도·역도보·전세가율) */}
            {filterDrawerOpen && (
              <div className="pt-3 border-t border-gray-800 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
                <div>
                  <label className="block text-gray-400 mb-1">전용면적</label>
                  <div className="flex flex-wrap gap-1">
                    {AREA_PRESETS.map(a => (
                      <button
                        type="button"
                        key={a.key}
                        onClick={() => setAreaFilter(a.key)}
                        className={`px-2 py-1 rounded border ${
                          areaFilter === a.key
                            ? 'bg-blue-600/30 border-blue-500 text-blue-300'
                            : 'bg-gray-800 border-gray-700 text-gray-400'
                        }`}
                      >
                        {a.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-gray-400 mb-1">최대 매매가 (만원 · 예: 95000 = 9.5억)</label>
                  <input
                    type="number"
                    inputMode="numeric"
                    step={5000}
                    min={0}
                    placeholder="예: 95000"
                    value={priceMax}
                    onChange={e => setPriceMax(e.target.value)}
                    className="w-full px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-gray-100 focus:outline-none focus:border-blue-500"
                  />
                </div>

                <div>
                  <label className="block text-gray-400 mb-1">직전 3M 대비 최소 할인율 (%)</label>
                  <select
                    value={discountMin}
                    onChange={e => setDiscountMin(e.target.value)}
                    className="w-full px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-gray-200"
                  >
                    <option value="">제한 없음</option>
                    <option value="2">2% 이상 저렴</option>
                    <option value="3">3% 이상 저렴</option>
                    <option value="5">5% 이상 🔥급매만</option>
                  </select>
                </div>

                <div>
                  <label className="block text-gray-400 mb-1">준공연도 (이후)</label>
                  <select
                    value={builtAfter}
                    onChange={e => setBuiltAfter(e.target.value)}
                    className="w-full px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-gray-200"
                  >
                    <option value="">전체</option>
                    <option value="2005">2005년 이후</option>
                    <option value="2010">2010년 이후</option>
                    <option value="2015">2015년 이후</option>
                    <option value="2020">2020년 이후 (신축)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-gray-400 mb-1">역 도보 시간 (메타 등록 단지)</label>
                  <select
                    value={walkMax}
                    onChange={e => setWalkMax(e.target.value)}
                    className="w-full px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-gray-200"
                  >
                    <option value="">제한 없음</option>
                    <option value="5">도보 5분 이내</option>
                    <option value="10">도보 10분 이내</option>
                  </select>
                </div>

                <div>
                  <label className="block text-gray-400 mb-1">최소 전세가율 (% · 전세 수집 시)</label>
                  <input
                    type="number"
                    inputMode="numeric"
                    min={0}
                    max={100}
                    placeholder="예: 60"
                    value={jeonseMin}
                    onChange={e => setJeonseMin(e.target.value)}
                    className="w-full px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-gray-100 focus:outline-none focus:border-blue-500"
                  />
                </div>
              </div>
            )}

            {/* 활성 조건 배지 + 저장/공유/초기화 */}
            {activeBadges.length > 0 && (
              <div className="flex items-center justify-between gap-2 pt-2 border-t border-gray-800/80 flex-wrap">
                <div className="flex items-center gap-1.5 flex-wrap">
                  {activeBadges.map(b => (
                    <span
                      key={b.key}
                      className="inline-flex items-center gap-1 px-2 py-0.5 text-[11px] rounded-full bg-blue-900/30 border border-blue-700/70 text-blue-300"
                    >
                      {b.label}
                      <button type="button" onClick={b.clear} className="hover:text-white ml-0.5">×</button>
                    </span>
                  ))}
                </div>
                <div className="flex items-center gap-1.5 text-[11px]">
                  <button
                    type="button"
                    onClick={handleSaveFilter}
                    className="px-2.5 py-1 rounded-md bg-blue-600/20 border border-blue-700 text-blue-300 hover:bg-blue-600/30"
                  >
                    조건 저장
                  </button>
                  <button
                    type="button"
                    onClick={handleCopyLink}
                    className="px-2.5 py-1 rounded-md bg-gray-800 border border-gray-700 text-gray-300 hover:text-white"
                  >
                    URL 복사
                  </button>
                  <button
                    type="button"
                    onClick={resetAllFilters}
                    className="px-2 py-1 text-gray-500 hover:text-gray-300"
                  >
                    초기화
                  </button>
                </div>
              </div>
            )}
            {savedToast && <p className="text-xs text-green-400">{savedToast}</p>}
          </div>
        )}

        {/* 모드 2: 시·구·동 계층 선택 */}
        {mode === 'region' && (
          <>
            <div className="card space-y-3">
              <RegionSelector
                onViewDong={handleViewDong}
                onSelectionChange={handleSelectionChange}
              />
              <div className="pt-3 border-t border-gray-800 flex items-center justify-between gap-2 flex-wrap">
                <span className="text-xs text-gray-400">
                  기흥구 24단지 84㎡ 매매·전세·월세 호가를 한 표에서 비교
                </span>
                <Link
                  to="/screener"
                  className="inline-flex items-center min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1 text-xs font-medium text-blue-300 hover:text-blue-200 bg-blue-900/20 border border-blue-800/80 rounded-lg transition-colors whitespace-nowrap"
                >
                  단지 표로 보기 →
                </Link>
              </div>
            </div>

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
                    className="w-full sm:w-auto flex-shrink-0 flex items-center justify-center gap-2 px-4 py-2.5 sm:py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium rounded-lg transition-colors"
                    onClick={handleCollect}
                    disabled={isCollecting}
                  >
                    {isCollecting ? (
                      <>
                        <Spinner size="sm" />
                        {collectState.currentDong} 수집 중... ({collectState.progress}/{collectState.total})
                      </>
                    ) : (
                      `${selectedDongs.length}개 동 수집`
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
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {!loadingDong && dongComplexes.length > 0 && (
              <div className="flex flex-col sm:flex-row gap-2">
                <div className="flex-1 flex items-center gap-2 px-3 py-2 rounded-lg border border-gray-700 bg-gray-900">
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
                    <option value="discount">할인율순</option>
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

        {loading && (
          <div className="flex items-center justify-center py-14">
            <Spinner size="lg" />
            <span className="ml-3 text-sm text-gray-400">단지 목록 불러오는 중...</span>
          </div>
        )}

        {!loading && mode === 'region' && !viewDong && (
          <div className="card text-center py-10 space-y-2">
            <p className="text-sm text-gray-400">위에서 시 · 구 · 동을 선택해 단지를 조회하세요.</p>
            <p className="text-xs text-gray-500">
              또는 상단 <strong className="text-blue-400">전체 검색 · 조건필터</strong> 탭에서 바로 검색할 수 있습니다.
            </p>
          </div>
        )}

        {!loading && mode === 'region' && viewDong && dongComplexes.length === 0 && !error && (
          <div className="card flex flex-col items-center justify-center py-12 text-center">
            <p className="text-gray-400 text-sm">{viewDong.dong}의 실거래 데이터가 아직 없습니다.</p>
            <p className="text-gray-500 text-xs mt-1">
              {IS_STATIC_MODE
                ? '스냅샷에 거래 이력이 없는 지역입니다. 매일 07:00 자동 갱신됩니다.'
                : '위에서 기간을 선택 후 "수집" 버튼을 눌러 실거래가를 가져오세요.'}
            </p>
          </div>
        )}

        {!loading && (mode === 'search' || (mode === 'region' && dongComplexes.length > 0)) && (
          <>
            <div className="flex items-center justify-between text-xs sm:text-sm text-gray-400">
              <span>
                {mode === 'region' && viewDong ? `${viewDong.dong} · ` : ''}
                <strong className="text-blue-400">{displayedComplexes.length}개</strong> 단지
                {activeBadges.length > 0 ? ` (조건 ${activeBadges.length}개 적용)` : ''}
              </span>
            </div>

            {displayedComplexes.length === 0 ? (
              <div className="card flex flex-col items-center justify-center py-12 text-center">
                <p className="text-gray-400 text-sm">조건에 맞는 단지가 없습니다.</p>
                {activeBadges.length > 0 && (
                  <button
                    type="button"
                    onClick={resetAllFilters}
                    className="mt-2 text-xs text-blue-400 hover:underline"
                  >
                    전체 조건 초기화
                  </button>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
                {displayedComplexes.slice(0, 120).map(c => (
                  <ComplexCard
                    key={c.id}
                    complex={c}
                    onSelect={setSelectedComplexId}
                    showRegion={mode === 'search'}
                    profileMeta={complexProfiles?.[String(c.id)] || null}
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
