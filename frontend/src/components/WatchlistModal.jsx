import { useState, useEffect } from 'react'
import { api } from '../api/client'
import { useBackGuardModal } from '../hooks/useBackGuard'

const ALERT_OPTIONS = [
  { key: 'BELOW_TARGET', label: '목표가 이하 거래', desc: '실거래가가 목표가 이하로 발생할 때' },
  { key: 'PRICE_DROP_5', label: '5% 급락',         desc: '3개월 평균 대비 5% 이상 하락 시' },
  { key: 'NEW_LOW_52W',  label: '52주 신저가',      desc: '52주 최저가 갱신 시' },
  { key: 'VOLUME_SPIKE', label: '거래량 급증',      desc: '월 거래량이 6개월 평균의 2배 이상' },
]

function parseManwon(raw) {
  const num = parseFloat(raw)
  if (isNaN(num)) return null
  if (raw.includes('.') && num < 1000) return Math.round(num * 10000)
  return Math.round(num)
}

function formatPreview(manwon) {
  if (!manwon) return ''
  if (manwon >= 10000) {
    const eok = Math.floor(manwon / 10000)
    const rem = manwon % 10000
    return rem ? `${eok}억 ${rem.toLocaleString()}만원` : `${eok}억원`
  }
  return `${manwon.toLocaleString()}만원`
}

export default function WatchlistModal({ complex, onClose, onSaved }) {
  useBackGuardModal(true, onClose)
  const [unitTypeId, setUnitTypeId] = useState(null)
  const [priceInput, setPriceInput] = useState('')
  const [alertTypes, setAlertTypes] = useState(['BELOW_TARGET'])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const sortedUnitTypes = [...(complex.unit_types || [])].sort(
    (a, b) => (a.exclusive_area ?? 0) - (b.exclusive_area ?? 0)
  )

  useEffect(() => {
    if (sortedUnitTypes.length > 0) {
      setUnitTypeId(sortedUnitTypes[0].id)
    }
  }, [complex.id])

  const manwon = parseManwon(priceInput)

  function toggleAlertType(key) {
    setAlertTypes(prev =>
      prev.includes(key) ? prev.filter(k => k !== key) : [...prev, key]
    )
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await api.addWatchlist({
        complex_id: complex.id,
        unit_type_id: unitTypeId,
        target_price: manwon,
        alert_types: alertTypes,
      })
      onSaved?.()
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center sm:p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <div className="absolute inset-0 bg-black/65 backdrop-blur-sm" onClick={onClose} />
      <div className="relative z-10 w-full sm:max-w-md bg-gray-900 border-t sm:border border-gray-700 rounded-t-2xl sm:rounded-2xl shadow-2xl max-h-[90dvh] overflow-y-auto p-5 sm:p-6 pb-safe">
        <div className="w-10 h-1 bg-gray-700 rounded-full mx-auto sm:hidden -mt-1 mb-3" />

        {/* 헤더 */}
        <div className="flex items-start justify-between mb-5">
          <div>
            <h2 className="text-base font-bold text-gray-100">즐겨찾기 추가</h2>
            <p className="text-xs text-gray-500 mt-0.5">{complex.name}</p>
          </div>
          <button
            className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-800 transition-colors"
            onClick={onClose}
            aria-label="닫기"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* 평형 선택 */}
          {sortedUnitTypes.length > 0 && (
            <div>
              <label className="block text-xs text-gray-400 mb-1.5">평형 선택</label>
              <div className="flex flex-wrap gap-2">
                {sortedUnitTypes.map(ut => (
                  <button
                    key={ut.id}
                    type="button"
                    className={`px-3 py-2 sm:py-1.5 rounded-lg text-xs font-medium transition-colors ${
                      unitTypeId === ut.id
                        ? 'bg-blue-600 text-white'
                        : 'bg-gray-800 text-gray-400 hover:bg-gray-700'
                    }`}
                    onClick={() => setUnitTypeId(ut.id)}
                  >
                    {ut.area_type ?? '-'}
                    <span className="ml-1 opacity-70">({ut.exclusive_area?.toFixed(0)}㎡)</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* 목표가 입력 */}
          <div>
            <label className="block text-xs text-gray-400 mb-1.5">
              목표가
              <span className="ml-1 text-gray-500">(억: 9.5 / 만원: 95000)</span>
            </label>
            <input
              type="number"
              inputMode="decimal"
              step="any"
              className="select-field"
              placeholder="예: 9.5 또는 95000"
              value={priceInput}
              onChange={e => setPriceInput(e.target.value)}
            />
            {manwon != null && (
              <p className="mt-1 text-xs text-blue-400">{formatPreview(manwon)}</p>
            )}
          </div>

          {/* 알림 조건 */}
          <div>
            <label className="block text-xs text-gray-400 mb-2">알림 조건 (복수 선택)</label>
            <div className="space-y-2">
              {ALERT_OPTIONS.map(opt => (
                <label
                  key={opt.key}
                  className={`flex items-start gap-3 p-3 rounded-lg cursor-pointer transition-colors ${
                    alertTypes.includes(opt.key)
                      ? 'bg-blue-900/30 border border-blue-700'
                      : 'bg-gray-800 border border-gray-700 hover:border-gray-600'
                  }`}
                >
                  <input
                    type="checkbox"
                    className="mt-0.5 w-4 h-4 accent-blue-500"
                    checked={alertTypes.includes(opt.key)}
                    onChange={() => toggleAlertType(opt.key)}
                  />
                  <div>
                    <p className="text-xs font-medium text-gray-200">{opt.label}</p>
                    <p className="text-xs text-gray-500 mt-0.5">{opt.desc}</p>
                  </div>
                </label>
              ))}
            </div>
          </div>

          {error && <p className="text-red-400 text-xs">{error}</p>}

          {/* 버튼 */}
          <div className="flex gap-2 pt-1">
            <button type="button" className="btn-secondary flex-1" onClick={onClose}>
              취소
            </button>
            <button
              type="submit"
              className="btn-primary flex-1"
              disabled={loading || alertTypes.length === 0}
            >
              {loading ? '저장 중...' : '즐겨찾기 추가'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
