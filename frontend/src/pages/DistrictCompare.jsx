import { useState, useEffect, useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'

function fmt만(v) {
  if (v == null) return '-'
  if (v >= 10000) return `${(v / 10000).toFixed(1)}억`
  return `${v.toLocaleString()}만`
}

function fmtPyeong(v) {
  if (v == null) return '-'
  return `${Math.round(v).toLocaleString()}만원`
}

function ChangeBadge({ pct, suffix = '%' }) {
  if (pct == null) return <span className="text-gray-600 text-xs">-</span>
  const pos = pct > 0
  const neg = pct < 0
  return (
    <span className={`inline-flex items-center gap-0.5 text-xs font-medium ${
      pos ? 'text-red-400' : neg ? 'text-blue-400' : 'text-gray-500'
    }`}>
      {pos ? '▲' : neg ? '▼' : ''}
      {Math.abs(pct).toFixed(1)}{suffix}
    </span>
  )
}

function SentimentBadge({ score }) {
  if (score == null) return <span className="text-gray-600 text-xs">-</span>
  if (score > 0.2) return <span className="px-1.5 py-0.5 text-xs rounded bg-red-900/30 border border-red-800 text-red-400">호재</span>
  if (score < -0.2) return <span className="px-1.5 py-0.5 text-xs rounded bg-blue-900/30 border border-blue-800 text-blue-400">악재</span>
  return <span className="px-1.5 py-0.5 text-xs rounded bg-gray-800 border border-gray-700 text-gray-500">중립</span>
}

function RegBadge({ type }) {
  if (type === '투기과열') return <span className="px-1.5 py-0.5 text-xs rounded bg-red-900/30 border border-red-800 text-red-400">{type}</span>
  if (type === '조정지역') return <span className="px-1.5 py-0.5 text-xs rounded bg-yellow-900/30 border border-yellow-800 text-yellow-400">{type}</span>
  return <span className="px-1.5 py-0.5 text-xs rounded bg-gray-800 border border-gray-700 text-gray-400">{type}</span>
}

function SortIcon({ active, dir }) {
  if (!active) return <span className="text-gray-700 ml-0.5">↕</span>
  return <span className={`ml-0.5 ${dir === 'desc' ? 'text-blue-400' : 'text-blue-400'}`}>{dir === 'desc' ? '↓' : '↑'}</span>
}

function HighlightCard({ label, value, sub, color = 'text-gray-100' }) {
  return (
    <div className="card">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className={`text-lg font-bold ${color}`}>{value}</p>
      {sub && <p className="text-xs text-gray-600 mt-0.5 leading-snug">{sub}</p>}
    </div>
  )
}

function TopComplexRow({ cplx, i }) {
  return (
    <div className="flex items-center gap-3 py-1.5 border-b border-gray-800/50 last:border-0">
      <span className="text-xs text-gray-600 w-4 text-center">{i + 1}</span>
      <Link
        to={`/complex/${cplx.complex_id}`}
        className="flex-1 text-xs text-blue-400 hover:text-blue-300 truncate transition-colors"
      >
        {cplx.complex_name}
      </Link>
      <span className="text-xs text-gray-500">{cplx.build_year ? `${cplx.build_year}년` : '-'}</span>
      <span className="text-xs text-gray-400">{fmtPyeong(cplx.avg_price_per_pyeong)}/평</span>
      <span className="text-xs text-gray-400">{fmt만(cplx.avg_price)}</span>
      <span className="text-xs text-gray-600">{cplx.tx_count.toLocaleString()}건</span>
    </div>
  )
}

function DistrictRow({ row, expanded, onToggle, topComplexes, loadingTop }) {
  return (
    <>
      <tr
        className="border-b border-gray-800 hover:bg-gray-800/30 cursor-pointer transition-colors"
        onClick={onToggle}
      >
        <td className="py-3 pl-3 pr-2">
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-500">{expanded ? '▾' : '▸'}</span>
            <div>
              <p className="text-xs font-medium text-gray-200">{row.district_name}</p>
              <p className="text-xs text-gray-600 font-mono">{row.district_code}</p>
            </div>
          </div>
        </td>
        <td className="py-3 px-2 text-right">
          <p className="text-xs font-semibold text-gray-100">{fmtPyeong(row.avg_price_per_pyeong)}</p>
          <p className="text-xs text-gray-600">평당</p>
        </td>
        <td className="py-3 px-2 text-center">
          <ChangeBadge pct={row.price_change_3m} />
        </td>
        <td className="py-3 px-2 text-center">
          <ChangeBadge pct={row.price_change_1y} />
        </td>
        <td className="py-3 px-2 text-right">
          <p className="text-xs text-gray-300">{row.deal_count_3m.toLocaleString()}건</p>
          <ChangeBadge pct={row.deal_count_change} />
        </td>
        <td className="py-3 px-2 text-center">
          <RegBadge type={row.regulation_type} />
        </td>
        <td className="py-3 px-2 text-center">
          <p className="text-xs text-gray-300">{row.ltv_no_home}%</p>
        </td>
        <td className="py-3 pr-3 pl-2 text-center">
          <SentimentBadge score={row.news_sentiment_7d} />
        </td>
      </tr>

      {expanded && (
        <tr className="bg-gray-800/20 border-b border-gray-800">
          <td colSpan={8} className="px-6 py-3">
            <p className="text-xs text-gray-500 mb-2 font-medium">거래량 상위 단지 TOP 5</p>
            {loadingTop ? (
              <p className="text-xs text-gray-600 py-2">불러오는 중...</p>
            ) : topComplexes && topComplexes.length > 0 ? (
              <div>
                <div className="flex items-center gap-3 pb-1 border-b border-gray-700 mb-1">
                  <span className="w-4" />
                  <span className="flex-1 text-xs text-gray-600">단지명</span>
                  <span className="text-xs text-gray-600 w-10">건축년</span>
                  <span className="text-xs text-gray-600 w-20 text-right">평당가</span>
                  <span className="text-xs text-gray-600 w-16 text-right">평균가</span>
                  <span className="text-xs text-gray-600 w-10 text-right">거래수</span>
                </div>
                {topComplexes.map((c, i) => <TopComplexRow key={c.complex_id} cplx={c} i={i} />)}
              </div>
            ) : (
              <p className="text-xs text-gray-600 py-2">단지 데이터 없음</p>
            )}
          </td>
        </tr>
      )}
    </>
  )
}

const SORT_COLS = [
  { key: 'avg_price_per_pyeong', label: '평당가' },
  { key: 'price_change_3m', label: '3개월 변동' },
  { key: 'price_change_1y', label: '1년 변동' },
  { key: 'deal_count_3m', label: '3개월 거래' },
  { key: 'ltv_no_home', label: 'LTV' },
]

export default function DistrictCompare() {
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(true)
  const [sortBy, setSortBy] = useState('avg_price_per_pyeong')
  const [sortDir, setSortDir] = useState('desc')
  const [expanded, setExpanded] = useState(null)
  const [topComplexes, setTopComplexes] = useState({})
  const [loadingTop, setLoadingTop] = useState({})

  async function load() {
    setLoading(true)
    try {
      const d = await api.getDistrictCompare()
      setData(d)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  async function handleToggle(code) {
    if (expanded === code) { setExpanded(null); return }
    setExpanded(code)
    if (topComplexes[code]) return
    setLoadingTop(p => ({ ...p, [code]: true }))
    try {
      const rows = await api.getDistrictTopComplexes(code)
      setTopComplexes(p => ({ ...p, [code]: rows }))
    } catch (e) {
      console.error(e)
    } finally {
      setLoadingTop(p => ({ ...p, [code]: false }))
    }
  }

  function handleSort(col) {
    if (sortBy === col) setSortDir(d => d === 'desc' ? 'asc' : 'desc')
    else { setSortBy(col); setSortDir('desc') }
  }

  useEffect(() => { load() }, [])

  const sorted = useMemo(() => (
    [...data].sort((a, b) => {
      const va = a[sortBy] ?? (sortDir === 'desc' ? -Infinity : Infinity)
      const vb = b[sortBy] ?? (sortDir === 'desc' ? -Infinity : Infinity)
      return sortDir === 'desc' ? vb - va : va - vb
    })
  ), [data, sortBy, sortDir])

  const maxPrice = data.length ? data.reduce((m, d) =>
    (d.avg_price_per_pyeong ?? 0) > (m?.avg_price_per_pyeong ?? 0) ? d : m, data[0]) : null
  const maxGain = data.length ? data.reduce((m, d) =>
    (d.price_change_3m ?? -Infinity) > (m?.price_change_3m ?? -Infinity) ? d : m, data[0]) : null
  const maxDeals = data.length ? data.reduce((m, d) =>
    (d.deal_count_3m ?? 0) > (m?.deal_count_3m ?? 0) ? d : m, data[0]) : null

  return (
    <div className="space-y-6 max-w-5xl">
      {/* 헤더 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-100">구별 비교</h1>
          <p className="text-sm text-gray-500 mt-0.5">6개 구 실거래 평균가 · 가격 추이 · 규제 현황 비교</p>
        </div>
        <button
          onClick={load}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg border border-gray-700 text-gray-400 hover:border-blue-600 hover:text-blue-400 disabled:opacity-40 transition-colors"
        >
          {loading
            ? <svg className="w-3.5 h-3.5 animate-spin" fill="none" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
            : '↻'
          }
          새로고침
        </button>
      </div>

      {/* 하이라이트 카드 */}
      {!loading && data.length > 0 && (
        <div className="grid grid-cols-3 gap-3">
          <HighlightCard
            label="최고 평당가"
            value={fmtPyeong(maxPrice?.avg_price_per_pyeong)}
            sub={maxPrice?.district_name}
            color="text-orange-400"
          />
          <HighlightCard
            label="3개월 최다 상승"
            value={maxGain?.price_change_3m != null ? `+${maxGain.price_change_3m}%` : '-'}
            sub={maxGain?.district_name}
            color="text-red-400"
          />
          <HighlightCard
            label="3개월 거래 최다"
            value={maxDeals?.deal_count_3m != null ? `${maxDeals.deal_count_3m.toLocaleString()}건` : '-'}
            sub={maxDeals?.district_name}
            color="text-blue-400"
          />
        </div>
      )}

      {/* 메인 테이블 */}
      <div className="card overflow-hidden">
        <div className="flex items-center gap-2 mb-4">
          <h2 className="text-sm font-semibold text-gray-300 flex-1">구별 현황 비교</h2>
          <p className="text-xs text-gray-600">행 클릭 → 상위 단지 보기</p>
        </div>

        {loading ? (
          <div className="flex justify-center py-12">
            <svg className="w-6 h-6 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-gray-700 text-gray-500">
                  <th className="text-left pb-2 pl-3 pr-2 font-medium w-36">지역</th>
                  <th
                    className="text-right pb-2 px-2 font-medium cursor-pointer hover:text-gray-300 transition-colors select-none"
                    onClick={() => handleSort('avg_price_per_pyeong')}
                  >
                    평당가 <SortIcon active={sortBy === 'avg_price_per_pyeong'} dir={sortDir} />
                  </th>
                  <th
                    className="text-center pb-2 px-2 font-medium cursor-pointer hover:text-gray-300 transition-colors select-none"
                    onClick={() => handleSort('price_change_3m')}
                  >
                    3개월 <SortIcon active={sortBy === 'price_change_3m'} dir={sortDir} />
                  </th>
                  <th
                    className="text-center pb-2 px-2 font-medium cursor-pointer hover:text-gray-300 transition-colors select-none"
                    onClick={() => handleSort('price_change_1y')}
                  >
                    1년 <SortIcon active={sortBy === 'price_change_1y'} dir={sortDir} />
                  </th>
                  <th
                    className="text-right pb-2 px-2 font-medium cursor-pointer hover:text-gray-300 transition-colors select-none"
                    onClick={() => handleSort('deal_count_3m')}
                  >
                    3개월 거래 <SortIcon active={sortBy === 'deal_count_3m'} dir={sortDir} />
                  </th>
                  <th className="text-center pb-2 px-2 font-medium">규제</th>
                  <th
                    className="text-center pb-2 px-2 font-medium cursor-pointer hover:text-gray-300 transition-colors select-none"
                    onClick={() => handleSort('ltv_no_home')}
                  >
                    LTV <SortIcon active={sortBy === 'ltv_no_home'} dir={sortDir} />
                  </th>
                  <th className="text-center pb-2 pr-3 pl-2 font-medium">뉴스감성</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map(row => (
                  <DistrictRow
                    key={row.district_code}
                    row={row}
                    expanded={expanded === row.district_code}
                    onToggle={() => handleToggle(row.district_code)}
                    topComplexes={topComplexes[row.district_code]}
                    loadingTop={loadingTop[row.district_code]}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 범례 */}
      <div className="card bg-gray-900/30 border-dashed border-gray-800">
        <h3 className="text-xs font-semibold text-gray-500 mb-3">범례</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs text-gray-600">
          <div>
            <p className="text-gray-400 font-medium mb-1">가격 변동</p>
            <p><span className="text-red-400">▲</span> 상승 &nbsp; <span className="text-blue-400">▼</span> 하락</p>
          </div>
          <div>
            <p className="text-gray-400 font-medium mb-1">규제</p>
            <p><span className="text-red-400">투기과열</span> LTV 50/30%</p>
            <p><span className="text-yellow-400">조정지역</span> LTV 70/50%</p>
            <p><span className="text-gray-400">일반</span> LTV 80/70%</p>
          </div>
          <div>
            <p className="text-gray-400 font-medium mb-1">LTV</p>
            <p>무주택 기준 최대 대출비율</p>
          </div>
          <div>
            <p className="text-gray-400 font-medium mb-1">뉴스감성 (7일)</p>
            <p><span className="text-red-400">호재</span> 긍정 뉴스 우세</p>
            <p><span className="text-blue-400">악재</span> 부정 뉴스 우세</p>
            <p><span className="text-gray-400">중립</span> 균형 또는 없음</p>
          </div>
        </div>
      </div>
    </div>
  )
}
