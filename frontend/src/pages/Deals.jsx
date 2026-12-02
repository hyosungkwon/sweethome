import { useState, useEffect, useMemo } from 'react'
import { api } from '../api/client'
import { formatPrice } from '../constants/regionRules'
import ComplexDetailModal from '../components/ComplexDetailModal'

export const DEALS_STORAGE_KEY = 'sweethome_deals_v1'

const CHECKLIST_ITEMS = [
  { key: 'registry', label: '등기부등본' },
  { key: 'resident', label: '전입세대' },
  { key: 'lease', label: '임대차' },
  { key: 'sunlight', label: '일조' },
  { key: 'defect', label: '하자' },
]

const STATUS_META = {
  관심: { cls: 'bg-blue-900/30 border-blue-700 text-blue-300' },
  협의: { cls: 'bg-orange-900/30 border-orange-700 text-orange-300' },
  포기: { cls: 'bg-gray-800 border-gray-700 text-gray-500' },
}

function loadDeals() {
  try {
    return JSON.parse(localStorage.getItem(DEALS_STORAGE_KEY) || '[]')
  } catch {
    return []
  }
}

function saveDeals(list) {
  localStorage.setItem(DEALS_STORAGE_KEY, JSON.stringify(list))
}

function Sparkline({ history }) {
  if (!history || history.length < 2) return null
  const prices = history.map(h => h.price)
  const min = Math.min(...prices)
  const max = Math.max(...prices)
  const range = Math.max(1, max - min)
  const w = 100
  const h = 24
  const pts = prices.map((p, i) => {
    const x = (i / (prices.length - 1)) * w
    const y = h - 3 - ((p - min) / range) * (h - 6)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
  const trendDown = prices[prices.length - 1] < prices[0]
  return (
    <svg width={w} height={h} className="overflow-visible flex-shrink-0">
      <polyline fill="none" stroke={trendDown ? '#22c55e' : '#f97316'} strokeWidth="1.8" points={pts} />
    </svg>
  )
}

const EMPTY_FORM = {
  complex_id: null,
  complex_name: '',
  dong: '',
  ho: '',
  floor: '',
  direction: '남향',
  area: '84',
  asking_price: '',
  checked_date: new Date().toISOString().slice(0, 10),
  agent: '',
  memo: '',
  status: '관심',
}

export default function Deals() {
  const [deals, setDeals] = useState(loadDeals)
  const [statusFilter, setStatusFilter] = useState('전체')
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [searchQ, setSearchQ] = useState('')
  const [searchHits, setSearchHits] = useState([])
  const [floorComparisons, setFloorComparisons] = useState({})
  const [priceLogDraft, setPriceLogDraft] = useState({})
  const [selectedComplexId, setSelectedComplexId] = useState(null)

  useEffect(() => {
    saveDeals(deals)
  }, [deals])

  // 단지 검색 자동완성
  useEffect(() => {
    const q = searchQ.trim()
    if (!q) { setSearchHits([]); return }
    let cancelled = false
    const t = setTimeout(() => {
      api.searchComplexes({ q, limit: 6 })
        .then(res => { if (!cancelled) setSearchHits(res) })
        .catch(() => {})
    }, 180)
    return () => { cancelled = true; clearTimeout(t) }
  }, [searchQ])

  // 등록된 매물의 단지별 층수 구간 시세(B-3) 자동 조회
  useEffect(() => {
    const uniqueCids = [...new Set(deals.map(d => d.complex_id).filter(Boolean))]
    for (const cid of uniqueCids) {
      if (floorComparisons[cid]) continue
      api.getFloorStats(cid, { period: '3y' })
        .then(fs => setFloorComparisons(prev => ({ ...prev, [cid]: fs })))
        .catch(() => {})
    }
  }, [deals, floorComparisons])

  function openNew() {
    setEditingId(null)
    setForm({ ...EMPTY_FORM, checked_date: new Date().toISOString().slice(0, 10) })
    setSearchQ('')
    setShowForm(true)
  }

  function openEdit(d) {
    setEditingId(d.id)
    setForm({
      complex_id: d.complex_id || null,
      complex_name: d.complex_name || '',
      dong: d.dong || '',
      ho: d.ho || '',
      floor: d.floor ?? '',
      direction: d.direction || '남향',
      area: d.area || '84',
      asking_price: d.asking_price || '',
      checked_date: d.checked_date || new Date().toISOString().slice(0, 10),
      agent: d.agent || '',
      memo: d.memo || '',
      status: d.status || '관심',
    })
    setSearchQ(d.complex_name || '')
    setShowForm(true)
  }

  function handleSave(e) {
    e.preventDefault()
    const name = (form.complex_name || searchQ).trim()
    const price = Number(form.asking_price)
    if (!name || !price) return

    if (editingId) {
      setDeals(prev => prev.map(d => {
        if (d.id !== editingId) return d
        const hist = [...(d.price_history || [])]
        if (d.asking_price !== price) {
          hist.push({ date: new Date().toISOString().slice(0, 10), price })
        }
        return {
          ...d,
          ...form,
          complex_name: name,
          floor: form.floor !== '' ? Number(form.floor) : null,
          asking_price: price,
          price_history: hist,
        }
      }))
    } else {
      const item = {
        id: Date.now(),
        ...form,
        complex_name: name,
        floor: form.floor !== '' ? Number(form.floor) : null,
        asking_price: price,
        checklist: { registry: false, resident: false, lease: false, sunlight: false, defect: false },
        price_history: [{ date: form.checked_date, price }],
        created_at: new Date().toISOString(),
      }
      setDeals(prev => [item, ...prev])
    }
    setShowForm(false)
  }

  function toggleChecklist(dealId, key) {
    setDeals(prev => prev.map(d => {
      if (d.id !== dealId) return d
      return {
        ...d,
        checklist: { ...(d.checklist || {}), [key]: !d.checklist?.[key] },
      }
    }))
  }

  function changeStatus(dealId, nextStatus) {
    setDeals(prev => prev.map(d => (d.id === dealId ? { ...d, status: nextStatus } : d)))
  }

  function addPriceChange(dealId) {
    const val = Number(priceLogDraft[dealId])
    if (!val || val <= 0) return
    setDeals(prev => prev.map(d => {
      if (d.id !== dealId) return d
      const hist = [...(d.price_history || []), { date: new Date().toISOString().slice(0, 10), price: val }]
      return { ...d, asking_price: val, price_history: hist }
    }))
    setPriceLogDraft(prev => ({ ...prev, [dealId]: '' }))
  }

  function removeDeal(dealId) {
    if (!window.confirm('이 매물 후보를 삭제할까요?')) return
    setDeals(prev => prev.filter(d => d.id !== dealId))
  }

  function getFloorDiffText(deal) {
    if (!deal.complex_id || deal.floor == null || !deal.asking_price) return null
    const fs = floorComparisons[deal.complex_id]
    if (!fs?.tiers?.length) return null
    const f = Number(deal.floor)
    const tierKey = f <= 5 ? 'low' : f <= 15 ? 'mid' : 'high'
    const tier = fs.tiers.find(t => t.key === tierKey)
    if (!tier || tier.insufficient || !tier.avg_price) return null
    const diffPct = Number((((deal.asking_price - tier.avg_price) / tier.avg_price) * 100).toFixed(1))
    const label = tierKey === 'low' ? '저층' : tierKey === 'mid' ? '중층' : '고층'
    return {
      label: `${label} 평균(${formatPrice(tier.avg_price)}) 대비 ${diffPct > 0 ? `+${diffPct}%` : `${diffPct}%`}`,
      cheap: diffPct <= -2,
    }
  }

  const visibleDeals = useMemo(() => {
    if (statusFilter === '전체') return deals
    return deals.filter(d => d.status === statusFilter)
  }, [deals, statusFilter])

  return (
    <div className="space-y-5 max-w-4xl">
      {selectedComplexId && (
        <ComplexDetailModal complexId={selectedComplexId} onClose={() => setSelectedComplexId(null)} />
      )}

      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-lg sm:text-xl font-bold text-gray-100">매물(호실) 트래커</h1>
          <p className="text-xs sm:text-sm text-gray-500 mt-0.5">
            관심 호실의 호가 변동·현장 체크리스트(등기부등본·전입세대·임대차·일조·하자)를 관리합니다 (내 정보 백업에 자동 포함)
          </p>
        </div>
        <button
          type="button"
          onClick={openNew}
          className="px-3.5 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg transition-colors"
        >
          + 매물 후보 추가
        </button>
      </div>

      {/* 상태 필터 탭 */}
      <div className="flex items-center gap-1.5 flex-wrap">
        {['전체', '관심', '협의', '포기'].map(st => {
          const cnt = st === '전체' ? deals.length : deals.filter(d => d.status === st).length
          return (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                statusFilter === st
                  ? 'bg-blue-600 border-blue-600 text-white font-medium'
                  : 'bg-gray-900 border-gray-800 text-gray-400 hover:text-gray-200'
              }`}
            >
              {st} ({cnt})
            </button>
          )
        })}
      </div>

      {/* 등록/수정 폼 */}
      {showForm && (
        <form onSubmit={handleSave} className="card space-y-3 border-blue-800/70">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-gray-200">{editingId ? '매물 수정' : '새 매물 후보 등록'}</h2>
            <button type="button" onClick={() => setShowForm(false)} className="text-xs text-gray-400 hover:text-gray-200">닫기</button>
          </div>

          <div className="relative">
            <label className="block text-xs text-gray-400 mb-1">단지명 (검색 선택 시 층별 시세 자동 연동)</label>
            <input
              type="text"
              value={searchQ}
              onChange={e => { setSearchQ(e.target.value); setForm(f => ({ ...f, complex_name: e.target.value, complex_id: null })) }}
              placeholder="예: 기흥역더퍼스트푸르지오"
              required
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
            />
            {searchHits.length > 0 && !form.complex_id && (
              <div className="absolute z-20 mt-1 w-full bg-gray-900 border border-gray-700 rounded-lg shadow-xl max-h-48 overflow-y-auto">
                {searchHits.map(c => (
                  <button
                    type="button"
                    key={c.id}
                    onClick={() => {
                      setForm(f => ({ ...f, complex_id: c.id, complex_name: c.name }))
                      setSearchQ(c.name)
                      setSearchHits([])
                    }}
                    className="w-full text-left px-3 py-2 text-xs text-gray-200 hover:bg-gray-800 flex justify-between"
                  >
                    <span>{c.name}</span>
                    <span className="text-blue-400">{formatPrice(c.recent_price)}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
            <div>
              <label className="block text-gray-400 mb-1">동</label>
              <input value={form.dong} onChange={e => setForm({ ...form, dong: e.target.value })} placeholder="102동" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">호</label>
              <input value={form.ho} onChange={e => setForm({ ...form, ho: e.target.value })} placeholder="803호" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">층</label>
              <input type="number" value={form.floor} onChange={e => setForm({ ...form, floor: e.target.value })} placeholder="8" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">향</label>
              <input value={form.direction} onChange={e => setForm({ ...form, direction: e.target.value })} placeholder="남향" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">전용면적 (㎡)</label>
              <input value={form.area} onChange={e => setForm({ ...form, area: e.target.value })} placeholder="84" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">호가 (만원 · 9.7억=97000)</label>
              <input type="number" required value={form.asking_price} onChange={e => setForm({ ...form, asking_price: e.target.value })} placeholder="97000" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">확인일</label>
              <input type="date" value={form.checked_date} onChange={e => setForm({ ...form, checked_date: e.target.value })} className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">중개사 (선택)</label>
              <input value={form.agent} onChange={e => setForm({ ...form, agent: e.target.value })} placeholder="OO공인" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
          </div>

          <div className="text-xs">
            <label className="block text-gray-400 mb-1">메모</label>
            <input value={form.memo} onChange={e => setForm({ ...form, memo: e.target.value })} placeholder="급매 사유, 확장/수리 상태, 입주 가능일 등" className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="px-3 py-1.5 text-xs bg-gray-800 text-gray-300 rounded-lg">취소</button>
            <button type="submit" className="px-4 py-1.5 text-xs bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg">저장</button>
          </div>
        </form>
      )}

      {/* 매물 카드 리스트 */}
      {visibleDeals.length === 0 ? (
        <div className="card text-center py-12 space-y-2">
          <p className="text-sm text-gray-400">등록된 매물 후보가 없습니다.</p>
          <p className="text-xs text-gray-500">예: &quot;기흥역더퍼스트푸르지오 102동 803호 9.7억&quot;처럼 비교할 호실을 등록해 보세요.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {visibleDeals.map(d => {
            const doneCount = CHECKLIST_ITEMS.filter(c => d.checklist?.[c.key]).length
            const checkPct = Math.round((doneCount / CHECKLIST_ITEMS.length) * 100)
            const floorDiff = getFloorDiffText(d)
            return (
              <div key={d.id} className="card space-y-3">
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className={`px-2 py-0.5 text-[11px] rounded border ${STATUS_META[d.status]?.cls || ''}`}>{d.status}</span>
                      <button
                        type="button"
                        onClick={() => d.complex_id && setSelectedComplexId(d.complex_id)}
                        className={`text-sm font-bold text-gray-100 ${d.complex_id ? 'hover:text-blue-400 underline-offset-2 hover:underline' : ''}`}
                      >
                        {d.complex_name}
                      </button>
                      <span className="text-xs text-gray-400">
                        {[d.dong, d.ho, d.floor != null ? `${d.floor}층` : null, d.direction, d.area ? `${d.area}㎡` : null].filter(Boolean).join(' · ')}
                      </span>
                    </div>
                    {floorDiff && (
                      <p className={`text-[11px] mt-1 ${floorDiff.cheap ? 'text-emerald-400 font-medium' : 'text-gray-400'}`}>
                        📊 {floorDiff.label}
                      </p>
                    )}
                    {d.memo && <p className="text-xs text-gray-400 mt-1">{d.memo}</p>}
                    <p className="text-[11px] text-gray-600 mt-0.5">
                      확인 {d.checked_date}{d.agent ? ` · ${d.agent}` : ''}
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    <Sparkline history={d.price_history} />
                    <div className="text-right">
                      <p className="text-lg font-bold text-blue-400">{formatPrice(d.asking_price)}</p>
                      <div className="flex items-center gap-1.5 justify-end mt-1 text-[11px]">
                        <button type="button" onClick={() => openEdit(d)} className="text-gray-400 hover:text-gray-200">수정</button>
                        <button type="button" onClick={() => removeDeal(d.id)} className="text-red-400/80 hover:text-red-300">삭제</button>
                      </div>
                    </div>
                  </div>
                </div>

                {/* 체크리스트 5항목 + 진행률 */}
                <div className="pt-2 border-t border-gray-800 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-gray-400">
                    <span>현장/권리 체크리스트</span>
                    <span className={checkPct === 100 ? 'text-green-400 font-semibold' : ''}>{doneCount}/{CHECKLIST_ITEMS.length} ({checkPct}%)</span>
                  </div>
                  <div className="h-1 bg-gray-800 rounded-full overflow-hidden">
                    <div className="h-full bg-green-500 rounded-full transition-all" style={{ width: `${checkPct}%` }} />
                  </div>
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {CHECKLIST_ITEMS.map(item => {
                      const checked = Boolean(d.checklist?.[item.key])
                      return (
                        <button
                          key={item.key}
                          type="button"
                          onClick={() => toggleChecklist(d.id, item.key)}
                          className={`px-2 py-1 text-[11px] rounded-md border transition-colors ${
                            checked
                              ? 'bg-green-900/30 border-green-700 text-green-300'
                              : 'bg-gray-800/70 border-gray-700 text-gray-400 hover:text-gray-200'
                          }`}
                        >
                          {checked ? '☑' : '☐'} {item.label}
                        </button>
                      )
                    })}
                  </div>
                </div>

                {/* 상태 변경 + 호가 변동 기록 */}
                <div className="pt-2 border-t border-gray-800 flex items-center justify-between gap-2 flex-wrap text-xs">
                  <div className="flex items-center gap-1">
                    {['관심', '협의', '포기'].map(st => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => changeStatus(d.id, st)}
                        className={`px-2 py-1 rounded text-[11px] border ${
                          d.status === st ? STATUS_META[st].cls : 'bg-gray-900 border-gray-800 text-gray-500'
                        }`}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      placeholder="변경 호가(만)"
                      value={priceLogDraft[d.id] || ''}
                      onChange={e => setPriceLogDraft(prev => ({ ...prev, [d.id]: e.target.value }))}
                      className="w-28 px-2 py-1 bg-gray-800 border border-gray-700 rounded text-xs text-gray-200"
                    />
                    <button
                      type="button"
                      onClick={() => addPriceChange(d.id)}
                      className="px-2 py-1 bg-gray-800 hover:bg-gray-700 border border-gray-700 rounded text-[11px] text-gray-200"
                    >
                      호가 갱신
                    </button>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
