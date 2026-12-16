import { useState, useEffect, useMemo } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import { calcTotalCostCompare, formatPrice } from '../constants/regionRules'
import { useBackGuardModal } from '../hooks/useBackGuard'

const STORAGE_KEY = 'sweethome_compare_cost_v1'

const DEFAULT_CANDIDATES = [
  {
    complex_id: 1040,
    unit_type_id: 2401,
    name: '기흥역더퍼스트푸르지오',
    unit_label: '84㎡',
    area: 84.92,
    price: 97000,
    floor: 8,
    region_code: '41463',
    pred_12m: null,
  },
  {
    complex_id: 17,
    unit_type_id: null,
    name: '기흥역센트럴푸르지오',
    unit_label: '84㎡',
    area: 84.9,
    price: 108000,
    floor: 15,
    region_code: '41463',
    pred_12m: null,
  },
  {
    complex_id: 33,
    unit_type_id: null,
    name: '기흥역파크푸르지오',
    unit_label: '84㎡',
    area: 84.9,
    price: 93500,
    floor: 12,
    region_code: '41463',
    pred_12m: null,
  },
]

const COL_THEMES = [
  { border: 'border-blue-600/60', bg: 'bg-blue-950/20', badge: 'bg-blue-900/50 text-blue-300 border-blue-700', text: 'text-blue-300', dot: 'bg-blue-500' },
  { border: 'border-emerald-600/60', bg: 'bg-emerald-950/20', badge: 'bg-emerald-900/50 text-emerald-300 border-emerald-700', text: 'text-emerald-300', dot: 'bg-emerald-500' },
  { border: 'border-amber-600/60', bg: 'bg-amber-950/20', badge: 'bg-amber-900/50 text-amber-300 border-amber-700', text: 'text-amber-300', dot: 'bg-amber-500' },
]

function fmtMan(v) {
  if (v == null || isNaN(v)) return '-'
  const num = Number(v)
  const abs = Math.abs(num)
  const sign = num < 0 ? '-' : ''
  if (abs >= 10000) {
    const eok = Math.floor(abs / 10000)
    const rem = Math.round(abs % 10000)
    return `${sign}${eok}억${rem > 0 ? ` ${rem.toLocaleString()}만` : ''}`
  }
  const rounded = Math.abs(abs - Math.round(abs)) > 0.04 ? abs.toFixed(1) : Math.round(abs).toLocaleString()
  return `${sign}${rounded}만`
}

