import { useNavigate } from 'react-router-dom'
import { useProfile } from '../context/ProfileContext'
import { formatPrice, getAffordability, getRegionRule } from '../constants/regionRules'

const AFFORD_BADGE = {
  ok:    { label: '매수가능', cls: 'bg-green-900/30 border-green-700/70 text-green-300' },
  tight: { label: '빠듯',     cls: 'bg-yellow-900/30 border-yellow-700/70 text-yellow-300' },
  no:    { label: '예산초과', cls: 'bg-gray-800 border-gray-700 text-gray-300' },
}

const DISCOUNT_BADGE = {
  급매:   { label: '🔥 급매', cls: 'bg-red-900/40 border-red-700 text-red-300' },
  저렴:   { label: '저렴',    cls: 'bg-emerald-900/30 border-emerald-700 text-emerald-300' },
  신고가: { label: '신고가',  cls: 'bg-purple-900/30 border-purple-700 text-purple-300' },
}

export default function ComplexCard({ complex, onSelect, showRegion = false, profileMeta = null }) {
  const navigate = useNavigate()
  const { profile } = useProfile()

  function handleClick() {
    if (onSelect) onSelect(complex.id)
    else navigate(`/complex/${complex.id}`)
  }

  const afford = getAffordability(complex.recent_price, complex.dong_code, profile)
  const badge = afford ? AFFORD_BADGE[afford] : null
  const rule = showRegion ? getRegionRule(complex.dong_code) : null

  return (
    <div
      className="card cursor-pointer hover:border-blue-600 active:bg-gray-800/80 transition-all duration-150 group"
      onClick={handleClick}
    >
      <div className="flex items-start justify-between gap-2 mb-2.5">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 flex-wrap">
            {rule && rule.shortName !== '기타' && (
              <span className="px-1.5 py-0.5 text-xs rounded bg-gray-800 border border-gray-700 text-gray-300">
                {rule.shortFullName}
              </span>
            )}
            {badge && (
              <span className={`px-1.5 py-0.5 text-xs rounded border font-medium ${badge.cls}`}>
                {badge.label}
              </span>
            )}
          </div>
          <h3 className="font-semibold text-gray-100 text-sm leading-snug group-hover:text-blue-400 transition-colors line-clamp-2 mt-1">
            {complex.name}
          </h3>
        </div>
        {complex.build_year && (
          <span className="flex-shrink-0 text-xs text-gray-400 mt-0.5 tabular-nums">
            {complex.build_year}년
          </span>
        )}
      </div>

      <div className="flex items-baseline justify-between gap-2 mb-1.5">
        <span className="text-xs text-gray-400">최근 실거래가</span>
        <div className="flex items-center gap-1.5">
          {complex.discount_badge && DISCOUNT_BADGE[complex.discount_badge] && (
            <span className={`px-1.5 py-0.5 text-xs rounded border font-semibold ${DISCOUNT_BADGE[complex.discount_badge].cls}`}>
              {DISCOUNT_BADGE[complex.discount_badge].label}
            </span>
          )}
          <span className="text-base font-bold text-blue-400 tabular-nums whitespace-nowrap">
            {formatPrice(complex.recent_price)}
          </span>
        </div>
      </div>
      {complex.discount_pct != null && complex.discount_ref_price > 0 && (
        <p className="text-xs text-gray-400 text-right mb-2 tabular-nums">
          직전 3개월 중위 {formatPrice(complex.discount_ref_price)} 대비{' '}
          <span className={complex.discount_pct >= 2 ? 'text-red-400 font-semibold' : complex.discount_pct <= -5 ? 'text-purple-300 font-semibold' : 'text-gray-300'}>
            {complex.discount_pct > 0 ? `-${complex.discount_pct}%` : `+${Math.abs(complex.discount_pct)}%`}
          </span>
          <span className="text-gray-400 ml-1">({complex.discount_sample_count}건)</span>
        </p>
      )}

      <div className="flex items-center justify-between text-xs text-gray-400 pt-2 border-t border-gray-800/70 gap-2 tabular-nums">
        <span>{complex.recent_date || '거래일 없음'}</span>
        <span className="flex items-center gap-2 flex-shrink-0">
          {profileMeta?.station && profileMeta?.walk_min != null ? (
            <span className="text-blue-400">{profileMeta.station} {profileMeta.walk_min}분</span>
          ) : null}
          {(complex.total_units || profileMeta?.units) ? (
            <span>{(complex.total_units || profileMeta.units).toLocaleString()}세대</span>
          ) : null}
          {complex.unit_type_count > 0 ? <span>평형 {complex.unit_type_count}종</span> : null}
        </span>
      </div>

      {complex.address && (
        <p className="mt-2 text-xs text-gray-400 truncate">{complex.address}</p>
      )}
    </div>
  )
}
