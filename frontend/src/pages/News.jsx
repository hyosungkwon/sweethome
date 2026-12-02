import { useState, useEffect, useCallback } from 'react'
import { api, IS_STATIC_MODE } from '../api/client'

const SENTIMENT_TABS = ['전체', '호재', '악재', '중립']

const REGIONS = [
  '전체',
  '성남시 분당구', '성남시 수정구', '성남시 중원구', '성남시',
  '용인시 수지구', '용인시 기흥구', '용인시 처인구', '용인시',
]

const SENTIMENT_STYLE = {
  호재: {
    border: 'border-l-green-500',
    badge: 'bg-green-900/40 border-green-700 text-green-400',
  },
  악재: {
    border: 'border-l-red-500',
    badge: 'bg-red-900/40 border-red-700 text-red-400',
  },
  중립: {
    border: 'border-l-gray-600',
    badge: 'bg-gray-800 border-gray-700 text-gray-400',
  },
}

const CATEGORY_COLOR = {
  교통:     'bg-blue-900/40 border-blue-700 text-blue-400',
  개발:     'bg-orange-900/40 border-orange-700 text-orange-400',
  학군:     'bg-purple-900/40 border-purple-700 text-purple-400',
  규제완화: 'bg-green-900/40 border-green-700 text-green-400',
  규제:     'bg-red-900/40 border-red-700 text-red-400',
  공급:     'bg-yellow-900/40 border-yellow-700 text-yellow-400',
  경제:     'bg-orange-900/40 border-orange-700 text-orange-400',
  기타:     'bg-gray-800 border-gray-700 text-gray-500',
}

function ImpactStars({ score }) {
  const filled = Math.round((score || 0) / 2)
  return (
    <span className="text-xs tracking-tight">
      {Array.from({ length: 5 }, (_, i) => (
        <span key={i} className={i < filled ? 'text-yellow-400' : 'text-gray-700'}>★</span>
      ))}
    </span>
  )
}

function relativeTime(dateStr) {
  if (!dateStr) return ''
  const diff = (Date.now() - new Date(dateStr).getTime()) / 1000
  if (diff < 3600)  return `${Math.floor(diff / 60)}분 전`
  if (diff < 86400) return `${Math.floor(diff / 3600)}시간 전`
  if (diff < 604800) return `${Math.floor(diff / 86400)}일 전`
  return new Date(dateStr).toLocaleDateString('ko-KR', { month: 'short', day: 'numeric' })
}