function CandidatePickerModal({ onSelect, onClose }) {
  useBackGuardModal(true, onClose)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [selectedComplex, setSelectedComplex] = useState(null)

  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true)
      api.searchComplexes({ q: query.trim(), limit: 25 })
        .then(setResults)
        .catch(() => setResults([]))
        .finally(() => setLoading(false))
    }, 180)
    return () => clearTimeout(t)
  }, [query])

  async function pickComplex(c) {
    try {
      const detail = await api.getComplexDetail(c.id)
      setSelectedComplex(detail)
    } catch {
      onSelect({
        complex_id: c.id,
        unit_type_id: null,
        name: c.name,
        unit_label: '84㎡',
        area: 84.9,
        price: c.recent_price || 90000,
        floor: 10,
        region_code: String(c.dong_code || '41463').slice(0, 5),
        pred_12m: null,
      })
    }
  }

  async function pickUnit(ut) {
    let recentPrice = selectedComplex.recent_price || 90000
    let pred12m = null
    try {
      const [sum, pred] = await Promise.all([
        api.getPriceSummary(selectedComplex.id, { unitTypeId: ut.id, period: '1y' }).catch(() => null),
        api.getPrediction(selectedComplex.id, ut.id).catch(() => null),
      ])
      if (sum?.recent_price) recentPrice = sum.recent_price
      if (pred?.pred_12m && pred.confidence !== '불가') pred12m = pred.pred_12m
    } catch {
      // ignore
    }
    onSelect({
      complex_id: selectedComplex.id,
      unit_type_id: ut.id,
      name: selectedComplex.name,
      unit_label: ut.area_type ? `${ut.area_type}㎡` : `${Math.round(ut.exclusive_area || 84)}㎡`,
      area: ut.exclusive_area || 84.9,
      price: recentPrice,
      floor: 10,
      region_code: String(selectedComplex.dong_code || '41463').slice(0, 5),
      pred_12m: pred12m,
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm" onClick={onClose}>
      <div className="w-full max-w-lg bg-gray-900 border border-gray-700 rounded-2xl p-4 sm:p-5 space-y-4 max-h-[82dvh] flex flex-col" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-gray-100">
            {selectedComplex ? `${selectedComplex.name} — 평형 선택` : '후보 단지 검색'}
          </h3>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-200 text-sm px-2 py-1">✕</button>
        </div>

        {!selectedComplex ? (
          <>
            <input
              type="text"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="단지명 검색 (예: 기흥역, 푸르지오, 분당, 수지...)"
              className="w-full px-3 py-2 text-sm bg-gray-800 border border-gray-700 rounded-lg text-gray-100 placeholder-gray-400 focus:outline-none focus:border-blue-500"
              autoFocus
            />
            <div className="flex-1 overflow-y-auto divide-y divide-gray-800">
              {loading && <p className="text-xs text-gray-400 py-4 text-center">검색 중...</p>}
              {!loading && results.map(c => (
                <button
                  key={c.id}
                  onClick={() => pickComplex(c)}
                  className="w-full text-left py-2.5 px-2 hover:bg-gray-800/70 rounded flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-gray-200 truncate">{c.name}</p>
                    <p className="text-xs text-gray-400 truncate">{c.address || c.dong_code}</p>
                  </div>
                  <span className="text-xs font-semibold text-blue-400 flex-shrink-0 tabular-nums">
                    {c.recent_price ? formatPrice(c.recent_price) : '-'}
                  </span>
                </button>
              ))}
            </div>
          </>
        ) : (
          <div className="space-y-2 overflow-y-auto">
            <button onClick={() => setSelectedComplex(null)} className="text-xs text-blue-400 hover:underline">
              ← 다른 단지 검색
            </button>
            {(selectedComplex.unit_types || []).map(ut => (
              <button
                key={ut.id}
                onClick={() => pickUnit(ut)}
                className="w-full text-left px-3 py-2.5 rounded-lg bg-gray-800 hover:bg-gray-700/80 border border-gray-700 flex items-center justify-between"
              >
                <span className="text-sm font-medium text-gray-200">{ut.area_type}㎡ (전용 {ut.exclusive_area?.toFixed(1)}㎡)</span>
                <span className="text-xs text-blue-400">선택 →</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default function CompareCost() {
  const { profile } = useProfile()
  const [searchParams, setSearchParams] = useSearchParams()

  const [candidates, setCandidates] = useState(() => {
    // 1) URL 쿼리 복원 (?ids=1040:2401:97000:8,17:0:108000:15)
    const idsRaw = searchParams.get('ids')
    if (idsRaw) {
      const parsed = idsRaw.split(',').slice(0, 3).map((tok, i) => {
        const [cid, utid, pr, fl] = tok.split(':')
        const base = DEFAULT_CANDIDATES[i] || DEFAULT_CANDIDATES[0]
        return {
          ...base,
          complex_id: Number(cid) || base.complex_id,
          unit_type_id: Number(utid) || null,
          price: Number(pr) || base.price,
          floor: fl != null && fl !== '' ? Number(fl) : base.floor,
        }
      })
      if (parsed.length > 0) return parsed
    }
    // 2) localStorage 복원
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
      if (Array.isArray(saved?.candidates) && saved.candidates.length > 0) {
        return saved.candidates.slice(0, 3)
      }
    } catch {
      // ignore
    }
    return DEFAULT_CANDIDATES
  })

  const [common, setCommon] = useState(() => {
    let savedCommon = {}
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
      if (saved?.common) savedCommon = saved.common
    } catch {
      // ignore
    }
    return {
      cash: Number(searchParams.get('cash')) || savedCommon.cash || profile.cash || 45000,
      annual_income: Number(searchParams.get('income')) || savedCommon.annual_income || profile.annual_income || 20000,
      existing_monthly: savedCommon.existing_monthly ?? profile.existing_monthly ?? 0,
      is_no_home: savedCommon.is_no_home ?? profile.is_no_home ?? true,
      interest_rate: Number(searchParams.get('rate')) || savedCommon.interest_rate || profile.interest_rate || 5.1,
      loan_period: Number(searchParams.get('period')) || savedCommon.loan_period || profile.loan_period || 30,
      repayment_type: savedCommon.repayment_type || 'equal_payment',
      reg_cost: savedCommon.reg_cost ?? 120,
      moving_cost: savedCommon.moving_cost ?? 100,
      monthly_rent: savedCommon.monthly_rent ?? 170,
      rent_deposit: savedCommon.rent_deposit ?? 10000,
      deposit_rate: savedCommon.deposit_rate ?? 3.5,
      hold_years: savedCommon.hold_years ?? 2,
      expected_appreciation_pct: savedCommon.expected_appreciation_pct ?? 0.0,
    }
  })

  const [pickerSlot, setPickerSlot] = useState(null)
  const [copied, setCopied] = useState(false)

  // 초기 로드 시 각 후보의 단지명·전용면적·12개월 AI 예측가 자동 보강
  useEffect(() => {
    let cancelled = false
    async function hydrateCandidates() {
      const updated = await Promise.all(
        candidates.map(async (c) => {
          if (!c.complex_id) return c
          try {
            const detail = await api.getComplexDetail(c.complex_id)
            const uts = detail.unit_types || []
            let ut = uts.find(u => u.id === c.unit_type_id)
            if (!ut && uts.length) {
              ut = [...uts].sort((a, b) => Math.abs((a.exclusive_area || 84) - 84.9) - Math.abs((b.exclusive_area || 84) - 84.9))[0]
            }
            let pred12m = c.pred_12m
            if (ut?.id) {
              const p = await api.getPrediction(c.complex_id, ut.id).catch(() => null)
              if (p?.pred_12m && p.confidence !== '불가') pred12m = p.pred_12m
            }
            return {
              ...c,
              name: detail.name || c.name,
              unit_type_id: ut?.id ?? c.unit_type_id,
              unit_label: ut?.area_type ? `${ut.area_type}㎡` : c.unit_label,
              area: ut?.exclusive_area || c.area,
              region_code: String(detail.dong_code || c.region_code).slice(0, 5),
              pred_12m: pred12m,
            }
          } catch {
            return c
          }
        })
      )
      if (!cancelled) setCandidates(updated)
    }
    hydrateCandidates()
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // localStorage 자동 저장 (내 정보 백업에 자동 포함)
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ candidates, common }))
    } catch {
      // ignore
    }
  }, [candidates, common])

  // 백엔드와 1:1 동일한 공식으로 실시간 계산
  const result = useMemo(
    () => calcTotalCostCompare({ candidates, ...common }),
    [candidates, common]
  )

  function updateCandidate(idx, patch) {
    setCandidates(prev => prev.map((c, i) => (i === idx ? { ...c, ...patch } : c)))
  }

  function removeCandidate(idx) {
    if (candidates.length <= 1) return
    setCandidates(prev => prev.filter((_, i) => i !== idx))
  }

  function addCandidateSlot() {
    if (candidates.length >= 3) return
    setPickerSlot(candidates.length)
  }

  function handleShareUrl() {
    const idsStr = candidates
      .map(c => `${c.complex_id || 0}:${c.unit_type_id || 0}:${c.price}:${c.floor ?? ''}`)
      .join(',')
    const params = new URLSearchParams()
    params.set('ids', idsStr)
    params.set('cash', String(common.cash))
    params.set('rate', String(common.interest_rate))
    params.set('period', String(common.loan_period))
    setSearchParams(params, { replace: true })
    const url = window.location.href
    navigator.clipboard?.writeText(url).catch(() => {})
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  function applyProfile() {
    setCommon(prev => ({
      ...prev,
      cash: profile.cash || prev.cash,
      annual_income: profile.annual_income || prev.annual_income,
      existing_monthly: profile.existing_monthly ?? prev.existing_monthly,
      is_no_home: profile.is_no_home ?? prev.is_no_home,
      interest_rate: profile.interest_rate || prev.interest_rate,
      loan_period: profile.loan_period || prev.loan_period,
    }))
  }

  const items = result.items || []

  return (
    <div className="space-y-5 max-w-6xl pb-8">
      {pickerSlot !== null && (
        <CandidatePickerModal
          onClose={() => setPickerSlot(null)}
          onSelect={(cand) => {
            if (pickerSlot >= candidates.length) {
              setCandidates(prev => [...prev, cand].slice(0, 3))
            } else {
              updateCandidate(pickerSlot, cand)
            }
            setPickerSlot(null)
          }}
        />
      )}

      {/* 헤더 */}
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-lg sm:text-xl font-bold text-gray-100">후보 단지 총부대비용 통합 비교</h1>
            <span className="px-2 py-0.5 text-xs rounded bg-blue-900/40 border border-blue-700/70 text-blue-300">
              실제 세율표 · 대출 · 손익분기 통합
            </span>
          </div>
          <p className="text-xs sm:text-sm text-gray-400 mt-1">
            후보 2~3개 단지의 LTV·한도캡·취득세(지방세법)·중개보수(VAT)·월 원리금·10년 총비용·손익분기를 한 표에서 비교합니다.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/side-compare"
            className="inline-flex items-center min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 text-xs rounded-lg border border-gray-700 text-gray-300 hover:border-blue-600 hover:text-blue-400 transition-colors"
          >
            시세·점수 비교 ↗
          </Link>
          <button
            onClick={handleShareUrl}
            className="min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 text-xs rounded-lg bg-blue-600/20 border border-blue-600 text-blue-300 hover:bg-blue-600/30 transition-colors"
          >
            {copied ? '✓ 링크 복사됨' : '🔗 비교 조건 공유'}
          </button>
        </div>
      </div>

      {/* 공통 자금·대출 조건 */}
      <div className="card space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h2 className="text-sm font-semibold text-gray-200">공통 조건 (현금 · 대출 · 월세 비교 기준)</h2>
          <button
            onClick={applyProfile}
            className="text-xs text-blue-400 hover:underline"
          >
            내 정보 불러오기
          </button>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs">
          <NumField label="보유 현금 (만원)" value={common.cash} step={1000} onChange={v => setCommon(p => ({ ...p, cash: v }))} hint={fmtMan(common.cash)} />
          <NumField label="부부합산 연소득 (만원)" value={common.annual_income} step={1000} onChange={v => setCommon(p => ({ ...p, annual_income: v }))} hint={fmtMan(common.annual_income)} />
          <NumField label="대출 금리 (%)" value={common.interest_rate} step={0.1} float onChange={v => setCommon(p => ({ ...p, interest_rate: v }))} hint={`심사 ${(common.interest_rate + 3).toFixed(1)}%`} />
          <div>
            <label className="block text-xs text-gray-400 mb-1">대출 기간</label>
            <div className="grid grid-cols-3 gap-1">
              {[20, 30, 40].map(yr => (
                <button
                  key={yr}
                  onClick={() => setCommon(p => ({ ...p, loan_period: yr }))}
                  className={`min-h-[44px] sm:min-h-0 py-2 sm:py-1.5 rounded border text-xs ${common.loan_period === yr ? 'bg-blue-600 border-blue-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300'}`}
                >
                  {yr}년
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">상환 방식</label>
            <div className="grid grid-cols-2 gap-1">
              {[
                { key: 'equal_payment', label: '원리금균등' },
                { key: 'equal_principal', label: '원금균등' },
              ].map(opt => (
                <button
                  key={opt.key}
                  onClick={() => setCommon(p => ({ ...p, repayment_type: opt.key }))}
                  className={`min-h-[44px] sm:min-h-0 py-2 sm:py-1.5 rounded border text-xs ${common.repayment_type === opt.key ? 'bg-blue-600 border-blue-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300'}`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">주택 보유</label>
            <div className="grid grid-cols-2 gap-1">
              {[
                { val: true, label: '무주택' },
                { val: false, label: '1주택+' },
              ].map(opt => (
                <button
                  key={String(opt.val)}
                  onClick={() => setCommon(p => ({ ...p, is_no_home: opt.val }))}
                  className={`min-h-[44px] sm:min-h-0 py-2 sm:py-1.5 rounded border text-xs ${common.is_no_home === opt.val ? 'bg-blue-600 border-blue-500 text-white' : 'bg-gray-800 border-gray-700 text-gray-300'}`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs pt-2 border-t border-gray-800">
          <NumField label="현재 월세 (만원)" value={common.monthly_rent} step={10} onChange={v => setCommon(p => ({ ...p, monthly_rent: v }))} />
          <NumField label="월세 보증금 (만원)" value={common.rent_deposit} step={1000} onChange={v => setCommon(p => ({ ...p, rent_deposit: v }))} hint={fmtMan(common.rent_deposit)} />
          <NumField label="예금 금리 (%)" value={common.deposit_rate} step={0.1} float onChange={v => setCommon(p => ({ ...p, deposit_rate: v }))} />
          <NumField label="등기·법무비 (만원)" value={common.reg_cost} step={10} onChange={v => setCommon(p => ({ ...p, reg_cost: v }))} />
          <NumField label="이사·기타 (만원)" value={common.moving_cost} step={10} onChange={v => setCommon(p => ({ ...p, moving_cost: v }))} />
          <NumField label="기대 연상승률 (%)" value={common.expected_appreciation_pct} step={0.5} float onChange={v => setCommon(p => ({ ...p, expected_appreciation_pct: v }))} hint="기본 0%" />
        </div>
      </div>

      {/* 후보 단지 편집 카드 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {candidates.map((c, idx) => {
          const theme = COL_THEMES[idx % COL_THEMES.length]
          return (
            <div key={idx} className={`rounded-xl p-3.5 border ${theme.border} ${theme.bg} space-y-2.5`}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className={`w-2 h-2 rounded-full ${theme.dot}`} />
                    <span className="text-xs text-gray-400">후보 {idx + 1}</span>
                  </div>
                  <p className="text-sm font-bold text-gray-100 truncate mt-0.5">{c.name}</p>
                  <p className="text-xs text-gray-400">{c.unit_label} (전용 {Number(c.area || 84.9).toFixed(1)}㎡)</p>
                </div>
                <div className="flex items-center gap-1 flex-shrink-0">
                  <button
                    onClick={() => setPickerSlot(idx)}
                    className="min-h-[44px] sm:min-h-0 px-3 py-2 sm:px-2 sm:py-1 text-xs rounded bg-gray-800 border border-gray-700 text-gray-300 hover:border-blue-500"
                  >
                    변경
                  </button>
                  {candidates.length > 1 && (
                    <button
                      onClick={() => removeCandidate(idx)}
                      className="min-w-[44px] min-h-[44px] sm:min-w-0 sm:min-h-0 px-2 py-2 sm:px-1.5 sm:py-1 text-xs rounded bg-gray-800 border border-gray-700 text-gray-400 hover:text-red-400"
                      aria-label="삭제"
                    >
                      ✕
                    </button>
                  )}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <NumField label="검토 매매가 (만원)" value={c.price} step={500} onChange={v => updateCandidate(idx, { price: v })} hint={fmtMan(c.price)} />
                <NumField label="층수" value={c.floor ?? ''} step={1} onChange={v => updateCandidate(idx, { floor: v })} hint={c.floor ? `${c.floor}층` : '-'} />
              </div>
            </div>
          )
        })}
        {candidates.length < 3 && (
          <button
            onClick={addCandidateSlot}
            className="rounded-xl border border-dashed border-gray-700 hover:border-blue-600 p-4 flex flex-col items-center justify-center gap-1 text-gray-400 hover:text-blue-400 transition-colors min-h-[120px]"
          >
            <span className="text-xl">+</span>
            <span className="text-xs font-medium">후보 단지 추가 (최대 3개)</span>
          </button>
        )}
      </div>

      {/* 핵심 통합 비교표 */}
      <div className="card p-0 overflow-hidden">
        <div className="px-4 py-3 border-b border-gray-800 flex items-center justify-between flex-wrap gap-2">
          <h2 className="text-sm font-semibold text-gray-200">후보별 자금·세금·월부담·손익분기 비교표</h2>
          <span className="text-xs text-gray-400">
            출처: 국토부 공고 제2026-883호(LTV) · 지방세법 제11조(취득세) · 공인중개사법 시행규칙 별표1(중개보수)
          </span>
        </div>
        <div className="overflow-x-auto h-scroll-hint">
          <table className="w-full text-xs border-collapse min-w-[600px] tabular-nums">
            <thead>
              <tr className="border-b border-gray-800 bg-gray-900/80">
                <th className="sticky left-0 z-10 bg-gray-900 text-left px-3.5 py-3 text-gray-300 font-medium w-40 border-r border-gray-800">
                  비교 항목
                </th>
                {items.map((it, idx) => {
                  const theme = COL_THEMES[idx % COL_THEMES.length]
                  return (
                    <th key={idx} className="text-right px-3.5 py-3 font-semibold">
                      <div className={`inline-flex items-center gap-1.5 ${theme.text}`}>
                        <span className={`w-2 h-2 rounded-full ${theme.dot}`} />
                        <span>{it.name}</span>
                      </div>
                      <p className="text-xs font-normal text-gray-400 mt-0.5">
                        {it.unit_label} {it.floor ? `· ${it.floor}층` : ''} · {fmtMan(it.price)}
                      </p>
                    </th>
                  )
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/70">
              <CompareRow label="LTV · 규제" items={items} render={it => (
                <div>
                  <span className="font-semibold text-gray-200">LTV {it.sim.ltv_pct}%</span>
                  <span className="block text-xs text-gray-400">{it.sim.region_name} ({it.sim.region_type})</span>
                </div>
              )} />
              <CompareRow label="최대 대출 / 구속요인" items={items} render={it => (
                <div>
                  <span className="font-semibold text-blue-400">{fmtMan(it.sim.max_loan)}</span>
                  <span className="block text-xs text-gray-400">
                    {it.sim.binding_factor} 구속 · 한도캡 {fmtMan(it.sim.loan_cap)} · 스트레스DSR {it.sim.stress_dsr}%
                  </span>
                </div>
              )} />
              <CompareRow label="매매 필요 자기자본" items={items} render={it => (
                <span className="font-semibold text-gray-100">{fmtMan(it.sim.required_cash)}</span>
              )} />
              <CompareRow label="취득세 (지방세법)" items={items} render={it => (
                <div>
                  <span className="font-semibold text-orange-300">{fmtMan(it.acquisition_tax.total_tax)}</span>
                  <span className="block text-xs text-gray-400">
                    {it.acquisition_tax.total_rate}% (취득 {it.acquisition_tax.base_rate}% + 교육 {it.acquisition_tax.edu_rate}% + 농특 {it.acquisition_tax.rural_rate}%)
                  </span>
                </div>
              )} />
              <CompareRow label="중개보수 (VAT 10%)" items={items} render={it => (
                <div>
                  <span className="font-medium text-gray-200">{fmtMan(it.brokerage_fee.total_fee)}</span>
                  <span className="block text-xs text-gray-400">
                    요율 {it.brokerage_fee.rate}% ({fmtMan(it.brokerage_fee.fee_ex_vat)} + VAT {fmtMan(it.brokerage_fee.vat)})
                  </span>
                </div>
              )} />
              <CompareRow label="등기·법무·이사" items={items} render={it => (
                <span className="text-gray-300">{fmtMan(it.reg_cost + it.moving_cost)}</span>
              )} />
              <CompareRow label="부대비용 소계" items={items} render={it => (
                <span className="font-semibold text-amber-300">{fmtMan(it.closing_total)}</span>
              )} />
              <CompareRow label="총투입현금 (자기자본+부대)" highlight items={items} render={it => (
                <div>
                  <span className="text-sm font-bold text-white">{fmtMan(it.total_cash_needed)}</span>
                  <span className={`block text-xs font-medium ${it.total_cash_shortfall > 0 ? 'text-red-400' : 'text-green-400'}`}>
                    {it.total_cash_shortfall > 0
                      ? `보유현금 대비 ${fmtMan(it.total_cash_shortfall)} 부족`
                      : `보유현금 대비 ${fmtMan(common.cash - it.total_cash_needed)} 여유`}
                  </span>
                </div>
              )} />
              <CompareRow label={`월 원리금 (${common.repayment_type === 'equal_principal' ? '원금균등 첫달' : '원리금균등'})`} highlight items={items} render={it => (
                <div>
                  <span className="text-sm font-bold text-blue-300">{fmtMan(it.monthly_payment)}</span>
                  <span className="block text-xs text-gray-400">
                    초기 이자 {fmtMan(it.first_month_interest)} · 현재 월세 대비 {it.monthly_payment - common.monthly_rent >= 0 ? '+' : ''}{(it.monthly_payment - common.monthly_rent).toFixed(1)}만
                  </span>
                </div>
              )} />
              <CompareRow label="10년 총비용 (원리금+부대)" items={items} render={it => (
                <div>
                  <span className="font-semibold text-gray-200">{fmtMan(it.total_cost_10y)}</span>
                  <span className="block text-xs text-gray-400">
                    월세 10년 순비용({fmtMan(result.common.hold_10y_pretax)}) 대비{' '}
                    <span className={it.diff_vs_hold_10y_pretax <= 0 ? 'text-green-400' : 'text-orange-400'}>
                      {it.diff_vs_hold_10y_pretax >= 0 ? '+' : ''}{fmtMan(it.diff_vs_hold_10y_pretax)}
                    </span>
                  </span>
                </div>
              )} />
              <CompareRow label={`${common.hold_years}년 손익분기 집값`} items={items} render={it => (
                <div>
                  <span className="font-semibold text-emerald-300">{fmtMan(it.hold_vs_buy.primary.breakeven_pretax)}</span>
                  <span className="block text-xs text-gray-400">
                    필요 상승 +{it.hold_vs_buy.primary.required_rise_pct_pretax}% (부대 제외 {fmtMan(it.hold_vs_buy.primary.breakeven_pretax_ex_acq)})
                  </span>
                </div>
              )} />
              <CompareRow label="AI 12개월 예측가" items={items} render={it => (
                it.pred_12m ? (
                  <div>
                    <span className="font-semibold text-orange-300">{fmtMan(it.pred_12m)}</span>
                    <span className={`block text-xs ${it.pred_12m >= it.price ? 'text-green-400' : 'text-red-400'}`}>
                      검토가 대비 {it.pred_12m >= it.price ? '+' : ''}{(((it.pred_12m - it.price) / it.price) * 100).toFixed(1)}%
                    </span>
                  </div>
                ) : <span className="text-gray-400">미조회</span>
              )} />
            </tbody>
          </table>
        </div>
      </div>

      {/* 금리(4.5/5.1/6.0%) × 기간(1/2/3년) 손익분기 민감도 비교 */}
      {items.length > 0 && (
        <div className="card space-y-3">
          <div>
            <h2 className="text-sm font-semibold text-gray-200">금리 × 보유기간 손익분기 집값 민감도 (취득·중개 포함, 세전)</h2>
            <p className="text-xs text-gray-400 mt-0.5">
              각 후보 단지별 금리 4.5% / 5.1% / 6.0% 및 보유 1·2·3년 기준 손익분기 매매가입니다.
            </p>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
            {items.map((it, idx) => {
              const theme = COL_THEMES[idx % COL_THEMES.length]
              return (
                <div key={idx} className="rounded-lg bg-gray-800/45 p-3">
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className={`inline-flex items-center gap-1.5 text-xs font-bold ${theme.text} truncate`}>
                      <span className={`w-2 h-2 rounded-full flex-shrink-0 ${theme.dot}`} />
                      <span className="truncate">{it.name}</span>
                    </span>
                    <span className="text-xs text-gray-400 tabular-nums flex-shrink-0">{fmtMan(it.price)}</span>
                  </div>
                  <table className="w-full text-xs tabular-nums">
                    <thead>
                      <tr className="text-gray-400 border-b border-gray-700/70">
                        <th className="text-left pb-1.5 font-medium">금리</th>
                        <th className="text-right pb-1.5 font-medium">1년</th>
                        <th className="text-right pb-1.5 font-medium">2년</th>
                        <th className="text-right pb-1.5 font-medium">3년</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-700/50">
                      {(it.hold_vs_buy?.sensitivity || []).map(row => (
                        <tr key={row.loan_rate} className={Math.abs(row.loan_rate - common.interest_rate) < 0.01 ? 'bg-gray-800 font-semibold' : ''}>
                          <td className="py-1.5 text-gray-300">{row.loan_rate.toFixed(1)}%</td>
                          <td className="py-1.5 text-right text-gray-200">{fmtMan(row.y1.breakeven_pretax)}</td>
                          <td className="py-1.5 text-right text-gray-200">{fmtMan(row.y2.breakeven_pretax)}</td>
                          <td className="py-1.5 text-right text-gray-200">{fmtMan(row.y3.breakeven_pretax)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

function CompareRow({ label, items, render, highlight = false }) {
  return (
    <tr className={highlight ? 'bg-gray-800/40' : 'hover:bg-gray-800/20'}>
      <td className={`sticky left-0 z-10 px-3.5 py-2.5 border-r border-gray-800 font-medium ${highlight ? 'bg-gray-800/95 text-gray-100' : 'bg-gray-900/95 text-gray-300'}`}>
        {label}
      </td>
      {items.map((it, idx) => (
        <td key={idx} className="px-3.5 py-2.5 text-right align-top">
          {render(it)}
        </td>
      ))}
    </tr>
  )
}

function NumField({ label, value, onChange, step = 100, float = false, hint }) {
  return (
    <div>
      <label className="block text-xs text-gray-400 mb-1 truncate">{label}</label>
      <input
        type="number"
        step={step}
        value={value}
        onChange={e => {
          const raw = e.target.value
          if (raw === '') { onChange(0); return }
          onChange(float ? parseFloat(raw) || 0 : parseInt(raw, 10) || 0)
        }}
        className="w-full px-2.5 py-1.5 text-xs bg-gray-800 border border-gray-700 rounded-lg text-gray-100 tabular-nums focus:outline-none focus:border-blue-500"
      />
      {hint && <p className="text-xs text-gray-400 mt-0.5 text-right tabular-nums">{hint}</p>}
    </div>
  )
}
