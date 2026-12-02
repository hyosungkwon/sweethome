import { useNavigate } from 'react-router-dom'
import { useProfile } from '../context/ProfileContext'
import { formatPrice, getAffordability, getRegionRule } from '../constants/regionRules'

const AFFORD_BADGE = {
  ok:    { label: '매수가능', cls: 'bg-green-900/30 border-green-700/70 text-green-400' },
  tight: { label: '빠듯',     cls: 'bg-yellow-900/30 border-yellow-700/70 text-yellow-400' },
  no:    { label: '예산초과', cls: 'bg-gray-800 border-gray-700 text-gray-500' },
}

export default function ComplexCard({ complex, onSelect, showRegion = false }) {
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
              <span className="px-1.5 py-0.5 text-[10px] rounded bg-gray-800 border border-gray-700 text-gray-400">
                {rule.shortFullName}
              </span>
            )}
            {badge && (
              <span className={`px-1.5 py-0.5 text-[10px] rounded border font-medium ${badge.cls}`}>
                {badge.label}
              </span>
            )}
          </div>
          <h3 className="font-semibold text-gray-100 text-sm leading-snug group-hover:text-blue-400 transition-colors line-clamp-2 mt-1">
            {complex.name}
          </h3>
        </div>
        {complex.build_year && (
          <span className="flex-shrink-0 text-xs text-gray-500 mt-0.5">
            {complex.build_year}년
          </span>
        )}
      </div>

      <div className="flex items-baseline justify-between gap-2 mb-2">
        <span className="text-xs text-gray-500">최근 실거래가</span>
        <span className="text-base font-bold text-blue-400">
          {formatPrice(complex.recent_price)}
        </span>
      </div>

      <div className="flex items-center justify-between text-xs text-gray-500 pt-2 border-t border-gray-800/70 gap-2">
        <span>{complex.recent_date || '거래일 없음'}</span>
        <span className="flex items-center gap-2 flex-shrink-0">
          {complex.total_units ? <span>{complex.total_units.toLocaleString()}세대</span> : null}
          {complex.unit_type_count > 0 ? <span>평형 {complex.unit_type_count}종</span> : null}
        </span>
      </div>

      {complex.address && (
        <p className="mt-2 text-xs text-gray-600 truncate">{complex.address}</p>
      )}
    </div>
  )
}
