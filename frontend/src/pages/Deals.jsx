import { useState, useEffect, useMemo } from 'react'
import { api } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import { formatPrice, simulateLoan } from '../constants/regionRules'
import { getSameFloorRecent } from '../utils/marketAnalytics'
import ComplexDetailModal from '../components/ComplexDetailModal'

export const DEALS_STORAGE_KEY = 'sweethome_deals_v1'
const MAX_PHOTO_BYTES = 1024 * 1024 // 호실당 로컬 사진 총 1MB 제한 (B-2)

// B-2: 체크리스트 5 → 12항목 확장 (기존 5개 key 호환 유지)
const CHECKLIST_ITEMS = [
  { key: 'registry', label: '등기부·근저당/채권최고액' },
  { key: 'resident', label: '전입세대·확정일자/전입' },
  { key: 'lease', label: '세입자 보증금·만기일' },
  { key: 'mgmt_fee', label: '관리비(최근 3개월)' },
  { key: 'parking', label: '주차 가능 대수' },
  { key: 'sunlight', label: '소음·향·조망·일조' },
  { key: 'defect', label: '누수·결로·곰팡이·하자' },
  { key: 'school_route', label: '학군·통학로' },
  { key: 'remodel', label: '재건축·리모델링' },
  { key: 'floor_noise', label: '층간소음' },
  { key: 'common_area', label: '공용부분 상태' },
  { key: 'move_in', label: '입주 가능일' },
]

const STATUS_META = {
  관심: { cls: 'bg-blue-900/30 border-blue-700 text-blue-300' },
  협의: { cls: 'bg-orange-900/30 border-orange-700 text-orange-300' },
  포기: { cls: 'bg-gray-800 border-gray-700 text-gray-500' },
}

function localTodayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function daysUntilDate(ymd) {
  if (!ymd || !/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return null
  const [y, m, d] = ymd.split('-').map(Number)
  const target = new Date(y, m - 1, d)
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.round((target.getTime() - today.getTime()) / 86400000)
}

function defaultChecklist() {
  return Object.fromEntries(CHECKLIST_ITEMS.map(item => [item.key, false]))
}

function normalizeDeal(d) {
  return {
    schema_version: 'deals_v2',
    ...d,
    checklist: { ...defaultChecklist(), ...(d.checklist || {}) },
    photos: Array.isArray(d.photos) ? d.photos : [],
  }
}

function loadDeals() {
  try {
    const raw = JSON.parse(localStorage.getItem(DEALS_STORAGE_KEY) || '[]')
    return Array.isArray(raw) ? raw.map(normalizeDeal) : []
  } catch {
    return []
  }
}

function saveDeals(list) {
  try {
    localStorage.setItem(DEALS_STORAGE_KEY, JSON.stringify(list.map(normalizeDeal)))
  } catch {
    alert('로컬 저장소 용량이 부족합니다. 사진 크기를 줄이거나 일부 사진을 삭제해 주세요.')
  }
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
  region_code: '41463',
  dong: '',
  ho: '',
  floor: '',
  direction: '남향',
  area: '84',
  asking_price: '',
  checked_date: localTodayStr(),
  recheck_date: '',
  tenant_expiry: '',
  mortgage_amount: '',
  mgmt_fee: '',
  parking_info: '',
  agent: '',
  agent_phone: '',
  memo: '',
  status: '관심',
  photos: [],
}

export default function Deals() {
  const { profile } = useProfile()
  const [deals, setDeals] = useState(loadDeals)
  const [statusFilter, setStatusFilter] = useState('전체')
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [searchQ, setSearchQ] = useState('')
  const [searchHits, setSearchHits] = useState([])
  const [complexDataMap, setComplexDataMap] = useState({})
  const [priceLogDraft, setPriceLogDraft] = useState({})
  const [selectedComplexId, setSelectedComplexId] = useState(null)
  const [photoError, setPhotoError] = useState('')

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

  // 등록된 매물의 단지별 층수 통계·실거래·전월세·규제코드 자동 조회 (B-2 자동 비교 카드)
  useEffect(() => {
    const uniqueCids = [...new Set(deals.map(d => d.complex_id).filter(Boolean))]
    for (const cid of uniqueCids) {
      if (complexDataMap[cid]) continue
      Promise.all([
        api.getFloorStats(cid, { period: '3y' }).catch(() => null),
        api.getPrices(cid, { period: '3y', includeDirect: false }).catch(() => []),
        api.getRentMetrics(cid).catch(() => null),
        api.getComplexDetail(cid).catch(() => null),
      ]).then(([floorStats, txs, rentMetrics, detail]) => {
        setComplexDataMap(prev => ({
          ...prev,
          [cid]: {
            floorStats,
            txs: txs || [],
            rentMetrics,
            region_code: String(detail?.dong_code || '41463').slice(0, 5),
          },
        }))
      })
    }
  }, [deals, complexDataMap])

  // D-day 7일 이내 경고 목록 (세입자 만기 · 등기부 재확인일)
  const urgentAlerts = useMemo(() => {
    const list = []
    for (const d of deals) {
      if (d.status === '포기') continue
      const label = [d.complex_name, d.dong, d.ho].filter(Boolean).join(' ')
      const checks = [
        { type: '세입자 만기', date: d.tenant_expiry },
        { type: '재확인일', date: d.recheck_date },
      ]
      for (const c of checks) {
        const days = daysUntilDate(c.date)
        if (days != null && days <= 7) {
          list.push({ id: `${d.id}-${c.type}`, label, type: c.type, date: c.date, days })
        }
      }
    }
    return list.sort((a, b) => a.days - b.days)
  }, [deals])

  function openNew() {
    setEditingId(null)
    setForm({ ...EMPTY_FORM, checked_date: localTodayStr() })
    setSearchQ('')
    setPhotoError('')
    setShowForm(true)
  }

  function openEdit(d) {
    setEditingId(d.id)
    setForm({
      complex_id: d.complex_id || null,
      complex_name: d.complex_name || '',
      region_code: d.region_code || '41463',
      dong: d.dong || '',
      ho: d.ho || '',
      floor: d.floor ?? '',
      direction: d.direction || '남향',
      area: d.area || '84',
      asking_price: d.asking_price || '',
      checked_date: d.checked_date || localTodayStr(),
      recheck_date: d.recheck_date || '',
      tenant_expiry: d.tenant_expiry || '',
      mortgage_amount: d.mortgage_amount ?? '',
      mgmt_fee: d.mgmt_fee ?? '',
      parking_info: d.parking_info || '',
      agent: d.agent || '',
      agent_phone: d.agent_phone || '',
      memo: d.memo || '',
      status: d.status || '관심',
      photos: Array.isArray(d.photos) ? d.photos : [],
    })
    setSearchQ(d.complex_name || '')
    setPhotoError('')
    setShowForm(true)
  }

  function handleAddPhotos(e) {
    setPhotoError('')
    const files = Array.from(e.target.files || [])
    if (!files.length) return
    const currentBytes = (form.photos || []).reduce((acc, p) => acc + (p.dataUrl?.length || 0) * 0.75, 0)
    let runningBytes = currentBytes

    for (const file of files) {
      if (runningBytes + file.size > MAX_PHOTO_BYTES) {
        setPhotoError('임장 사진은 호실당 총 1MB 이하로만 로컬 저장할 수 있습니다.')
        continue
      }
      runningBytes += file.size
      const reader = new FileReader()
      reader.onload = () => {
        const dataUrl = String(reader.result || '')
        setForm(prev => {
          const next = [...(prev.photos || []), { id: Date.now() + Math.random(), name: file.name, dataUrl }]
          const totalBytes = next.reduce((a, x) => a + (x.dataUrl?.length || 0) * 0.75, 0)
          if (totalBytes > MAX_PHOTO_BYTES) {
            setPhotoError('총 1MB 제한을 초과하여 추가되지 않았습니다.')
            return prev
          }
          return { ...prev, photos: next }
        })
      }
      reader.readAsDataURL(file)
    }
    e.target.value = ''
  }

  function handleSave(e) {
    e.preventDefault()
    const name = (form.complex_name || searchQ).trim()
    const price = Number(form.asking_price)
    if (!name || !price) return

    const payload = {
      ...form,
      schema_version: 'deals_v2',
      complex_name: name,
      floor: form.floor !== '' ? Number(form.floor) : null,
      asking_price: price,
      mortgage_amount: form.mortgage_amount !== '' ? Number(form.mortgage_amount) : null,
      mgmt_fee: form.mgmt_fee !== '' ? Number(form.mgmt_fee) : null,
      photos: form.photos || [],
    }

    if (editingId) {
      setDeals(prev => prev.map(d => {
        if (d.id !== editingId) return d
        const hist = [...(d.price_history || [])]
        if (d.asking_price !== price) {
          hist.push({ date: localTodayStr(), price })
        }
        return { ...d, ...payload, price_history: hist }
      }))
    } else {
      const item = {
        id: Date.now(),
        ...payload,
        checklist: defaultChecklist(),
        price_history: [{ date: form.checked_date || localTodayStr(), price }],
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
        checklist: { ...(d.checklist || defaultChecklist()), [key]: !d.checklist?.[key] },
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
      const hist = [...(d.price_history || []), { date: localTodayStr(), price: val }]
      return { ...d, asking_price: val, price_history: hist }
    }))
    setPriceLogDraft(prev => ({ ...prev, [dealId]: '' }))
  }

  function removeDeal(dealId) {
    if (!window.confirm('이 매물 후보를 삭제할까요?')) return
    setDeals(prev => prev.filter(d => d.id !== dealId))
  }

  function getAutoComparison(deal) {
    if (!deal.asking_price) return null
    const info = deal.complex_id ? complexDataMap[deal.complex_id] : null
    const regionCode = info?.region_code || deal.region_code || '41463'

    // 1) 층수 구간 평균 대비
    let tierDiff = null
    if (info?.floorStats?.tiers?.length && deal.floor != null) {
      const f = Number(deal.floor)
      const tierKey = f <= 5 ? 'low' : f <= 15 ? 'mid' : 'high'
      const tier = info.floorStats.tiers.find(t => t.key === tierKey)
      if (tier && !tier.insufficient && tier.avg_price) {
        const diffPct = Number((((deal.asking_price - tier.avg_price) / tier.avg_price) * 100).toFixed(1))
        const label = tierKey === 'low' ? '저층' : tierKey === 'mid' ? '중층' : '고층'
        tierDiff = { label, avg: tier.avg_price, diffPct }
      }
    }

    // 2) 같은 층 최근 5건 중위가 대비 (B-2)
    let sameFloorDiff = null
    if (info?.txs?.length && deal.floor != null) {
      const targetArea = parseFloat(deal.area)
      const areaScoped = !isNaN(targetArea)
        ? info.txs.filter(t => t.area != null && Math.abs(t.area - targetArea) <= 5)
        : info.txs
      const recent5 = getSameFloorRecent(areaScoped.length ? areaScoped : info.txs, Number(deal.floor), 0)
      if (recent5.length > 0) {
        const sorted = recent5.map(r => r.price).sort((a, b) => a - b)
        const mid = Math.floor(sorted.length / 2)
        const med = sorted.length % 2 === 0 ? Math.round((sorted[mid - 1] + sorted[mid]) / 2) : sorted[mid]
        const diffPct = med > 0 ? Number((((deal.asking_price - med) / med) * 100).toFixed(1)) : null
        sameFloorDiff = { count: recent5.length, median: med, diffPct }
      }
    }

    // 3) 전세가율·갭 (실거래 없으면 null 유지)
    const rm = info?.rentMetrics
    const rentSummary = rm?.jeonse_price
      ? { jeonse_price: rm.jeonse_price, jeonse_ratio: Number(((rm.jeonse_price / deal.asking_price) * 100).toFixed(1)), gap: deal.asking_price - rm.jeonse_price }
      : null

    // 4) 예상 월 원리금 (B-1/simulateLoan 정본)
    const sim = simulateLoan({
      property_price: deal.asking_price,
      cash: profile.cash || 45000,
      annual_income: profile.annual_income || 20000,
      existing_monthly: profile.existing_monthly || 0,
      is_no_home: profile.is_no_home ?? true,
      interest_rate: profile.interest_rate || 5.1,
      loan_period: profile.loan_period || 30,
      region_code: regionCode,
    })

    return { tierDiff, sameFloorDiff, rentSummary, sim }
  }

  const visibleDeals = useMemo(() => {
    if (statusFilter === '전체') return deals
    return deals.filter(d => d.status === statusFilter)
  }, [deals, statusFilter])

  return (
    <div className="space-y-5 max-w-4xl pb-8">
      {selectedComplexId && (
        <ComplexDetailModal complexId={selectedComplexId} onClose={() => setSelectedComplexId(null)} />
      )}

      {/* D-day 7일 이내 경고 배너 (B-2 #4) */}
      {urgentAlerts.length > 0 && (
        <div className="rounded-xl border border-amber-600/70 bg-amber-950/30 px-4 py-3 space-y-1.5">
          <p className="text-xs font-bold text-amber-300">⏰ 7일 이내 일정·만기 알림 ({urgentAlerts.length}건)</p>
          <div className="space-y-1">
            {urgentAlerts.map(a => (
              <p key={a.id} className="text-xs text-amber-100">
                • <b>{a.label}</b> — {a.type} ({a.date}){' '}
                <span className={`font-bold ${a.days <= 0 ? 'text-red-400' : 'text-amber-300'}`}>
                  {a.days < 0 ? `D+${Math.abs(a.days)} 경과` : a.days === 0 ? 'D-DAY' : `D-${a.days}`}
                </span>
              </p>
            ))}
          </div>
        </div>
      )}

      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-lg sm:text-xl font-bold text-gray-100">매물(호실) 임장 트래커</h1>
          <p className="text-xs sm:text-sm text-gray-500 mt-0.5">
            12항목 임장 체크리스트 · 세입자 만기 D-day · 같은 층 최근 5건 비교 · 예상 월 원리금 · 사진(≤1MB) 로컬 저장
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
            <label className="block text-xs text-gray-400 mb-1">단지명 (검색 선택 시 층별·같은 층 5건 시세 자동 연동)</label>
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
                      setForm(f => ({
                        ...f,
                        complex_id: c.id,
                        complex_name: c.name,
                        region_code: String(c.dong_code || '41463').slice(0, 5),
                      }))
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
              <label className="block text-gray-400 mb-1">등기부·임장 재확인일</label>
              <input type="date" value={form.recheck_date} onChange={e => setForm({ ...form, recheck_date: e.target.value })} className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
          </div>

          {/* 호실 상세 임장 필드 (B-2 #2) */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs pt-2 border-t border-gray-800">
            <div>
              <label className="block text-gray-400 mb-1">세입자 만기일 (D-day)</label>
              <input type="date" value={form.tenant_expiry} onChange={e => setForm({ ...form, tenant_expiry: e.target.value })} className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">근저당·채권최고액 (만원)</label>
              <input type="number" value={form.mortgage_amount} onChange={e => setForm({ ...form, mortgage_amount: e.target.value })} placeholder="예: 36000 (없으면 0)" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">최근 관리비 (만원/월)</label>
              <input type="number" value={form.mgmt_fee} onChange={e => setForm({ ...form, mgmt_fee: e.target.value })} placeholder="예: 28" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">주차 정보</label>
              <input value={form.parking_info} onChange={e => setForm({ ...form, parking_info: e.target.value })} placeholder="예: 1대 무료 / 추가 월 3만" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">중개사 (선택)</label>
              <input value={form.agent} onChange={e => setForm({ ...form, agent: e.target.value })} placeholder="OO공인" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
            <div>
              <label className="block text-gray-400 mb-1">중개사 연락처 (로컬만 저장)</label>
              <input value={form.agent_phone} onChange={e => setForm({ ...form, agent_phone: e.target.value })} placeholder="031-000-0000" className="w-full px-2.5 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
            </div>
          </div>

          <div className="text-xs">
            <label className="block text-gray-400 mb-1">메모</label>
            <input value={form.memo} onChange={e => setForm({ ...form, memo: e.target.value })} placeholder="급매 사유, 확장/수리 상태, 입주 가능일, 소음 등" className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-100" />
          </div>

          {/* 임장 사진 업로드 (로컬 base64 총 1MB 제한) */}
          <div className="text-xs space-y-2 pt-2 border-t border-gray-800">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <label className="text-gray-400">임장 사진 (브라우저 로컬 저장 · 호실당 합계 ≤ 1MB)</label>
              <input type="file" accept="image/*" multiple onChange={handleAddPhotos} className="text-[11px] text-gray-400" />
            </div>
            {photoError && <p className="text-red-400 text-[11px]">{photoError}</p>}
            {form.photos?.length > 0 && (
              <div className="flex items-center gap-2 flex-wrap">
                {form.photos.map(ph => (
                  <div key={ph.id} className="relative w-16 h-16 rounded-lg overflow-hidden border border-gray-700">
                    <img src={ph.dataUrl} alt={ph.name} className="w-full h-full object-cover" />
                    <button
                      type="button"
                      onClick={() => setForm(prev => ({ ...prev, photos: prev.photos.filter(x => x.id !== ph.id) }))}
                      className="absolute top-0.5 right-0.5 w-4 h-4 rounded-full bg-black/70 text-white text-[10px] flex items-center justify-center"
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
            )}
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
        <div className="space-y-4">
          {visibleDeals.map(d => {
            const doneCount = CHECKLIST_ITEMS.filter(c => d.checklist?.[c.key]).length
            const checkPct = Math.round((doneCount / CHECKLIST_ITEMS.length) * 100)
            const cmp = getAutoComparison(d)
            const tenantDays = daysUntilDate(d.tenant_expiry)
            const recheckDays = daysUntilDate(d.recheck_date)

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
                      {tenantDays != null && (
                        <span className={`px-1.5 py-0.5 text-[10px] rounded border ${tenantDays <= 7 ? 'bg-red-900/40 border-red-700 text-red-300 font-semibold' : 'bg-gray-800 border-gray-700 text-gray-400'}`}>
                          세입자만기 {tenantDays < 0 ? `D+${Math.abs(tenantDays)}` : `D-${tenantDays}`}
                        </span>
                      )}
                      {recheckDays != null && recheckDays <= 7 && (
                        <span className="px-1.5 py-0.5 text-[10px] rounded bg-amber-900/40 border border-amber-700 text-amber-300 font-semibold">
                          재확인 {recheckDays <= 0 ? 'D-DAY' : `D-${recheckDays}`}
                        </span>
                      )}
                    </div>
                    {d.memo && <p className="text-xs text-gray-300 mt-1">{d.memo}</p>}
                    <div className="flex items-center gap-2 flex-wrap text-[11px] text-gray-500 mt-1">
                      <span>확인 {d.checked_date}</span>
                      {d.mortgage_amount != null && <span>· 근저당 {formatPrice(d.mortgage_amount)}</span>}
                      {d.mgmt_fee != null && <span>· 관리비 월 {d.mgmt_fee}만</span>}
                      {d.parking_info && <span>· 주차 {d.parking_info}</span>}
                      {d.agent && <span>· {d.agent}{d.agent_phone ? ` (${d.agent_phone})` : ''}</span>}
                    </div>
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

                {/* 자동 비교 4-스탯 카드 (B-2 #3) */}
                {cmp && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-gray-800/80 text-xs">
                    <div className="rounded-lg bg-gray-900/70 border border-gray-800 px-2.5 py-2">
                      <p className="text-[10px] text-gray-500">층 구간 평균 대비</p>
                      {cmp.tierDiff ? (
                        <>
                          <p className={`font-bold mt-0.5 ${cmp.tierDiff.diffPct <= -2 ? 'text-emerald-400' : cmp.tierDiff.diffPct >= 3 ? 'text-orange-400' : 'text-gray-200'}`}>
                            {cmp.tierDiff.diffPct > 0 ? `+${cmp.tierDiff.diffPct}%` : `${cmp.tierDiff.diffPct}%`}
                          </p>
                          <p className="text-[10px] text-gray-500">{cmp.tierDiff.label} 평균 {formatPrice(cmp.tierDiff.avg)}</p>
                        </>
                      ) : <p className="text-gray-600 mt-0.5">표본 부족</p>}
                    </div>

                    <div className="rounded-lg bg-gray-900/70 border border-gray-800 px-2.5 py-2">
                      <p className="text-[10px] text-gray-500">같은 층 최근 5건 대비</p>
                      {cmp.sameFloorDiff ? (
                        <>
                          <p className={`font-bold mt-0.5 ${cmp.sameFloorDiff.diffPct <= -2 ? 'text-emerald-400' : cmp.sameFloorDiff.diffPct >= 3 ? 'text-orange-400' : 'text-gray-200'}`}>
                            {cmp.sameFloorDiff.diffPct > 0 ? `+${cmp.sameFloorDiff.diffPct}%` : `${cmp.sameFloorDiff.diffPct}%`}
                          </p>
                          <p className="text-[10px] text-gray-500">중위 {formatPrice(cmp.sameFloorDiff.median)} ({cmp.sameFloorDiff.count}건)</p>
                        </>
                      ) : <p className="text-gray-600 mt-0.5">같은 층 거래 없음</p>}
                    </div>

                    <div className="rounded-lg bg-gray-900/70 border border-gray-800 px-2.5 py-2">
                      <p className="text-[10px] text-gray-500">전세가율 · 갭</p>
                      {cmp.rentSummary ? (
                        <>
                          <p className="font-bold text-emerald-400 mt-0.5">{cmp.rentSummary.jeonse_ratio}%</p>
                          <p className="text-[10px] text-gray-500">갭 {formatPrice(cmp.rentSummary.gap)}</p>
                        </>
                      ) : <p className="text-gray-600 mt-0.5">전세 실거래 없음</p>}
                    </div>

                    <div className="rounded-lg bg-gray-900/70 border border-gray-800 px-2.5 py-2">
                      <p className="text-[10px] text-gray-500">예상 월 원리금 ({profile.interest_rate || 5.1}%)</p>
                      <p className="font-bold text-blue-300 mt-0.5">월 {cmp.sim.monthly_payment}만</p>
                      <p className="text-[10px] text-gray-500">대출 {formatPrice(cmp.sim.max_loan)} (LTV {cmp.sim.ltv_pct}%)</p>
                    </div>
                  </div>
                )}

                {/* 임장 사진 썸네일 */}
                {d.photos?.length > 0 && (
                  <div className="flex items-center gap-2 flex-wrap pt-1">
                    {d.photos.map(ph => (
                      <a key={ph.id} href={ph.dataUrl} target="_blank" rel="noopener noreferrer" className="w-14 h-14 rounded-lg overflow-hidden border border-gray-700 hover:border-blue-500">
                        <img src={ph.dataUrl} alt={ph.name} className="w-full h-full object-cover" />
                      </a>
                    ))}
                  </div>
                )}

                {/* 체크리스트 12항목 + 진행률 */}
                <div className="pt-2 border-t border-gray-800 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-gray-400">
                    <span>임장·권리 체크리스트 (12항목)</span>
                    <span className={checkPct === 100 ? 'text-green-400 font-semibold' : ''}>{doneCount}/{CHECKLIST_ITEMS.length} ({checkPct}%)</span>
                  </div>
                  <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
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
