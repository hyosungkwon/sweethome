import { useState, useEffect, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import ComplexDetailModal from '../components/ComplexDetailModal'

const ALERT_LABELS = {
  BELOW_TARGET: '목표가 이하',
  PRICE_DROP_5:  '5% 급락',
  NEW_LOW_52W:   '52주 신저가',
  VOLUME_SPIKE:  '거래량 급증',
}

const REGION_LTV = {
  "41131": { ltv_no_home: 70, ltv_1home: 50 },
  "41133": { ltv_no_home: 70, ltv_1home: 50 },
  "41135": { ltv_no_home: 50, ltv_1home: 30 },
  "41461": { ltv_no_home: 70, ltv_1home: 50 },
  "41463": { ltv_no_home: 70, ltv_1home: 60 },
  "41465": { ltv_no_home: 80, ltv_1home: 70 },
}

function calcMonthlyPayment(loan, rate, years) {
  if (!loan || loan <= 0) return 0
  const r = rate / 100 / 12
  const n = years * 12
  if (r === 0) return loan / n
  const factor = Math.pow(1 + r, n)
  return loan * r * factor / (factor - 1)
}

function calcMaxLoanFromPayment(monthly, rate, years) {
  if (monthly <= 0) return 0
  const r = rate / 100 / 12
  const n = years * 12
  if (r === 0) return monthly * n
  const factor = Math.pow(1 + r, n)
  return monthly * (factor - 1) / (r * factor)
}

function getAffordability(currentPrice, dongCode, profile) {
  if (!currentPrice || !profile.annual_income) return null
  const regionCode = (dongCode || '').slice(0, 5)
  const rule = REGION_LTV[regionCode] || { ltv_no_home: 70, ltv_1home: 60 }
  const ltvPct = profile.is_no_home ? rule.ltv_no_home : rule.ltv_1home
  const ltvLimit = currentPrice * ltvPct / 100

  const monthlyIncome = profile.annual_income / 12
  const existing = profile.existing_monthly || 0
  const maxMonthlyNew = monthlyIncome * 0.4 - existing
  const dsrLimit = calcMaxLoanFromPayment(maxMonthlyNew, profile.interest_rate || 3.5, profile.loan_period || 30)

  const maxLoan = Math.min(ltvLimit, Math.max(0, dsrLimit))
  const requiredCash = currentPrice - maxLoan
  const monthly = calcMonthlyPayment(maxLoan, profile.interest_rate || 3.5, profile.loan_period || 30)
  const dsr = (monthly + existing) / monthlyIncome * 100
  const userCash = profile.cash || 0

  if (userCash >= requiredCash && dsr <= 40) {
    return dsr <= 37 ? 'ok' : 'tight'
  }
  if (userCash >= requiredCash * 0.92 && dsr <= 40) return 'tight'
  return 'no'
}

const BADGE = {
  ok:   { label: '✅ 가능',   cls: 'bg-green-900/30 border-green-700 text-green-400' },
  tight:{ label: '⚠️ 빠듯',   cls: 'bg-yellow-900/30 border-yellow-700 text-yellow-400' },
  no:   { label: '❌ 불가',   cls: 'bg-red-900/30 border-red-700 text-red-400' },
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

function parseManwon(raw) {
  const num = parseFloat(raw)
  if (isNaN(num)) return null
  if (String(raw).includes('.') && num < 1000) return Math.round(num * 10000)
  return Math.round(num)
}

function AchievementBar({ rate }) {
  if (rate == null) return <p className="text-xs text-gray-600">목표가 미설정</p>

  const clamped = Math.min(100, Math.max(0, rate))
  const achieved = rate >= 100

  let barColor = 'bg-red-500'
  let textColor = 'text-red-400'
  let label = `${rate.toFixed(1)}%`
  if (achieved) {
    barColor = 'bg-blue-500'; textColor = 'text-blue-400'; label = '달성!'
  } else if (rate >= 80) {
    barColor = 'bg-green-500'; textColor = 'text-green-400'
  } else if (rate >= 50) {
    barColor = 'bg-orange-500'; textColor = 'text-orange-400'
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs text-gray-500">달성률</span>
        <span className={`text-xs font-bold ${textColor}`}>{label}</span>
      </div>
      <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor}`}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  )
}

function VerdictPanel({ verdict }) {
  const total = verdict.total
  const icon = total >= 80 ? '✅' : total >= 60 ? '🟡' : '⏳'
  const color =
    total >= 80 ? 'border-green-800/40 bg-green-900/10' :
    total >= 60 ? 'border-yellow-800/40 bg-yellow-900/10' :
    'border-gray-700 bg-gray-800/30'
  const textColor =
    total >= 80 ? 'text-green-400' :
    total >= 60 ? 'text-yellow-400' : 'text-gray-400'

  return (
    <div className={`rounded-lg border p-3 space-y-2 ${color}`}>
      <div className="flex items-center justify-between">
        <span className={`text-sm font-bold ${textColor}`}>
          {icon} {verdict.verdict}
        </span>
        <span className="text-sm font-bold text-gray-300">{total}점</span>
      </div>
      {verdict.positives.length > 0 && (
        <div>
          <p className="text-xs text-green-400 font-medium mb-1">👍 긍정 요인</p>
          {verdict.positives.map((t, i) => (
            <p key={i} className="text-xs text-gray-400">• {t}</p>
          ))}
        </div>
      )}
      {verdict.negatives.length > 0 && (
        <div>
          <p className="text-xs text-yellow-400 font-medium mb-1">⚠️ 주의 요인</p>
          {verdict.negatives.map((t, i) => (
            <p key={i} className="text-xs text-gray-400">• {t}</p>
          ))}
        </div>
      )}
    </div>
  )
}

function WatchlistCard({ item, onDelete, onUpdate, profile, onSelect, compareMode, compareSelected, onCompareToggle }) {
  const [editing, setEditing] = useState(false)
  const [priceInput, setPriceInput] = useState('')
  const [saving, setSaving] = useState(false)
  const [prediction, setPrediction] = useState(null)
  const [verdict, setVerdict] = useState(null)
  const [verdictLoading, setVerdictLoading] = useState(false)

  useEffect(() => {
    if (!item.unit_type_id) return
    api.getPrediction(item.complex_id, item.unit_type_id)
      .then(p => { if (p?.pred_12m) setPrediction(p) })
      .catch(() => {})
  }, [item.complex_id, item.unit_type_id])

  const profileParams = useMemo(() => ({
    annual_income: profile.annual_income || undefined,
    cash: profile.cash || undefined,
    is_no_home: profile.is_no_home,
    existing_monthly: profile.existing_monthly || undefined,
    interest_rate: profile.interest_rate || 3.5,
    loan_period: profile.loan_period || 30,
  }), [profile])

  async function handleVerdict() {
    if (!item.unit_type_id) return
    if (verdict) { setVerdict(null); return }
    setVerdictLoading(true)
    try {
      const s = await api.getScore(item.complex_id, item.unit_type_id, profileParams)
      setVerdict(s)
    } catch (e) {
      alert(`점수 계산 실패: ${e.message}`)
    } finally {
      setVerdictLoading(false)
    }
  }

  function startEdit() {
    setPriceInput(item.target_price != null ? String(item.target_price) : '')
    setEditing(true)
  }

  async function savePrice() {
    const manwon = parseManwon(priceInput)
    setSaving(true)
    try {
      const updated = await api.updateWatchlist(item.id, { target_price: manwon })
      onUpdate(updated)
      setEditing(false)
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete() {
    if (!confirm(`"${item.complex_name}"을 즐겨찾기에서 삭제하시겠습니까?`)) return
    await api.deleteWatchlist(item.id)
    onDelete(item.id)
  }

  const isAchieved = item.achievement_rate != null && item.achievement_rate >= 100
  const affordability = getAffordability(item.current_price, item.dong_code, profile)
  const badge = affordability ? BADGE[affordability] : null

  const compareKey = `${item.complex_id}:${item.unit_type_id || 0}`
  const isCompareSelected = compareSelected?.has(compareKey)
  const compareDisabled = compareMode && !isCompareSelected && (compareSelected?.size ?? 0) >= 3

  return (
    <div className={`card space-y-3 transition-all ${
      isAchieved ? 'border-blue-600' : ''
    } ${isCompareSelected ? 'ring-2 ring-blue-500/60' : ''}`}>
      {/* 헤더 */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 flex-1 min-w-0">
          {compareMode && (
            <button
              onClick={() => !compareDisabled && onCompareToggle(compareKey)}
              disabled={compareDisabled}
              className={`flex-shrink-0 w-4 h-4 rounded border transition-colors ${
                isCompareSelected
                  ? 'bg-blue-600 border-blue-500'
                  : compareDisabled
                    ? 'border-gray-700 cursor-not-allowed'
                    : 'border-gray-500 hover:border-blue-500'
              }`}
            >
              {isCompareSelected && (
                <svg className="w-full h-full text-white" viewBox="0 0 16 16" fill="none">
                  <path d="M3 8l4 4 6-6" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              )}
            </button>
          )}
          <div
            className="flex-1 cursor-pointer min-w-0"
            onClick={() => !compareMode && onSelect && onSelect(item.complex_id)}
          >
            <p className="text-sm font-semibold text-gray-100 hover:text-blue-400 transition-colors line-clamp-1">
              {item.complex_name}
            </p>
            {item.unit_type_label && (
              <p className="text-xs text-gray-500 mt-0.5">
                {item.unit_type_label}
                {item.exclusive_area ? ` (${item.exclusive_area.toFixed(0)}㎡)` : ''}
              </p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1 flex-shrink-0">
          {badge && (
            <span className={`px-2 py-0.5 text-xs rounded border ${badge.cls}`}>
              {badge.label}
            </span>
          )}
          {!compareMode && (
            <button
              className="text-gray-700 hover:text-red-400 transition-colors p-1"
              onClick={handleDelete}
              title="삭제"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
                  d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
            </button>
          )}
        </div>
      </div>

      {/* 가격 정보 */}
      <div className="grid grid-cols-2 gap-2">
        <div>
          <p className="text-xs text-gray-500">현재가</p>
          <p className="text-sm font-bold text-blue-400">{formatPrice(item.current_price)}</p>
          {item.current_date && (
            <p className="text-xs text-gray-600">{item.current_date}</p>
          )}
        </div>
        <div>
          <p className="text-xs text-gray-500">목표가</p>
          {editing ? (
            <div className="flex gap-1 mt-0.5">
              <input
                type="number"
                step="any"
                className="w-full px-2 py-1 text-xs bg-gray-800 border border-blue-600 rounded-md text-gray-100 focus:outline-none"
                value={priceInput}
                onChange={e => setPriceInput(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') savePrice(); if (e.key === 'Escape') setEditing(false) }}
                autoFocus
              />
              <button className="text-xs px-2 py-1 bg-blue-600 text-white rounded-md" onClick={savePrice} disabled={saving}>
                {saving ? '…' : '저장'}
              </button>
            </div>
          ) : (
            <button
              className="text-sm font-bold text-gray-300 hover:text-blue-400 transition-colors text-left"
              onClick={startEdit}
              title="클릭하여 수정"
            >
              {formatPrice(item.target_price)}
              <span className="ml-1 text-gray-600 text-xs">✎</span>
            </button>
          )}
        </div>
      </div>

      {/* 달성률 바 */}
      <AchievementBar rate={item.achievement_rate} />

      {/* 예측 뱃지 */}
      {prediction?.pred_12m && item.current_price > 0 && (() => {
        const pct = ((prediction.pred_12m - item.current_price) / item.current_price * 100).toFixed(1)
        const up = parseFloat(pct) >= 0
        return (
          <div className={`flex items-center gap-1.5 text-xs px-2 py-1 rounded border ${up ? 'bg-green-900/20 border-green-800/50 text-green-400' : 'bg-red-900/20 border-red-800/50 text-red-400'}`}>
            <span>{up ? '📈' : '📉'}</span>
            <span className="font-medium">{up ? '+' : ''}{pct}%</span>
            <span className="text-gray-500">(12개월 예측)</span>
          </div>
        )
      })()}

      {/* 알림 뱃지 */}
      {item.alert_types.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {item.alert_types.map(t => (
            <span
              key={t}
              className="px-2 py-0.5 bg-gray-800 border border-gray-700 rounded text-xs text-gray-400"
            >
              {ALERT_LABELS[t] ?? t}
            </span>
          ))}
        </div>
      )}

      {/* 달성 배너 */}
      {isAchieved && (
        <div className="flex items-center gap-1.5 px-3 py-2 bg-blue-900/30 border border-blue-700 rounded-lg">
          <span className="text-blue-400 text-xs font-medium">목표가 달성!</span>
          <span className="text-xs text-blue-500">{formatPrice(item.current_price)} ≤ {formatPrice(item.target_price)}</span>
        </div>
      )}

      {/* 지금 살까요? 버튼 */}
      {item.unit_type_id && !compareMode && (
        <button
          onClick={handleVerdict}
          disabled={verdictLoading}
          className={`w-full py-1.5 text-xs rounded-lg border transition-colors ${
            verdict
              ? 'border-blue-700 text-blue-400 bg-blue-900/20'
              : 'border-gray-700 text-gray-500 hover:border-blue-600 hover:text-blue-400 bg-gray-800'
          } disabled:opacity-40`}
        >
          {verdictLoading ? '분석 중...' : verdict ? '📊 닫기' : '📊 지금 살까요?'}
        </button>
      )}

      {/* 판정 결과 */}
      {verdict && (
        <VerdictPanel verdict={verdict} />
      )}
    </div>
  )
}

export default function Watchlist() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedComplexId, setSelectedComplexId] = useState(null)
  const [compareMode, setCompareMode] = useState(false)
  const [compareSelected, setCompareSelected] = useState(new Set())
  const { profile } = useProfile()
  const navigate = useNavigate()

  function load() {
    setLoading(true)
    api.getWatchlist()
      .then(setItems)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }

  useEffect(load, [])

  function handleDelete(id) {
    setItems(prev => prev.filter(i => i.id !== id))
  }

  function handleUpdate(updated) {
    setItems(prev => prev.map(i => i.id === updated.id ? updated : i))
  }

  function toggleCompareItem(key) {
    setCompareSelected(prev => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else if (next.size < 3) next.add(key)
      return next
    })
  }

  function handleCompare() {
    if (compareSelected.size < 2) return
    navigate(`/side-compare?ids=${[...compareSelected].join(',')}`)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <svg className="w-8 h-8 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
        </svg>
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-24">
        <p className="text-red-400 mb-3">{error}</p>
        <button className="btn-secondary" onClick={load}>다시 시도</button>
      </div>
    )
  }

  const hasProfile = profile.annual_income > 0

  return (
    <>
    {selectedComplexId && (
      <ComplexDetailModal
        complexId={selectedComplexId}
        onClose={() => setSelectedComplexId(null)}
      />
    )}
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-100">즐겨찾기</h1>
          <p className="text-sm text-gray-500 mt-0.5">단지 상세에서 별표 버튼으로 추가하세요</p>
        </div>
        {items.length >= 2 && (
          <div className="flex items-center gap-2">
            {compareMode && compareSelected.size >= 2 && (
              <button
                onClick={handleCompare}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg bg-blue-600 text-white hover:bg-blue-700 transition-colors font-medium"
              >
                {compareSelected.size}개 비교하기 →
              </button>
            )}
            <button
              onClick={() => { setCompareMode(v => !v); setCompareSelected(new Set()) }}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                compareMode
                  ? 'border-blue-600 text-blue-400 bg-blue-900/20'
                  : 'border-gray-700 text-gray-400 hover:border-gray-600 hover:text-gray-300'
              }`}
            >
              {compareMode ? '취소' : '비교 선택'}
            </button>
          </div>
        )}
      </div>
      {compareMode && (
        <div className="flex items-center gap-2 px-3 py-2 bg-blue-900/10 border border-blue-800/40 rounded-lg text-xs text-blue-400">
          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          단지 2~3개를 선택하면 나란히 비교할 수 있습니다. ({compareSelected.size}/3 선택됨)
        </div>
      )}

      {items.length > 0 && !hasProfile && (
        <div className="flex items-center gap-2 px-3 py-2 bg-gray-800/60 border border-gray-700 rounded-lg text-xs text-gray-500">
          <svg className="w-3.5 h-3.5 text-gray-600 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
              d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          우측 상단 <strong className="text-gray-400">내 정보</strong>를 등록하면 매입 가능 여부 뱃지가 표시됩니다.
        </div>
      )}

      {items.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-center">
          <svg className="w-12 h-12 text-gray-700 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
          </svg>
          <p className="text-gray-500 text-sm">즐겨찾기 단지가 없습니다.</p>
          <p className="text-gray-600 text-xs mt-1">단지 상세 페이지의 ☆ 버튼으로 추가하세요.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {items.map(item => (
            <WatchlistCard
              key={item.id}
              item={item}
              onDelete={handleDelete}
              onUpdate={handleUpdate}
              profile={profile}
              onSelect={setSelectedComplexId}
              compareMode={compareMode}
              compareSelected={compareSelected}
              onCompareToggle={toggleCompareItem}
            />
          ))}
        </div>
      )}
    </div>
    </>
  )
}
