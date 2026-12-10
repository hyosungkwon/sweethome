import { datasetLine, stalenessDays } from '../utils/dataSource'

/**
 * 데이터셋 출처·기준시각·다음 갱신·지연 여부를 한 형식으로 보여 주는 공통 한 줄(P1).
 *
 * 기존 화면마다 다른 문구("데이터 기준 …", "출처: …", "갱신 …")를 이 컴포넌트로 통일한다.
 * 값이 없어도 "출처 … · 기준 -" 로 최소 정보는 남겨, 데이터 나이를 숨기지 않는다.
 */
export default function DataSourceNote({
  dataset,
  asOf,
  staleDays,
  overrides,
  className = '',
  icon = 'ⓘ',
}) {
  const days = staleDays ?? stalenessDays(asOf)
  const text = datasetLine(dataset, { asOf, staleDays: days, overrides })
  if (!text) return null
  // 3일 이내는 회색, 4~30일은 노랑, 30일 초과는 빨강 — 지연 여부를 색으로도 알린다.
  const tone =
    days == null
      ? 'text-gray-500'
      : days <= 2
        ? 'text-gray-500'
        : days <= 30
          ? 'text-amber-400'
          : 'text-red-400'
  return (
    <p className={`text-[11px] leading-snug ${tone} ${className}`} title={text}>
      <span className="mr-1 opacity-80" aria-hidden="true">{icon}</span>
      {text}
    </p>
  )
}
