import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getMarketPulse } from '../api/marketPulse'

/**
 * 「서울 선행 · 기흥구 거래절벽 · 관망 신호」 요약 카드 (v1.27.0).
 *
 * - 데이터: 07:00 스냅샷의 `market_pulse.json` (NAS 07:20 브리핑과 같은 파일)
 * - 신호가 하나도 없으면 카드를 그리지 않는다(추정 문구 금지 — 매물·예측과 같은 규칙)
 * - 다크 테마·390px 모바일 기준: 세 신호는 1열 → sm 이상 3열
 */

const TONE_BADGE = {
  bad: 'bg-red-900/40 border-red-700 text-red-300',
  warn: 'bg-amber-900/40 border-amber-700 text-amber-300',
  neutral: 'bg-gray-800 border-gray-700 text-gray-300',
  good: 'bg-green-900/40 border-green-800 text-green-300',
}

const DIR_COLOR = {
  하락: 'text-red-400',
  상승: 'text-green-400',
  혼조: 'text-gray-300',
  보합: 'text-gray-300',
  집계중: 'text-gray-400',
}

const LEVEL_COLOR = {
  거래절벽: 'text-red-400',
  급감: 'text-amber-400',
  둔화: 'text-amber-300',
  보합: 'text-gray-300',
  활발: 'text-green-400',
  '표본 부족': 'text-gray-400',
  집계중: 'text-gray-400',
}

function pctText(value) {
  if (value === null || value === undefined) return null
  return `${value > 0 ? '+' : ''}${value.toFixed(1)}%`
}

function SignalRow({ label, value, valueClass, detail, extra }) {
  return (
    <div className="rounded-lg border border-gray-800 bg-gray-950/40 px-3 py-2.5 min-w-0">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-[11px] text-gray-400 truncate">{label}</p>
        <p className={`text-sm font-semibold tabular-nums flex-shrink-0 ${valueClass || 'text-gray-100'}`}>{value}</p>
      </div>
      {detail && <p className="text-[11px] text-gray-400 mt-1 leading-snug break-keep">{detail}</p>}
      {extra}
    </div>
  )
}

function MonthlyBars({ monthly }) {
  if (!monthly || monthly.length === 0) return null
  const max = Math.max(...monthly.map(m => m.count || 0), 1)
  return (
    <div className="flex items-end gap-1 mt-2" aria-hidden="true">
      {monthly.map(m => (
        <div key={m.ym} className="flex-1 min-w-0" title={`${m.ym} ${m.count}건`}>
          <div
            className="w-full rounded-sm bg-blue-500/60"
            style={{ height: `${Math.max(3, Math.round((m.count / max) * 22))}px` }}
          />
          <p className="text-[10px] text-gray-500 text-center mt-0.5 tabular-nums">{m.ym.slice(5)}</p>
        </div>
      ))}
    </div>
  )
}

export default function MarketPulseCard() {
  const [pulse, setPulse] = useState(null)
  const [failed, setFailed] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    let cancelled = false
    getMarketPulse()
      .then(data => { if (!cancelled) setPulse(data) })
      .catch(() => { if (!cancelled) setFailed(true) })
    return () => { cancelled = true }
  }, [])

  if (failed || !pulse) return null

  const verdict = pulse.verdict || {}
  const signals = pulse.signals || {}
  const seoul = signals.seoul_leading || {}
  const giheung = signals.giheung_cliff || {}
  const jeonse = signals.jeonse || {}
  const badgeClass = TONE_BADGE[verdict.tone] || TONE_BADGE.neutral

  const seoulValue = seoul.available
    ? (seoul.direction || '집계중')
    : '신호 없음'
  const seoulDetail = seoul.available
    ? (seoul.note || seoul.source_label || '')
    : seoul.note

  const giheungValue = giheung.available ? (giheung.level || '집계중') : '데이터 없음'
  const giheungDetail = giheung.available
    ? [
        `${giheung.deal_count_3m?.toLocaleString?.() ?? '-'}건`,
        pctText(giheung.volume_change_pct),
        pctText(giheung.price_change_3m_pct) ? `평당 ${pctText(giheung.price_change_3m_pct)}` : null,
      ].filter(Boolean).join(' · ')
    : giheung.note

  const jeonseValue = jeonse.available ? (jeonse.direction || '집계중') : '신호 없음'
  const jeonseDetail = jeonse.available ? jeonse.note : jeonse.note

  return (
    <section id="market-pulse-card" aria-label="서울 선행 · 기흥구 거래절벽 · 관망 신호">
      <div className="card">
        <div className="flex items-start justify-between gap-2 flex-wrap">
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-gray-200 flex items-center gap-1.5">
              <span aria-hidden="true">🧭</span>
              <span className="truncate">서울 선행 · 기흥구 거래절벽 · 관망 신호</span>
            </h2>
            <div className="flex items-center gap-2 flex-wrap mt-0.5">
              <p className="text-[11px] text-gray-400">
                기준일 {pulse.as_of || '-'} · 매일 07:00 자동 갱신
              </p>
              <span className={`px-2 py-0.5 text-[11px] rounded border font-medium ${badgeClass}`}>
                {verdict.level || '집계중'}
              </span>
            </div>
          </div>
        </div>

        <div className="mt-3 grid grid-cols-1 sm:grid-cols-3 gap-2">
          <SignalRow
            label="서울 선행 (강남3구·마용성)"
            value={seoulValue}
            valueClass={DIR_COLOR[seoulValue] || 'text-gray-100'}
            detail={seoulDetail}
          />
          <SignalRow
            label="기흥구 거래량 (거래절벽 신호)"
            value={giheungValue}
            valueClass={LEVEL_COLOR[giheungValue] || 'text-gray-100'}
            detail={giheungDetail}
            extra={giheung.available ? <MonthlyBars monthly={giheung.monthly} /> : null}
          />
          <SignalRow
            label="전세 하방 변수"
            value={jeonseValue}
            valueClass={DIR_COLOR[jeonseValue] || 'text-gray-100'}
            detail={jeonseDetail}
          />
        </div>

        {verdict.action && (
          <div className="mt-3 rounded-lg border border-blue-900/60 bg-blue-950/30 px-3 py-2">
            <p className="text-[11px] font-semibold text-blue-300">
              {verdict.deadline
                ? `관망 판단 · ${verdict.deadline}${verdict.days_left !== null && verdict.days_left !== undefined
                    ? (verdict.days_left >= 0 ? ` (D-${verdict.days_left})` : ` (${-verdict.days_left}일 경과)`)
                    : ''}`
                : '관망 판단'}
            </p>
            <p className="text-xs text-gray-200 mt-0.5 leading-snug break-keep">{verdict.action}</p>
            {verdict.jeonse_support && (
              <p className="text-[11px] text-gray-400 mt-1 leading-snug break-keep">{verdict.jeonse_support}</p>
            )}
          </div>
        )}

        <div className="mt-2.5 flex items-center justify-between gap-2">
          <p className="text-[11px] text-gray-500 leading-snug">
            출처: {[seoul.source_label, jeonse.source_label].filter(Boolean).join(' · ') || '수집 전'}
          </p>
          <button
            type="button"
            onClick={() => navigate('/compare')}
            className="flex-shrink-0 min-h-[32px] px-2 py-1 text-[11px] text-blue-300 hover:text-blue-200 rounded transition-colors"
          >
            구별 비교 →
          </button>
        </div>
      </div>
    </section>
  )
}
