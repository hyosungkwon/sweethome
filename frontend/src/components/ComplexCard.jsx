import { useNavigate } from 'react-router-dom'

function formatPrice(manwon) {
  if (manwon == null) return '-'
  if (manwon >= 10000) {
    const eok = Math.floor(manwon / 10000)
    const rem = manwon % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${manwon.toLocaleString()}만`
}

export default function ComplexCard({ complex, onSelect }) {
  const navigate = useNavigate()

  function handleClick() {
    if (onSelect) onSelect(complex.id)
    else navigate(`/complex/${complex.id}`)
  }

  return (
    <div
      className="card cursor-pointer hover:border-blue-600 hover:bg-gray-800 transition-all duration-200 group"
      onClick={handleClick}
    >
      <div className="flex items-start justify-between mb-3">
        <h3 className="font-semibold text-gray-100 text-sm leading-tight group-hover:text-blue-400 transition-colors line-clamp-2">
          {complex.name}
        </h3>
        {complex.build_year && (
          <span className="ml-2 flex-shrink-0 text-xs text-gray-500">
            {complex.build_year}년
          </span>
        )}
      </div>

      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-500">최근 거래가</span>
          <span className="text-sm font-bold text-blue-400">
            {formatPrice(complex.recent_price)}
          </span>
        </div>

        {complex.recent_date && (
          <div className="flex items-center justify-between">
            <span className="text-xs text-gray-500">거래일</span>
            <span className="text-xs text-gray-400">{complex.recent_date}</span>
          </div>
        )}

        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-500">세대수</span>
          <span className="text-xs text-gray-400">
            {complex.total_units ? `${complex.total_units.toLocaleString()}세대` : '-'}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-500">평형수</span>
          <span className="text-xs text-gray-400">
            {complex.unit_type_count > 0 ? `${complex.unit_type_count}종` : '-'}
          </span>
        </div>
      </div>

      {complex.address && (
        <p className="mt-3 text-xs text-gray-600 truncate">{complex.address}</p>
      )}
    </div>
  )
}
