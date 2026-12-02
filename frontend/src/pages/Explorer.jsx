import { useState, useCallback, useMemo, useRef, useEffect } from 'react'
import RegionSelector from '../components/RegionSelector'
import ComplexCard from '../components/ComplexCard'
import ComplexDetailModal from '../components/ComplexDetailModal'
import { api } from '../api/client'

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

function highlightMatch(text, query) {
  if (!query) return text
  const idx = text.toLowerCase().indexOf(query.toLowerCase())
  if (idx === -1) return text
  return (
    <>
      {text.slice(0, idx)}
      <mark className="bg-blue-500/30 text-blue-300 rounded-sm">{text.slice(idx, idx + query.length)}</mark>
      {text.slice(idx + query.length)}
    </>
  )
}

function ComplexSearch({ complexes, onFilter }) {
  const [inputValue, setInputValue] = useState('')
  const [appliedQuery, setAppliedQuery] = useState('')
  const [showDropdown, setShowDropdown] = useState(false)
  const [highlighted, setHighlighted] = useState(-1)
  const inputRef = useRef(null)
  const dropdownRef = useRef(null)

  const suggestions = useMemo(() => {
    const q = inputValue.trim()
    if (!q) return []
    return complexes.filter(c => c.name.toLowerCase().includes(q.toLowerCase())).slice(0, 12)
  }, [complexes, inputValue])

  // 그리드 필터링 — 부모에 알림
  useEffect(() => {
    const q = appliedQuery.trim()
    if (!q) {
      onFilter(complexes)
    } else {
      onFilter(complexes.filter(c => c.name.toLowerCase().includes(q.toLowerCase())))
    }
  }, [appliedQuery, complexes, onFilter])

  // complexes 바뀌면 (동 전환) 검색 초기화
  useEffect(() => {
    setInputValue('')
    setAppliedQuery('')
    setShowDropdown(false)
  }, [complexes])

  function applyQuery(q) {
    setInputValue(q)
    setAppliedQuery(q)
    setShowDropdown(false)
    setHighlighted(-1)
  }

  function handleInput(e) {
    const val = e.target.value
    setInputValue(val)
    setAppliedQuery(val)   // 타이핑할 때마다 그리드도 즉시 필터
    setShowDropdown(true)
    setHighlighted(-1)
  }

  function handleKeyDown(e) {
    if (!showDropdown || suggestions.length === 0) {
      if (e.key === 'Enter') { applyQuery(inputValue); return }
      return
    }
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setHighlighted(h => Math.min(h + 1, suggestions.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setHighlighted(h => Math.max(h - 1, -1))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      if (highlighted >= 0) {
        applyQuery(suggestions[highlighted].name)
      } else {
        applyQuery(inputValue)
      }
    } else if (e.key === 'Escape') {
      setShowDropdown(false)
      setHighlighted(-1)
    }
  }

  function handleClear() {
    setInputValue('')
    setAppliedQuery('')
    setShowDropdown(false)
    setHighlighted(-1)
    inputRef.current?.focus()
  }

  // 외부 클릭 시 드롭다운 닫기
  useEffect(() => {
    function handleClick(e) {
      if (
        inputRef.current && !inputRef.current.contains(e.target) &&
        dropdownRef.current && !dropdownRef.current.contains(e.target)
      ) {
        setShowDropdown(false)
      }
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [])

  const isFiltered = appliedQuery.trim().length > 0

  return (
    <div className="relative">
      <div className={`flex items-center gap-2 px-3 py-2 rounded-lg border bg-gray-800 transition-colors ${
        showDropdown && suggestions.length > 0 ? 'border-blue-600' : 'border-gray-700 hover:border-gray-600'
      }`}>
        <svg className="w-4 h-4 text-gray-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
            d="M21 21l-4.35-4.35M17 11A6 6 0 111 11a6 6 0 0116 0z" />
        </svg>
        <input
          ref={inputRef}
          type="text"
          value={inputValue}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          onFocus={() => inputValue && setShowDropdown(true)}
          placeholder="단지명 검색 (예: 파크, 래미안)"
          className="flex-1 bg-transparent text-sm text-gray-200 placeholder-gray-600 outline-none"
        />
        {isFiltered && (
          <button
            onClick={handleClear}
            className="flex-shrink-0 flex items-center gap-1 px-2 py-0.5 text-xs text-gray-400 hover:text-gray-200 bg-gray-700 hover:bg-gray-600 rounded transition-colors"
          >
            <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
            초기화
          </button>
        )}
      </div>

      {/* 드롭다운 */}
      {showDropdown && suggestions.length > 0 && (
        <div
          ref={dropdownRef}
          className="absolute z-20 mt-1 w-full bg-gray-800 border border-gray-700 rounded-lg shadow-xl overflow-hidden"
        >
          <div className="px-3 py-1.5 border-b border-gray-700">
            <span className="text-xs text-gray-500">
              <span className="text-blue-400 font-medium">{suggestions.length}</span>개 단지 — 선택하거나 Enter로 전체 적용
            </span>
          </div>
          <ul className="max-h-56 overflow-y-auto">
            {suggestions.map((c, i) => (
              <li key={c.id}>
                <button
                  className={`w-full text-left px-3 py-2 text-sm flex items-center justify-between transition-colors ${
                    highlighted === i
                      ? 'bg-blue-600/30 text-blue-300'
                      : 'text-gray-300 hover:bg-gray-700'
                  }`}
                  onMouseEnter={() => setHighlighted(i)}
                  onMouseDown={e => { e.preventDefault(); applyQuery(c.name) }}
                >
                  <span>{highlightMatch(c.name, inputValue)}</span>
                  {c.recent_price && (
                    <span className="ml-2 text-xs text-gray-500 flex-shrink-0">
                      {c.recent_price >= 10000
                        ? `${Math.floor(c.recent_price / 10000)}억`
                        : `${c.recent_price.toLocaleString()}만`}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export default function Explorer() {
  const [viewDong, setViewDong] = useState(null)
  const [selectedDongs, setSelectedDongs] = useState([])
  const [complexes, setComplexes] = useState([])
  const [filteredComplexes, setFilteredComplexes] = useState([])
  const [loadingComplexes, setLoadingComplexes] = useState(false)

  const [months, setMonths] = useState(12)
  const [collectState, setCollectState] = useState(null)
  const [error, setError] = useState(null)
  const [selectedComplexId, setSelectedComplexId] = useState(null)

  async function loadComplexes(dong) {
    if (!dong) { setComplexes([]); setFilteredComplexes([]); return }
    setLoadingComplexes(true)
    setError(null)
    try {
      const data = await api.getComplexesByDong(dong.dong_code)
      setComplexes(data)
      setFilteredComplexes(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoadingComplexes(false)
    }
  }

  const handleViewDong = useCallback((dong) => {
    setViewDong(dong)
    setCollectState(null)
    loadComplexes(dong)
  }, [])

  const handleSelectionChange = useCallback((dongs) => {
    setSelectedDongs(dongs)
  }, [])

  const handleFilter = useCallback((result) => {
    setFilteredComplexes(result)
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

  const isCollecting = collectState && !collectState.done

  return (
    <>
    {selectedComplexId && (
      <ComplexDetailModal
        complexId={selectedComplexId}
        onClose={() => setSelectedComplexId(null)}
      />
    )}
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-gray-100">지역 탐색</h1>
        <p className="text-sm text-gray-500 mt-0.5">성남시 · 용인시 아파트 실거래가 조회</p>
      </div>

      {/* 지역 선택 */}
      <div className="card">
        <RegionSelector
          onViewDong={handleViewDong}
          onSelectionChange={handleSelectionChange}
        />
      </div>

      {/* 수집 컨트롤 */}
      {selectedDongs.length > 0 && (
        <div className="card space-y-3">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs text-gray-500">수집 기간</span>
              {PERIOD_OPTIONS.map(opt => (
                <button
                  key={opt.months}
                  onClick={() => setMonths(opt.months)}
                  className={`px-3 py-1 rounded-lg text-xs border transition-colors ${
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
              className="flex-shrink-0 flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm font-medium rounded-lg transition-colors"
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

      {error && (
        <div className="flex items-center gap-2 px-4 py-3 bg-red-900/30 border border-red-700 rounded-lg text-red-400 text-sm">
          <svg className="w-4 h-4 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20">
            <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
          </svg>
          {error}
        </div>
      )}

      {/* 단지 목록 */}
      {loadingComplexes && (
        <div className="flex items-center justify-center py-16">
          <Spinner size="lg" />
          <span className="ml-3 text-gray-400">단지 목록 불러오는 중...</span>
        </div>
      )}

      {!loadingComplexes && viewDong && complexes.length === 0 && !error && (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <svg className="w-12 h-12 text-gray-700 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
          </svg>
          <p className="text-gray-500 text-sm">이 동의 단지 데이터가 없습니다.</p>
          <p className="text-gray-600 text-xs mt-1">위에서 기간을 선택 후 "수집" 버튼을 눌러 실거래가를 가져오세요.</p>
        </div>
      )}

      {!loadingComplexes && complexes.length > 0 && (
        <>
          {/* 검색 바 + 카운트 */}
          <div className="space-y-2">
            <ComplexSearch complexes={complexes} onFilter={handleFilter} />
            <div className="flex items-center gap-2 text-sm text-gray-400">
              <span className="font-medium text-gray-200">{viewDong?.dong}</span>
              <span>·</span>
              {filteredComplexes.length === complexes.length ? (
                <span>{complexes.length}개 단지</span>
              ) : (
                <>
                  <span className="text-blue-400 font-medium">{filteredComplexes.length}개</span>
                  <span>/ {complexes.length}개 단지</span>
                </>
              )}
            </div>
          </div>

          {filteredComplexes.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <svg className="w-10 h-10 text-gray-700 mb-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                  d="M21 21l-4.35-4.35M17 11A6 6 0 111 11a6 6 0 0116 0z" />
              </svg>
              <p className="text-gray-500 text-sm">검색 결과가 없습니다.</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
              {filteredComplexes.map(c => (
                <ComplexCard key={c.id} complex={c} onSelect={setSelectedComplexId} />
              ))}
            </div>
          )}
        </>
      )}
    </div>
    </>
  )
}
