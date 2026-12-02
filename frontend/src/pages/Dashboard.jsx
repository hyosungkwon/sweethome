import { useState, useEffect, useMemo, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { useProfile } from '../context/ProfileContext'
import ComplexDetailModal from '../components/ComplexDetailModal'

function formatPrice(manwon) {
  if (manwon == null) return '-'
  if (manwon >= 10000) {
    const eok = Math.floor(manwon / 10000)
    const rem = manwon % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${manwon.toLocaleString()}만`
}

// ─── 원형 점수 게이지 ──────────────────────────────────────────────────────────
function ScoreGauge({ score, size = 72 }) {
  const r = size / 2 - 8
  const circ = 2 * Math.PI * r
  const fill = circ * Math.min(1, score / 100)
  const color = score >= 80 ? '#22c55e' : score >= 60 ? '#eab308' : '#6b7280'

  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="flex-shrink-0">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1f2937" strokeWidth={7} />
      <circle
        cx={size / 2} cy={size / 2} r={r}
        fill="none" stroke={color} strokeWidth={7}
        strokeDasharray={`${fill} ${circ - fill}`}
        strokeLinecap="round"
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
      />
      <text
        x={size / 2} y={size / 2 + 1}
        textAnchor="middle" dominantBaseline="middle"
        fill={color} fontSize={size * 0.22} fontWeight="700"
      >
        {Math.round(score)}
      </text>
    </svg>
  )
}

function StatCard({ label, value, sub, accent }) {
  return (
    <div className="card flex-1 min-w-0">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className={`text-lg font-bold truncate ${accent || 'text-gray-100'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-600 mt-0.5 leading-snug">{sub}</p>}
    </div>
  )
}

// ─── 점수 기준 안내 모달 ────────────────────────────────────────────────────────
function ScoreInfoModal({ onClose }) {
  const items = [
    {
      label: 'A. 가격 예측',
      max: '35점',
      rows: [
        { cond: '+15% 이상', pts: '35점' },
        { cond: '+10~15%',   pts: '28점' },
        { cond: '+5~10%',    pts: '21점' },
        { cond: '0~+5%',     pts: '12점' },
        { cond: '하락 예측',  pts: '0점' },
      ],
    },
    {
      label: 'B. 지역 뉴스',
      max: '20점',
      rows: [
        { cond: '호재 impact 합 − 악재 impact 합 (net)을 50 기준으로 정규화', pts: '0~20점' },
        { cond: '뉴스 데이터 없음', pts: '0점' },
      ],
    },
    {
      label: 'C. 전고점 대비',
      max: '25점',
      rows: [
        { cond: '전고점 대비 −20% 이하', pts: '25점' },
        { cond: '−10~−20%',              pts: '18점' },
        { cond: '−5~−10%',               pts: '11점' },
        { cond: '0~−5%',                 pts: '5점' },
        { cond: '전고점 초과',            pts: '0점' },
      ],
    },
    {
      label: 'D. 예산 적합도',
      max: '20점',
      rows: [
        { cond: '여유 매수 가능 (DSR ≤37%)', pts: '20점' },
        { cond: '빠듯하게 가능 (DSR ≤40%)', pts: '11점' },
        { cond: '매수 불가 또는 미입력',      pts: '0점' },
      ],
    },
  ]

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4" onClick={onClose}>
      <div
        className="bg-gray-900 border border-gray-700 rounded-xl shadow-2xl w-full max-w-lg p-5 space-y-4 max-h-[90vh] overflow-y-auto"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-gray-100">추천 점수 계산 기준</h2>
          <button className="text-gray-500 hover:text-gray-300 text-lg leading-none" onClick={onClose}>✕</button>
        </div>

        <p className="text-xs text-gray-500 leading-relaxed">
          총점 = (A + B + C + D) × 신뢰도 보정 · 최대 85점 → 100점 환산 표시
        </p>

        <div className="space-y-3">
          {items.map(it => (
            <div key={it.label} className="bg-gray-800/60 rounded-lg p-3">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold text-gray-200">{it.label}</span>
                <span className="text-xs text-blue-400 font-medium">최대 {it.max}</span>
              </div>
              <div className="space-y-1">
                {it.rows.map(r => (
                  <div key={r.cond} className="flex items-start justify-between gap-2">
                    <span className="text-xs text-gray-400">{r.cond}</span>
                    <span className="text-xs text-gray-300 font-medium flex-shrink-0">{r.pts}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="bg-gray-800/60 rounded-lg p-3 space-y-1">
          <p className="text-xs font-semibold text-gray-200 mb-2">신뢰도 보정</p>
          <div className="flex justify-between"><span className="text-xs text-gray-400">예측 신뢰도 낮음</span><span className="text-xs text-gray-300">× 0.8</span></div>
          <div className="flex justify-between"><span className="text-xs text-gray-400">예측 신뢰도 보통/높음</span><span className="text-xs text-gray-300">× 1.0</span></div>
        </div>

        <div className="bg-gray-800/60 rounded-lg p-3 space-y-1">
          <p className="text-xs font-semibold text-gray-200 mb-2">종합 판정</p>
          <div className="flex justify-between"><span className="text-xs text-green-400">80점 이상</span><span className="text-xs text-gray-300">매수 적극 검토</span></div>
          <div className="flex justify-between"><span className="text-xs text-yellow-400">60~79점</span><span className="text-xs text-gray-300">조건부 검토</span></div>
          <div className="flex justify-between"><span className="text-xs text-gray-500">60점 미만</span><span className="text-xs text-gray-300">관망 권장</span></div>
        </div>
      </div>
    </div>
  )
}

// ─── TOP 추천 카드 ─────────────────────────────────────────────────────────────
function TopRecommendCard({ item, rank, onSelect }) {
  const { score } = item
  const pred12pct = item.pred_12m && item.current_price
    ? ((item.pred_12m - item.current_price) / item.current_price * 100).toFixed(1)
    : null

  const verdictStyle =
    score.total >= 80 ? 'bg-green-900/30 text-green-400' :
    score.total >= 60 ? 'bg-yellow-900/30 text-yellow-400' :
    'bg-gray-800 text-gray-500'

  const verdictLabel =
    score.total >= 80 ? '✅ 매수 적극 검토' :
    score.total >= 60 ? '🟡 조건부 검토' : '⏳ 관망 권장'

  return (
    <div
      className="card cursor-pointer hover:border-gray-600 transition-all space-y-3"
      onClick={() => onSelect(item.complex_id)}
    >
      <div className="flex items-start gap-3">
        <div className="relative flex-shrink-0">
          <ScoreGauge score={score.total} size={68} />
          <span className="absolute -top-1 -left-1 w-5 h-5 rounded-full bg-gray-700 text-xs text-gray-300 flex items-center justify-center font-bold">
            {rank}
          </span>
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-gray-100 line-clamp-1">{item.complex_name}</p>
          {item.unit_type_label && (
            <p className="text-xs text-gray-500 mt-0.5">
              {item.unit_type_label}
              {item.exclusive_area ? ` (${item.exclusive_area.toFixed(0)}㎡)` : ''}
            </p>
          )}
          <div className="flex items-end gap-3 mt-2 flex-wrap">
            <div>
              <p className="text-xs text-gray-600">현재가</p>
              <p className="text-sm font-bold text-blue-400">{formatPrice(item.current_price)}</p>
            </div>
            {item.pred_12m && (
              <div>
                <p className="text-xs text-gray-600">12개월 예측</p>
                <p className="text-sm font-bold text-orange-400">{formatPrice(item.pred_12m)}</p>
              </div>
            )}
            {pred12pct !== null && (
              <div>
                <p className="text-xs text-gray-600">예측 등락</p>
                <p className={`text-sm font-bold ${parseFloat(pred12pct) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                  {parseFloat(pred12pct) >= 0 ? '+' : ''}{pred12pct}%
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
      <span className={`inline-block px-2 py-0.5 text-xs rounded-full font-medium ${verdictStyle}`}>
        {verdictLabel}
      </span>
    </div>
  )
}

// ─── 관심 단지 미니 카드 ────────────────────────────────────────────────────────
function WatchlistMiniCard({ item, onSelect }) {
  const pct = item.achievement_rate != null ? Math.min(100, item.achievement_rate) : null
  const achieved = item.achievement_rate != null && item.achievement_rate >= 100

  return (
    <div
      className="card cursor-pointer hover:border-gray-600 transition-colors"
      onClick={() => onSelect(item.complex_id)}
    >
      <div className="flex items-start justify-between gap-2 mb-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-gray-200 line-clamp-1">{item.complex_name}</p>
          {item.unit_type_label && (
            <p className="text-xs text-gray-600">{item.unit_type_label}</p>
          )}
        </div>
        <p className="text-xs font-bold text-blue-400 flex-shrink-0">{formatPrice(item.current_price)}</p>
      </div>

      {pct !== null ? (
        <div>
          <div className="flex justify-between text-xs text-gray-600 mb-1">
            <span>목표가 달성률</span>
            <span className={achieved ? 'text-blue-400 font-bold' : ''}>
              {achieved ? '🎉 달성!' : `${item.achievement_rate.toFixed(0)}%`}
            </span>
          </div>
          <div className="h-1 bg-gray-800 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${achieved ? 'bg-blue-500' : pct >= 80 ? 'bg-green-500' : pct >= 50 ? 'bg-orange-500' : 'bg-red-500'}`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      ) : (
        <p className="text-xs text-gray-600">목표가 미설정</p>
      )}
    </div>
  )
}

// ─── 뉴스 하이라이트 카드 ────────────────────────────────────────────────────────
const NEWS_STYLE = {
  호재: { border: 'border-l-green-500', text: 'text-green-400' },
  악재: { border: 'border-l-red-500',   text: 'text-red-400' },
  중립: { border: 'border-l-gray-600',  text: 'text-gray-400' },
}

function NewsHighlightCard({ item }) {
  const s = NEWS_STYLE[item.sentiment] || NEWS_STYLE['중립']
  return (
    <a
      href={item.url || '#'}
      target="_blank"
      rel="noopener noreferrer"
      className={`block border-l-4 ${s.border} pl-3 py-2 hover:bg-gray-800/40 rounded-r transition-colors`}
    >
      <div className="flex items-center gap-2 mb-1">
        <span className={`text-xs font-medium ${s.text}`}>{item.sentiment}</span>
        {item.region && <span className="text-xs text-gray-600">{item.region}</span>}
        {item.impact_score != null && (
          <span className="text-xs text-gray-600">impact {item.impact_score}</span>
        )}
      </div>
      <p className="text-xs text-gray-300 line-clamp-2 leading-snug">{item.title}</p>
    </a>
  )
}

// ─── 메인 대시보드 ─────────────────────────────────────────────────────────────
export default function Dashboard() {
  const { profile } = useProfile()
  const navigate = useNavigate()

  const [topItems, setTopItems] = useState([])
  const [watchlist, setWatchlist] = useState([])
  const [news, setNews] = useState([])
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedComplexId, setSelectedComplexId] = useState(null)
  const [showScoreInfo, setShowScoreInfo] = useState(false)

  const profileParams = useMemo(() => ({
    annual_income: profile.annual_income || undefined,
    cash: profile.cash || undefined,
    is_no_home: profile.is_no_home,
    existing_monthly: profile.existing_monthly || undefined,
    interest_rate: profile.interest_rate || 3.5,
    loan_period: profile.loan_period || 30,
  }), [profile])

  useEffect(() => {
    setLoading(true)
    Promise.all([
      api.getTopRecommend({ limit: 5, ...profileParams }),
      api.getWatchlist(),
      api.getNews({ limit: 30 }),
      api.getAlertLogs(50),
    ])
      .then(([top, wl, allNews, logs]) => {
        setTopItems(top)
        setWatchlist(wl)
        setNews(allNews.filter(n => (n.impact_score || 0) >= 7).slice(0, 3))
        const now = new Date()
        const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
        setAlerts(logs.filter(l => l.sent_at && l.sent_at.startsWith(thisMonth)))
      })
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [profileParams])

  const hasProfile = profile.annual_income > 0
  const budgetSuitable = topItems.filter(i => ['ok', 'tight'].includes(i.score?.affordability)).length

  return (
    <>
      {selectedComplexId && (
        <ComplexDetailModal complexId={selectedComplexId} onClose={() => setSelectedComplexId(null)} />
      )}

      <div className="space-y-6">
        {/* 헤더 */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-gray-100">대시보드</h1>
            <p className="text-sm text-gray-500 mt-0.5">즐겨찾기 단지 종합 분석 리포트</p>
          </div>
          {loading && (
            <svg className="w-5 h-5 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
          )}
        </div>

        {/* 상단 요약 바 */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatCard
            label="보유 현금"
            value={hasProfile ? formatPrice(profile.cash) : '미등록'}
            sub={hasProfile ? '프로필 기준' : '내 정보 등록 필요'}
            accent={hasProfile ? 'text-blue-400' : 'text-gray-600'}
          />
          <StatCard
            label="관심 단지"
            value={`${watchlist.length}개`}
            sub="즐겨찾기 등록"
          />
          <StatCard
            label="이달 알림"
            value={`${alerts.length}건`}
            sub={`${new Date().getMonth() + 1}월 수신`}
          />
          <StatCard
            label="예산 적합"
            value={hasProfile ? `${budgetSuitable}개` : '-'}
            sub={hasProfile ? '매입 가능 단지' : '프로필 등록 후 확인'}
            accent={hasProfile && budgetSuitable > 0 ? 'text-green-400' : undefined}
          />
        </div>

        {/* 섹션 1: 추천 단지 TOP 5 */}
        <section>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-gray-300">추천 단지 TOP 5</h2>
              <button
                onClick={() => setShowScoreInfo(true)}
                className="w-4 h-4 rounded-full bg-gray-700 hover:bg-gray-600 text-gray-400 hover:text-gray-200 text-xs flex items-center justify-center transition-colors flex-shrink-0"
                title="점수 계산 기준 보기"
              >
                ?
              </button>
            </div>
            {!hasProfile && (
              <span className="text-xs text-gray-600">※ 내 정보 등록 시 예산 적합도 반영</span>
            )}
          </div>
          {showScoreInfo && <ScoreInfoModal onClose={() => setShowScoreInfo(false)} />}

          {topItems.length === 0 && !loading ? (
            <div className="card text-center py-8 space-y-2">
              <p className="text-sm text-gray-500">즐겨찾기 단지가 없습니다.</p>
              <p className="text-xs text-gray-600">지역탐색에서 단지를 즐겨찾기에 추가하세요.</p>
              <button
                className="mt-2 text-xs text-blue-400 hover:text-blue-300 transition-colors"
                onClick={() => navigate('/explorer')}
              >
                지역탐색 →
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {topItems.map((item, i) => (
                <TopRecommendCard
                  key={item.watchlist_id}
                  item={item}
                  rank={i + 1}
                  onSelect={setSelectedComplexId}
                />
              ))}
            </div>
          )}
        </section>

        {/* 섹션 2: 관심 단지 모니터링 */}
        {watchlist.length > 0 && (
          <section>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-gray-300">관심 단지 모니터링</h2>
              <button
                className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
                onClick={() => navigate('/watchlist')}
              >
                전체 보기 →
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {watchlist.slice(0, 6).map(item => (
                <WatchlistMiniCard key={item.id} item={item} onSelect={setSelectedComplexId} />
              ))}
            </div>
          </section>
        )}

        {/* 섹션 3: 뉴스 하이라이트 */}
        <section>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-gray-300">뉴스 하이라이트 (impact 7+)</h2>
            <button
              className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
              onClick={() => navigate('/news')}
            >
              전체 보기 →
            </button>
          </div>
          {news.length === 0 ? (
            <div className="card text-center py-6">
              <p className="text-sm text-gray-600">impact 7점 이상 뉴스가 없습니다.</p>
              <button
                className="mt-2 text-xs text-blue-400 hover:text-blue-300 transition-colors"
                onClick={() => navigate('/news')}
              >
                뉴스 수집하기 →
              </button>
            </div>
          ) : (
            <div className="card space-y-3">
              {news.map(item => (
                <NewsHighlightCard key={item.id} item={item} />
              ))}
            </div>
          )}
        </section>
      </div>
    </>
  )
}
