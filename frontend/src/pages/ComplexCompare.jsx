import { useState, useEffect, useMemo } from 'react'
import { useSearchParams, useNavigate, Link } from 'react-router-dom'
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend,
  RadarChart, Radar, PolarGrid, PolarAngleAxis,
} from 'recharts'
import { api } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import LivingCheckCard from '../components/LivingCheckCard'

const COLORS = ['#60a5fa', '#34d399', '#f59e0b']
const COLOR_NAMES = ['파랑', '초록', '주황']

// ─── Formatters ──────────────────────────────────────────────────────────────

function fmt(manwon) {
  if (manwon == null) return '-'
  if (manwon >= 10000) {
    const eok = Math.floor(manwon / 10000)
    const rem = manwon % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${manwon.toLocaleString()}만`
}

function fmtPct(v) {
  if (v == null) return '-'
  return `${v > 0 ? '+' : ''}${v.toFixed(1)}%`
}

function fmtPyeong(v) {
  // price_per_pyeong 은 만원 단위(예: 3,777 = 3,777만원/평)다 — 원 단위로 착각해 나누지 않는다.
  if (v == null) return '-'
  return `${Math.round(Number(v)).toLocaleString()}만원/평`
}

// 전용면적 → ㎡와 평을 함께(평형 비교는 평이 익숙하다).
function areaLabel(area) {
  if (!area) return '-'
  const pyeong = (Number(area) / 3.3058).toFixed(1)
  return `${Number(area).toFixed(1)}㎡ · ${pyeong}평`
}

// 마지막 거래일 경과 — 오래된 시세를 현재가로 오해하지 않도록.
function dealAgeLabel(item) {
  const days = item?.days_since_deal
  if (days == null) return null
  const date = item.latest_deal_date ? String(item.latest_deal_date).slice(5).replace('-', '.') : null
  const text = `${date ? `${date} 거래` : '최근 거래'} · ${days}일 전${days > 45 ? ' (최근 거래 아님)' : ''}`
  return { text, stale: days > 45 }
}

// ─── Small components ─────────────────────────────────────────────────────────

function PctBadge({ v }) {
  if (v == null) return <span className="text-gray-600">-</span>
  const pos = v > 0
  return (
    <span className={`text-xs font-medium ${pos ? 'text-red-400' : v < 0 ? 'text-blue-400' : 'text-gray-500'}`}>
      {pos ? '▲' : v < 0 ? '▼' : ''}{Math.abs(v).toFixed(1)}%
    </span>
  )
}

function AffordBadge({ v }) {
  if (!v) return <span className="text-gray-600 text-xs">-</span>
  const cfg = {
    ok:    { label: '✅ 매수 가능',  cls: 'text-green-400' },
    tight: { label: '⚠️ 빠듯',       cls: 'text-yellow-400' },
    no:    { label: '❌ 매수 불가',  cls: 'text-red-400' },
  }[v] || { label: v, cls: 'text-gray-400' }
  return <span className={`text-xs font-medium ${cfg.cls}`}>{cfg.label}</span>
}

function RegBadge({ v }) {
  if (!v) return <span className="text-gray-600 text-xs">-</span>
  const s = String(v)
  const cls =
    s.includes('투기과열') ? 'text-red-400' :
    s.includes('조정') ? 'text-yellow-400' : 'text-gray-400'
  return <span className={`text-xs ${cls}`}>{s}</span>
}

function ConfBadge({ v }) {
  if (!v) return <span className="text-gray-600 text-xs">미실행</span>
  const cls =
    v === '높음' ? 'text-green-400' :
    v === '보통' ? 'text-yellow-400' :
    v === '낮음' ? 'text-red-400' : 'text-gray-500'
  return <span className={`text-xs ${cls}`}>{v}</span>
}

// mini gauge (inline)
function MiniGauge({ score, color }) {
  const r = 18, circ = 2 * Math.PI * r
  const pct = Math.min(100, Math.max(0, score || 0))
  const dash = (pct / 100) * circ
  return (
    <div className="flex items-center gap-2">
      <svg width="44" height="44" viewBox="0 0 44 44">
        <circle cx="22" cy="22" r={r} fill="none" stroke="#1f2937" strokeWidth="4" />
        <circle
          cx="22" cy="22" r={r} fill="none" stroke={color} strokeWidth="4"
          strokeDasharray={`${dash} ${circ}`}
          strokeLinecap="round"
          transform="rotate(-90 22 22)"
        />
        <text x="22" y="26" textAnchor="middle" fill="white" fontSize="9" fontWeight="bold">
          {Math.round(pct)}
        </text>
      </svg>
    </div>
  )
}

// ─── Row helpers ──────────────────────────────────────────────────────────────

function winnerIndex(values, higherIsBetter = true) {
  const valid = values.map((v, i) => ({ v, i })).filter(x => x.v != null)
  if (valid.length < 2) return -1
  valid.sort((a, b) => higherIsBetter ? b.v - a.v : a.v - b.v)
  return valid[0].i
}

function Cell({ children, highlight, title }) {
  return (
    <td
      className={`py-2.5 px-3 text-center text-xs align-middle border-b border-gray-800/60 ${
        highlight ? 'bg-green-900/20' : ''
      }`}
      title={title || undefined}
    >
      {children}
    </td>
  )
}

function RowLabel({ label, sub }) {
  return (
    <td className="sticky left-0 z-10 bg-gray-900 py-2.5 px-3 text-xs text-gray-400 border-b border-r border-gray-800/80 align-middle whitespace-nowrap">
      <span className="font-medium">{label}</span>
      {sub && <span className="block text-gray-600 text-[11px]">{sub}</span>}
    </td>
  )
}

function SectionHeader({ label }) {
  return (
    <tr>
      <td colSpan={99} className="py-1.5 px-3 text-xs font-semibold text-gray-600 uppercase tracking-wide bg-gray-800/40 border-b border-gray-800">
        {label}
      </td>
    </tr>
  )
}

// ─── Watchlist picker ─────────────────────────────────────────────────────────

function WatchlistPicker({ selected, onToggle, items }) {
  return (
    <div className="card space-y-3">
      <p className="text-sm font-semibold text-gray-300">즐겨찾기에서 최대 3개 선택</p>
      {items.length === 0 && (
        <p className="text-xs text-gray-600 py-2">
          즐겨찾기가 없습니다.{' '}
          <Link to="/watchlist" className="text-blue-400 hover:underline">즐겨찾기 추가하기</Link>
        </p>
      )}
      <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
        {items.map(item => {
          const key = `${item.complex_id}:${item.unit_type_id || 0}`
          const isSelected = selected.has(key)
          const disabled = !isSelected && selected.size >= 3
          return (
            <button
              key={key}
              disabled={disabled}
              onClick={() => onToggle(key)}
              className={`w-full text-left px-3 py-2 rounded-lg border text-xs transition-colors ${
                isSelected
                  ? 'border-blue-600 bg-blue-900/20 text-blue-300'
                  : disabled
                    ? 'border-gray-800 text-gray-700 cursor-not-allowed'
                    : 'border-gray-700 text-gray-400 hover:border-gray-600 hover:text-gray-300'
              }`}
            >
              <span className="font-medium">{item.complex_name}</span>
              {item.unit_type_label && (
                <span className="ml-1.5 text-gray-600">{item.unit_type_label}</span>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

// ─── Charts ──────────────────────────────────────────────────────────────────

function PriceHistoryChart({ data }) {
  const allMonths = [...new Set(data.flatMap(d => d.map(r => r.month)))].sort()
  const merged = allMonths.map(month => {
    const row = { month: month.slice(2) } // YY-MM
    data.forEach((hist, i) => {
      const found = hist.find(r => r.month === month)
      if (found) row[`p${i}`] = found.price
    })
    return row
  }).filter(r => Object.keys(r).length > 1)

  if (merged.length === 0) return <p className="text-xs text-gray-600 py-4 text-center">거래 데이터 없음</p>

  return (
    <ResponsiveContainer width="100%" height={180}>
      <LineChart data={merged} margin={{ top: 4, right: 8, left: 8, bottom: 4 }}>
        <XAxis dataKey="month" tick={{ fontSize: 10, fill: '#6b7280' }} interval="preserveStartEnd" />
        <YAxis
          tick={{ fontSize: 9, fill: '#6b7280' }}
          tickFormatter={v => `${(v / 10000).toFixed(0)}억`}
          width={36}
        />
        <Tooltip
          contentStyle={{ backgroundColor: '#111827', border: '1px solid #374151', fontSize: 11 }}
          formatter={(v, name) => [fmt(v), name]}
          labelStyle={{ color: '#9ca3af' }}
        />
        {data.map((_, i) => (
          <Line
            key={i}
            type="monotone"
            dataKey={`p${i}`}
            stroke={COLORS[i]}
            strokeWidth={1.5}
            dot={false}
            connectNulls
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

function RadarCompareChart({ items }) {
  const radarData = [
    { subject: '예측(35)' },
    { subject: '뉴스(20)' },
    { subject: '저평가(25)' },
    { subject: '예산(20)' },
  ]
  items.forEach((item, i) => {
    const s = item.recommend_score
    radarData[0][`s${i}`] = s.prediction_score
    radarData[1][`s${i}`] = s.news_score
    radarData[2][`s${i}`] = s.peak_score
    radarData[3][`s${i}`] = s.budget_score
  })

  return (
    <ResponsiveContainer width="100%" height={200}>
      <RadarChart data={radarData} margin={{ top: 10, right: 30, bottom: 10, left: 30 }}>
        <PolarGrid stroke="#374151" />
        <PolarAngleAxis dataKey="subject" tick={{ fontSize: 10, fill: '#9ca3af' }} />
        {items.map((_, i) => (
          <Radar
            key={i}
            name={items[i].complex_name}
            dataKey={`s${i}`}
            stroke={COLORS[i]}
            fill={COLORS[i]}
            fillOpacity={0.15}
            strokeWidth={1.5}
          />
        ))}
      </RadarChart>
    </ResponsiveContainer>
  )
}

// ─── Summary generator ────────────────────────────────────────────────────────

function generateSummary(items) {
  if (items.length === 0) return ''
  const lines = items.map((item, i) => {
    const score = item.recommend_score
    const afford = item.loan_simulation?.affordability
    const predPct = score.prediction_pct
    const peak = score.from_peak_pct

    const parts = []
    if (predPct != null && predPct >= 8) parts.push('가격 상승 가능성 높음')
    else if (predPct != null && predPct < 0) parts.push('가격 하락 예측')
    if (peak != null && peak <= -15) parts.push('전고점 대비 크게 저평가')
    else if (peak != null && peak > -2) parts.push('전고점 근접 수준')
    if (afford === 'ok') parts.push('즉시 매수 가능')
    else if (afford === 'tight') parts.push('예산 빠듯')
    else if (afford === 'no') parts.push('예산 초과')
    if (score.total >= 80) parts.push(`종합점수 ${score.total}점 (매수 적극 검토)`)
    else if (score.total >= 60) parts.push(`종합점수 ${score.total}점 (조건부 검토)`)
    else if (score.total > 0) parts.push(`종합점수 ${score.total}점 (관망 권장)`)

    const label = item.complex_name + (item.unit_type_label ? ` ${item.unit_type_label}` : '')
    return `${label}은 ${parts.length ? parts.join(', ') : '데이터 부족'}`
  })
  return lines.join('.\n') + '.'
}

// ─── Win count ────────────────────────────────────────────────────────────────

function countWins(items) {
  const wins = Array(items.length).fill(0)
  const rows = [
    { values: items.map(i => i.recommend_score.total), higher: true },
    { values: items.map(i => i.from_peak), higher: false },
    { values: items.map(i => i.price_3m_change), higher: true },
    { values: items.map(i => i.price_1y_change), higher: true },
    { values: items.map(i => i.prediction_12m), higher: true },
    { values: items.map(i => i.loan_simulation?.max_loan), higher: true },
    { values: items.map(i => i.loan_simulation?.required_cash), higher: false },
    { values: items.map(i => i.loan_simulation?.monthly_payment), higher: false },
    { values: items.map(i => i.loan_simulation?.dsr), higher: false },
    { values: items.map(i => i.nearby_news_count_7d), higher: true },
  ]
  rows.forEach(({ values, higher }) => {
    const w = winnerIndex(values, higher)
    if (w >= 0) wins[w]++
  })
  return wins
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function ComplexCompare() {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  const { profile, openProfileModal } = useProfile()

  const [watchlistItems, setWatchlistItems] = useState([])
  const [selected, setSelected] = useState(new Set())
  const [compareData, setCompareData] = useState([])
  const [profilesMap, setProfilesMap] = useState({})
  const [loading, setLoading] = useState(false)
  const [showPicker, setShowPicker] = useState(false)

  const idsParam = searchParams.get('ids') || ''

  const profileParams = useMemo(() => ({
    annual_income: profile.annual_income || undefined,
    cash: profile.cash || undefined,
    is_no_home: profile.is_no_home,
    existing_monthly: profile.existing_monthly || undefined,
    interest_rate: profile.interest_rate || 3.5,
    loan_period: profile.loan_period || 30,
  }), [profile])

  // Load watchlist & complex profiles
  useEffect(() => {
    api.getWatchlist()
      .then(setWatchlistItems)
      .catch(() => {})
    api.getComplexProfiles()
      .then(all => setProfilesMap(all || {}))
      .catch(() => {})
  }, [])

  // When URL changes, fetch compare data
  useEffect(() => {
    if (!idsParam) {
      setCompareData([])
      setShowPicker(true)
      return
    }
    const idSet = new Set(idsParam.split(',').map(s => s.trim()))
    setSelected(idSet)
    setLoading(true)
    api.getCompare(idsParam.split(','), profileParams)
      .then(setCompareData)
      .catch(e => console.error(e))
      .finally(() => setLoading(false))
  }, [idsParam])

  function toggleItem(key) {
    setSelected(prev => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else if (next.size < 3) next.add(key)
      return next
    })
  }

  function applySelection() {
    if (selected.size < 2) return
    setSearchParams({ ids: [...selected].join(',') })
    setShowPicker(false)
  }

  const items = compareData
  const wins = items.length >= 2 ? countWins(items) : []
  const summary = items.length >= 2 ? generateSummary(items) : ''

  return (
    <div className="space-y-6 max-w-5xl">
      {/* 헤더 */}
      <div className="flex items-start sm:items-center justify-between gap-2 flex-wrap">
        <div>
          <h1 className="text-lg sm:text-xl font-bold text-gray-100">단지 비교</h1>
          <p className="text-xs sm:text-sm text-gray-500 mt-0.5">즐겨찾기 단지 2~3개 나란히 비교</p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/compare-cost"
            className="text-xs px-3 py-2 sm:py-1.5 rounded-lg bg-blue-600/20 border border-blue-600 text-blue-300 hover:bg-blue-600/30 transition-colors"
          >
            총부대비용 비교 ↗
          </Link>
          {items.length > 0 && (
            <button
              onClick={() => setShowPicker(v => !v)}
              className="text-xs px-3 py-2 sm:py-1.5 rounded-lg border border-gray-700 text-gray-300 hover:border-blue-600 hover:text-blue-400 transition-colors"
            >
              {showPicker ? '닫기' : '단지 변경'}
            </button>
          )}
          {selected.size >= 2 && (
            <button
              onClick={applySelection}
              className="text-xs px-3 py-2 sm:py-1.5 rounded-lg bg-blue-600 text-white hover:bg-blue-700 transition-colors"
            >
              {selected.size}개 비교하기
            </button>
          )}
        </div>
      </div>

      {/* 단지 선택 패널 */}
      {(showPicker || !idsParam) && (
        <WatchlistPicker
          selected={selected}
          onToggle={toggleItem}
          items={watchlistItems}
        />
      )}

      {/* 로딩 */}
      {loading && (
        <div className="flex justify-center py-16">
          <svg className="w-7 h-7 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
          </svg>
        </div>
      )}

      {/* 비교 테이블 */}
      {!loading && items.length >= 2 && (
        <>
          {/* 승자 집계 배너 */}
          {wins.length > 0 && (
            <div className="flex items-center gap-2.5 flex-wrap px-3.5 py-2.5 rounded-lg bg-gray-800/60 border border-gray-700">
              <span className="text-xs text-gray-500 font-medium">항목별 우위:</span>
              {wins.map((w, i) => (
                <span key={i} className="flex items-center gap-1.5 text-xs">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: COLORS[i] }} />
                  <span className="text-gray-300 max-w-[90px] truncate">
                    {items[i].complex_name}
                  </span>
                  <span style={{ color: COLORS[i] }} className="font-semibold">{w}승</span>
                </span>
              ))}
            </div>
          )}

          <p className="text-[11px] text-gray-500 sm:hidden">← 표를 좌우로 스크롤해 비교하세요 (항목명 고정)</p>

          <div className="card overflow-x-auto h-scroll-hint p-0">
            <table className="w-full min-w-[460px]">
              <thead>
                <tr className="border-b border-gray-700">
                  <th className="sticky left-0 z-10 bg-gray-900 py-3 px-3 text-left text-xs text-gray-500 font-medium w-28 border-r border-gray-800/80">항목</th>
                  {items.map((item, i) => (
                    <th key={i} className="py-3 px-3 text-center">
                      <div className="flex flex-col items-center gap-0.5">
                        <span className="w-2 h-2 rounded-full" style={{ backgroundColor: COLORS[i] }} />
                        <Link
                          to={`/complex/${item.complex_id}`}
                          className="text-xs font-semibold text-gray-200 hover:text-blue-400 transition-colors max-w-[120px] leading-snug"
                        >
                          {item.complex_name}
                        </Link>
                        {item.unit_type_label && (
                          <span className="text-xs text-gray-600">{item.unit_type_label}</span>
                        )}
                        {item.build_year && (
                          <span className="text-xs text-gray-700">{item.build_year}년 준공</span>
                        )}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>

                <SectionHeader label="가격" />

                <tr>
                  <RowLabel label="현재가" sub="마지막 실거래" />
                  {(() => {
                    const prices = items.map(i => i.current_price)
                    const w = winnerIndex(prices, false)
                    return items.map((item, i) => {
                      const age = dealAgeLabel(item)
                      return (
                        <Cell key={i} highlight={i === w} title={age?.text}>
                          <span className="font-semibold text-gray-100">{fmt(item.current_price)}</span>
                          {age && (
                            <span className={`block text-[10px] ${age.stale ? 'text-yellow-500' : 'text-gray-600'}`}>
                              {age.text}
                            </span>
                          )}
                        </Cell>
                      )
                    })
                  })()}
                </tr>

                <tr>
                  <RowLabel label="전용면적" sub="평형" />
                  {(() => {
                    const areas = items.map(i => i.exclusive_area).filter(a => a != null)
                    const differs = areas.length > 1 && Math.max(...areas) - Math.min(...areas) > 3
                    return items.map((item, i) => (
                      <Cell
                        key={i}
                        title={differs ? '비교 항목의 평형이 달라 ㎡당 거래가 기준으로 보세요' : undefined}
                      >
                        <span className="text-gray-300">{areaLabel(item.exclusive_area)}</span>
                        {differs && <span className="block text-[10px] text-yellow-500">⚠️ 평형 다름</span>}
                      </Cell>
                    ))
                  })()}
                </tr>

                <tr>
                  <RowLabel label="표본" sub="3개월/전체" />
                  {items.map((item, i) => {
                    const sc = item.sample_counts || {}
                    return (
                      <Cell key={i} title="최근 3개월 거래 건수 / 수집된 전체 거래 건수(해제 제외)">
                        <span className="text-gray-300">
                          {sc.m3 != null ? `${sc.m3}건` : '-'}
                          <span className="text-gray-600"> / {sc.all != null ? `${sc.all}건` : '-'}</span>
                        </span>
                        {sc.m3 != null && sc.m3 < 3 && (
                          <span className="block text-[10px] text-yellow-500">표본 부족</span>
                        )}
                      </Cell>
                    )
                  })}
                </tr>

                <tr>
                  <RowLabel label="평당가" />
                  {(() => {
                    const vals = items.map(i => i.price_per_pyeong)
                    const w = winnerIndex(vals, false)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w}>
                        {fmtPyeong(item.price_per_pyeong)}
                      </Cell>
                    ))
                  })()}
                </tr>

                <tr>
                  <RowLabel label="전고점 대비" sub="낮을수록 좋음" />
                  {(() => {
                    const vals = items.map(i => i.from_peak)
                    const w = winnerIndex(vals, false)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w}>
                        <PctBadge v={item.from_peak} />
                      </Cell>
                    ))
                  })()}
                </tr>

                <SectionHeader label="가격 추이" />

                <tr>
                  <RowLabel label="3개월 변동" />
                  {(() => {
                    const vals = items.map(i => i.price_3m_change)
                    const w = winnerIndex(vals, true)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w} title={`최근 3개월 표본 ${item.sample_counts?.m3 ?? '-'}건 기준(직전 3개월과 비교)`}>
                        <PctBadge v={item.price_3m_change} />
                      </Cell>
                    ))
                  })()}
                </tr>

                <tr>
                  <RowLabel label="6개월 변동" />
                  {(() => {
                    const vals = items.map(i => i.price_6m_change)
                    const w = winnerIndex(vals, true)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w} title={`최근 6개월 표본 ${item.sample_counts?.m6 ?? '-'}건 기준(직전 6개월과 비교)`}>
                        <PctBadge v={item.price_6m_change} />
                      </Cell>
                    ))
                  })()}
                </tr>

                <tr>
                  <RowLabel label="1년 변동" />
                  {(() => {
                    const vals = items.map(i => i.price_1y_change)
                    const w = winnerIndex(vals, true)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w} title={`최근 12개월 표본 ${item.sample_counts?.m12 ?? '-'}건 기준`}>
                        <PctBadge v={item.price_1y_change} />
                      </Cell>
                    ))
                  })()}
                </tr>

                <SectionHeader label="예측" />

                <tr>
                  <RowLabel label="12개월 예측가" />
                  {(() => {
                    const vals = items.map(i => i.prediction_12m)
                    const w = winnerIndex(vals, true)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w}>
                        <span className="text-gray-200">{fmt(item.prediction_12m)}</span>
                      </Cell>
                    ))
                  })()}
                </tr>

                <tr>
                  <RowLabel label="예측 신뢰도" />
                  {items.map((item, i) => (
                    <Cell key={i}>
                      <ConfBadge v={item.prediction_confidence} />
                    </Cell>
                  ))}
                </tr>

                <SectionHeader label="종합 점수 (100점)" />

                <tr>
                  <RowLabel label="종합 점수" sub="높을수록 좋음" />
                  {(() => {
                    const vals = items.map(i => i.recommend_score.total)
                    const w = winnerIndex(vals, true)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w}>
                        <div className="flex items-center justify-center">
                          <MiniGauge score={item.recommend_score.total} color={COLORS[i]} />
                        </div>
                      </Cell>
                    ))
                  })()}
                </tr>

                <tr>
                  <RowLabel label="매수 판정" />
                  {items.map((item, i) => (
                    <Cell key={i}>
                      <span className={`text-xs font-medium ${
                        item.recommend_score.total >= 80 ? 'text-green-400' :
                        item.recommend_score.total >= 60 ? 'text-yellow-400' : 'text-gray-500'
                      }`}>
                        {item.recommend_score.verdict}
                      </span>
                    </Cell>
                  ))}
                </tr>

                {items.some(i => i.loan_simulation) && (
                  <>
                    <SectionHeader label="대출 시뮬레이션" />

                    <tr>
                      <RowLabel label="최대 대출" sub="LTV+DSR 기준" />
                      {(() => {
                        const vals = items.map(i => i.loan_simulation?.max_loan)
                        const w = winnerIndex(vals, true)
                        return items.map((item, i) => (
                          <Cell key={i} highlight={i === w}>
                            {fmt(item.loan_simulation?.max_loan)}
                          </Cell>
                        ))
                      })()}
                    </tr>

                    <tr>
                      <RowLabel label="필요 자금" sub="낮을수록 좋음" />
                      {(() => {
                        const vals = items.map(i => i.loan_simulation?.required_cash)
                        const w = winnerIndex(vals, false)
                        return items.map((item, i) => (
                          <Cell key={i} highlight={i === w}>
                            {fmt(item.loan_simulation?.required_cash)}
                          </Cell>
                        ))
                      })()}
                    </tr>

                    <tr>
                      <RowLabel label="월 상환금" sub="낮을수록 좋음" />
                      {(() => {
                        const vals = items.map(i => i.loan_simulation?.monthly_payment)
                        const w = winnerIndex(vals, false)
                        return items.map((item, i) => (
                          <Cell key={i} highlight={i === w}>
                            {fmt(item.loan_simulation?.monthly_payment)}
                          </Cell>
                        ))
                      })()}
                    </tr>

                    <tr>
                      <RowLabel label="DSR" sub="낮을수록 좋음" />
                      {(() => {
                        const vals = items.map(i => i.loan_simulation?.dsr)
                        const w = winnerIndex(vals, false)
                        return items.map((item, i) => (
                          <Cell key={i} highlight={i === w}>
                            {item.loan_simulation?.dsr != null ? `${item.loan_simulation.dsr}%` : '-'}
                          </Cell>
                        ))
                      })()}
                    </tr>

                    <tr>
                      <RowLabel label="매수 가능?" />
                      {items.map((item, i) => (
                        <Cell key={i}>
                          <AffordBadge v={item.loan_simulation?.affordability} />
                        </Cell>
                      ))}
                    </tr>
                  </>
                )}

                <SectionHeader label="지역 정보" />

                <tr>
                  <RowLabel label="규제 지역" />
                  {items.map((item, i) => (
                    <Cell key={i}>
                      <RegBadge v={item.district_regulation} />
                    </Cell>
                  ))}
                </tr>

                <tr>
                  <RowLabel label="LTV (무주택)" />
                  {items.map((item, i) => (
                    <Cell key={i}>
                      <span className="text-gray-400 text-xs">{item.loan_simulation?.ltv_pct ?? '-'}%</span>
                    </Cell>
                  ))}
                </tr>

                <tr>
                  <RowLabel label="7일 뉴스" sub="높을수록 좋음" />
                  {(() => {
                    const vals = items.map(i => i.nearby_news_count_7d)
                    const w = winnerIndex(vals, true)
                    return items.map((item, i) => (
                      <Cell key={i} highlight={i === w}>
                        <span className="text-gray-400">{item.nearby_news_count_7d}건</span>
                      </Cell>
                    ))
                  })()}
                </tr>

              </tbody>
            </table>
          </div>

          {/* 차트 영역 */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="card">
              <p className="text-xs font-semibold text-gray-400 mb-3">가격 추이 (18개월)</p>
              <div className="flex gap-3 flex-wrap mb-2">
                {items.map((item, i) => (
                  <span key={i} className="flex items-center gap-1 text-xs text-gray-400">
                    <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: COLORS[i] }} />
                    {item.complex_name}
                  </span>
                ))}
              </div>
              <PriceHistoryChart data={items.map(i => i.price_history)} />
            </div>
            <div className="card">
              <p className="text-xs font-semibold text-gray-400 mb-1">종합점수 레이더 비교</p>
              <div className="flex gap-3 flex-wrap mb-1">
                {items.map((item, i) => (
                  <span key={i} className="flex items-center gap-1 text-xs text-gray-400">
                    <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ backgroundColor: COLORS[i] }} />
                    {item.complex_name}
                  </span>
                ))}
              </div>
              <RadarCompareChart items={items} />
            </div>
          </div>

          {/* 실거주 체크카드 나란히 비교 (B-4) */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <h2 className="text-sm font-semibold text-gray-200">실거주 체크카드 비교 (역 도보 · 초등 통학 · 출퇴근 · 내 메모)</h2>
              <span className="text-[11px] text-gray-500">단지 상세 하단에서 내 임장 메모를 수정할 수 있습니다</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {items.map((item, i) => (
                <LivingCheckCard
                  key={`${item.complex_id}-${i}`}
                  complexId={item.complex_id}
                  complexName={item.complex_name}
                  complexProfile={profilesMap?.[String(item.complex_id)] || null}
                  compact
                />
              ))}
            </div>
          </div>

          {/* AI 요약 */}
          <div className="card border-dashed border-blue-800/40 bg-blue-900/5">
            <p className="text-xs font-semibold text-blue-400 mb-2">비교 요약</p>
            <p className="text-xs text-gray-400 leading-relaxed whitespace-pre-line">{summary}</p>
            {!profile.annual_income && (
              <div className="flex items-center justify-between gap-2 mt-3 pt-2 border-t border-gray-800">
                <p className="text-xs text-gray-500">
                  내 정보를 입력하면 대출 시뮬레이션이 추가됩니다.
                </p>
                <button
                  type="button"
                  onClick={openProfileModal}
                  className="flex-shrink-0 px-2.5 py-1 rounded bg-blue-600 text-white text-xs font-medium"
                >
                  내 정보 입력
                </button>
              </div>
            )}
          </div>
        </>
      )}

      {/* 초기 안내 */}
      {!loading && !idsParam && (
        <div className="flex flex-col items-center justify-center py-12 text-center">
          <svg className="w-10 h-10 text-gray-700 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
          </svg>
          <p className="text-gray-500 text-sm">위에서 즐겨찾기 단지를 2~3개 선택 후 비교하기를 누르세요.</p>
          <p className="text-gray-600 text-xs mt-1">
            또는{' '}
            <Link to="/watchlist" className="text-blue-400 hover:underline">즐겨찾기 페이지</Link>
            에서 체크박스 선택 후 비교할 수 있습니다.
          </p>
        </div>
      )}
    </div>
  )
}
