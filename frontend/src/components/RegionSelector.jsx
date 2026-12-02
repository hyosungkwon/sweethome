import { useState, useEffect } from 'react'
import { api } from '../api/client'

// onViewDong(dong | null)       - 단지 조회용 단일 동
// onSelectionChange(dongs[])    - 수집 대상 다중 동 목록
export default function RegionSelector({ onViewDong, onSelectionChange }) {
  const [cities, setCities] = useState([])
  const [districts, setDistricts] = useState([])
  const [dongs, setDongs] = useState([])

  const [selectedCity, setSelectedCity] = useState('')
  const [selectedDistrict, setSelectedDistrict] = useState('')
  const [checkedCodes, setCheckedCodes] = useState(new Set())
  const [viewCode, setViewCode] = useState('')

  const [loading, setLoading] = useState({ cities: false, districts: false, dongs: false })
  const [error, setError] = useState(null)

  useEffect(() => {
    setLoading(l => ({ ...l, cities: true }))
    api.getCities()
      .then(setCities)
      .catch(e => setError(e.message))
      .finally(() => setLoading(l => ({ ...l, cities: false })))
  }, [])

  function handleCityChange(e) {
    const city = e.target.value
    setSelectedCity(city)
    setSelectedDistrict('')
    setDongs([])
    setCheckedCodes(new Set())
    setViewCode('')
    onViewDong(null)
    onSelectionChange([])

    if (!city) return
    setLoading(l => ({ ...l, districts: true }))
    api.getDistricts(city)
      .then(setDistricts)
      .catch(e => setError(e.message))
      .finally(() => setLoading(l => ({ ...l, districts: false })))
  }

  function handleDistrictChange(e) {
    const district = e.target.value
    setSelectedDistrict(district)
    setDongs([])
    setCheckedCodes(new Set())
    setViewCode('')
    onViewDong(null)
    onSelectionChange([])

    if (!district) return
    setLoading(l => ({ ...l, dongs: true }))
    api.getDongs(district)
      .then(setDongs)
      .catch(e => setError(e.message))
      .finally(() => setLoading(l => ({ ...l, dongs: false })))
  }

  function toggleDong(dong) {
    const next = new Set(checkedCodes)
    if (next.has(dong.dong_code)) {
      next.delete(dong.dong_code)
    } else {
      next.add(dong.dong_code)
    }
    setCheckedCodes(next)
    onSelectionChange(dongs.filter(d => next.has(d.dong_code)))

    // 처음 선택하거나 이미 view 중인 동 해제 시 view 동 업데이트
    if (!viewCode || !next.has(viewCode)) {
      const firstChecked = dongs.find(d => next.has(d.dong_code)) || null
      setViewCode(firstChecked?.dong_code || '')
      onViewDong(firstChecked)
    }
  }

  function setView(dong) {
    setViewCode(dong.dong_code)
    onViewDong(dong)
    // 조회 클릭 시 해당 동 자동 체크
    if (!checkedCodes.has(dong.dong_code)) {
      const next = new Set(checkedCodes)
      next.add(dong.dong_code)
      setCheckedCodes(next)
      onSelectionChange(dongs.filter(d => next.has(d.dong_code)))
    }
  }

  function selectAll() {
    const allCodes = new Set(dongs.map(d => d.dong_code))
    setCheckedCodes(allCodes)
    onSelectionChange([...dongs])
  }

  function clearAll() {
    setCheckedCodes(new Set())
    setViewCode('')
    onViewDong(null)
    onSelectionChange([])
  }

  const allSelected = dongs.length > 0 && checkedCodes.size === dongs.length

  return (
    <div className="space-y-3">
      {error && <p className="text-red-400 text-xs">{error}</p>}

      {/* 시/구 드롭다운 */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-gray-400 mb-1">시</label>
          <select
            className="select-field"
            value={selectedCity}
            onChange={handleCityChange}
            disabled={loading.cities}
          >
            <option value="">시 선택</option>
            {cities.map(c => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-400 mb-1">구</label>
          <select
            className="select-field"
            value={selectedDistrict}
            onChange={handleDistrictChange}
            disabled={!selectedCity || loading.districts}
          >
            <option value="">구 선택</option>
            {districts.map(d => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </div>
      </div>

      {/* 동 목록 */}
      {loading.dongs && (
        <p className="text-xs text-gray-500 animate-pulse">동 목록 불러오는 중...</p>
      )}
      {!loading.dongs && dongs.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-xs text-gray-400">
              동 선택
              {checkedCodes.size > 0 && (
                <span className="ml-1.5 text-blue-400 font-medium">{checkedCodes.size}개 선택됨</span>
              )}
            </label>
            <div className="flex gap-2">
              {!allSelected ? (
                <button
                  className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
                  onClick={selectAll}
                >
                  전체 선택
                </button>
              ) : (
                <button
                  className="text-xs text-gray-500 hover:text-gray-300 transition-colors"
                  onClick={clearAll}
                >
                  전체 해제
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto pr-1">
            {dongs.map(dong => {
              const isChecked = checkedCodes.has(dong.dong_code)
              const isView = viewCode === dong.dong_code
              return (
                <button
                  key={dong.dong_code}
                  onClick={() => setView(dong)}
                  onContextMenu={e => { e.preventDefault(); toggleDong(dong) }}
                  title="클릭: 단지 조회 / 우클릭: 수집 선택 토글"
                  className={`flex items-center gap-1 px-2.5 py-1 rounded-full text-xs border transition-colors ${
                    isView
                      ? 'bg-blue-600 border-blue-600 text-white'
                      : isChecked
                        ? 'bg-blue-900/40 border-blue-700 text-blue-300'
                        : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500 hover:text-gray-200'
                  }`}
                >
                  <span className={`w-3 h-3 rounded-sm border flex items-center justify-center flex-shrink-0 ${
                    isChecked ? 'bg-blue-500 border-blue-500' : 'border-gray-600'
                  }`}>
                    {isChecked && (
                      <svg className="w-2.5 h-2.5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                      </svg>
                    )}
                  </span>
                  {dong.dong}
                </button>
              )
            })}
          </div>
          <p className="text-xs text-gray-700">클릭: 단지 조회 / 우클릭: 수집 선택 토글</p>
        </div>
      )}
    </div>
  )
}