function RegionSummaryBar({ data }) {
  if (!data?.length) return null
  return (
    <div>
      <p className="text-xs text-gray-500 mb-2">지역별 최근 7일 현황</p>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {data.map(item => {
          const total = item.positive + item.negative
          const dominant = item.positive >= item.negative ? 'positive' : 'negative'
          return (
            <div key={item.region} className="card flex-shrink-0 py-2.5 px-3 min-w-[128px]">
              <p className="text-xs text-gray-500 mb-1.5 truncate font-medium">{item.region}</p>
              <div className="flex items-center gap-2">
                {item.positive > 0 && (
                  <span className="text-xs text-green-400 font-semibold">호재 {item.positive}</span>
                )}
                {item.negative > 0 && (
                  <span className="text-xs text-red-400 font-semibold">악재 {item.negative}</span>
                )}
                {total === 0 && <span className="text-xs text-gray-600">소식 없음</span>}
              </div>
              {total > 0 && (
                <div className="mt-1.5 h-1 bg-gray-800 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${dominant === 'positive' ? 'bg-green-500' : 'bg-red-500'}`}
                    style={{ width: `${(Math.max(item.positive, item.negative) / total) * 100}%` }}
                  />
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function NewsCard({ item }) {
  const style = SENTIMENT_STYLE[item.sentiment] || SENTIMENT_STYLE['중립']
  const catColor = CATEGORY_COLOR[item.category] || CATEGORY_COLOR['기타']

  return (
    <a
      href={item.url || '#'}
      target="_blank"
      rel="noopener noreferrer"
      className={`block card border-l-4 ${style.border} hover:bg-gray-800/60 transition-colors group`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          {/* 배지 */}
          <div className="flex items-center gap-1.5 flex-wrap mb-2">
            <span className={`px-1.5 py-0.5 text-xs rounded border font-medium ${style.badge}`}>
              {item.sentiment}
            </span>
            {item.category && item.category !== '기타' && (
              <span className={`px-1.5 py-0.5 text-xs rounded border ${catColor}`}>
                {item.category}
              </span>
            )}
            {item.region && (
              <span className="px-1.5 py-0.5 text-xs rounded border bg-gray-800 border-gray-700 text-gray-500">
                {item.region}
              </span>
            )}
          </div>

          {/* 제목 */}
          <p className="text-sm text-gray-200 leading-snug line-clamp-2 group-hover:text-blue-300 transition-colors">
            {item.title}
          </p>

          {/* 하단 */}
          <div className="flex items-center gap-3 mt-2">
            <ImpactStars score={item.impact_score} />
            <span className="text-xs text-gray-600">{relativeTime(item.published_at)}</span>
          </div>
        </div>

        {/* 외부 링크 아이콘 */}
        <svg className="w-4 h-4 text-gray-700 flex-shrink-0 mt-0.5 group-hover:text-blue-500 transition-colors" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
            d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
        </svg>
      </div>
    </a>
  )
}

export default function News() {
  const [news, setNews]           = useState([])
  const [summary, setSummary]     = useState([])
  const [sentiment, setSentiment] = useState('전체')
  const [region, setRegion]       = useState('전체')
  const [loading, setLoading]     = useState(true)
  const [collecting, setCollecting] = useState(false)
  const [error, setError]         = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [newsData, summaryData] = await Promise.all([
        api.getNews({ sentiment, region }),
        api.getRegionSummary(),
      ])
      setNews(newsData)
      setSummary(summaryData)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [sentiment, region])

  useEffect(() => { load() }, [load])

  async function handleCollect() {
    setCollecting(true)
    try {
      const res = await api.collectNews()
      await load()
    } catch (e) {
      setError(`수집 실패: ${e.message}`)
    } finally {
      setCollecting(false)
    }
  }

  return (
    <div className="space-y-5">
      {/* 헤더 */}
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-lg sm:text-xl font-bold text-gray-100">부동산 뉴스</h1>
          <p className="text-xs sm:text-sm text-gray-500 mt-0.5">성남·용인 호재/악재 자동 분류</p>
        </div>
        {!IS_STATIC_MODE && (
          <button
            onClick={handleCollect}
            disabled={collecting}
            className="flex-shrink-0 flex items-center gap-1.5 px-3 py-2 sm:py-1.5 text-xs rounded-lg border border-gray-700 text-gray-300 hover:border-blue-600 hover:text-blue-400 disabled:opacity-50 transition-colors bg-gray-800"
          >
            {collecting ? (
              <>
                <svg className="w-3.5 h-3.5 animate-spin" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                수집 중...
              </>
            ) : (
              <>
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
                뉴스 수집
              </>
            )}
          </button>
        )}
      </div>

      {/* 지역 현황 요약 */}
      <RegionSummaryBar data={summary} />

      {/* 필터 */}
      <div className="flex flex-col sm:flex-row sm:items-center gap-2.5">
        <div className="flex gap-1.5 overflow-x-auto no-scrollbar">
          {SENTIMENT_TABS.map(tab => (
            <button
              key={tab}
              onClick={() => setSentiment(tab)}
              className={`flex-shrink-0 px-3 py-1.5 sm:py-1 rounded-lg text-xs border transition-colors ${
                sentiment === tab
                  ? 'bg-blue-600 border-blue-600 text-white font-medium'
                  : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        <select
          value={region}
          onChange={e => setRegion(e.target.value)}
          className="select-field sm:w-44 text-xs py-2 sm:py-1.5 h-auto"
        >
          {REGIONS.map(r => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
      </div>

      {error && (
        <div className="px-4 py-3 bg-red-900/30 border border-red-700 rounded-lg text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* 뉴스 목록 */}
      {loading ? (
        <div className="flex items-center justify-center py-20">
          <svg className="w-8 h-8 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
        </div>
      ) : news.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-center">
          <svg className="w-12 h-12 text-gray-700 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1m2 13a2 2 0 01-2-2V7m2 13a2 2 0 002-2V9a2 2 0 00-2-2h-2m-4-3H9M7 16h6M7 8h6v4H7V8z" />
          </svg>
          <p className="text-gray-500 text-sm">수집된 뉴스가 없습니다.</p>
          <p className="text-gray-600 text-xs mt-1">우상단 "뉴스 수집" 버튼으로 수집하세요.</p>
        </div>
      ) : (
        <>
          <p className="text-xs text-gray-600">{news.length}건</p>
          <div className="space-y-2">
            {news.map(item => (
              <NewsCard key={item.id} item={item} />
            ))}
          </div>
        </>
      )}
    </div>
  )
}
