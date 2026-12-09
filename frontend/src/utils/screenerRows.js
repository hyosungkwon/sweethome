/**
 * 24단지 통합 스크리너 순수 데이터 변환 모듈 (작업 10-A).
 *
 * - React·DOM·브라우저 API에 의존하지 않는 순수 함수 모듈.
 * - 입력은 `frontend/public/data/listings_index.json` 단일 소스.
 * - 파생 지표는 화면 표시·정렬 전용이며 JSON에 저장하지 않는다.
 * - 표본 3건 미만은 절대 0으로 채우지 않고 `null` + 사유 문구로 반환한다.
 */

const MIN_SAMPLE = 3

function toFiniteNumber(value) {
  if (value === null || value === undefined || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

function round1(value) {
  return Math.round(value * 10) / 10
}

function medianOf(values) {
  const nums = values.filter(v => typeof v === 'number' && Number.isFinite(v)).sort((a, b) => a - b)
  if (nums.length === 0) return null
  const mid = Math.floor(nums.length / 2)
  if (nums.length % 2 === 1) return nums[mid]
  return (nums[mid - 1] + nums[mid]) / 2
}

function buildJeonseReason(count) {
  if (count <= 0) return '전세 호가 없음'
  if (count < MIN_SAMPLE) return `전세 호가 표본 부족(${count}건)`
  return null
}

function buildMonthlyReason(count, hasSale) {
  if (count <= 0) return '월세 호가 없음'
  if (count < MIN_SAMPLE) return `월세 호가 표본 부족(${count}건)`
  if (!hasSale) return '매매 호가 부족'
  return null
}

function buildTxReason(txMedian, txCount) {
  if (txMedian == null || txCount < MIN_SAMPLE) return '실거래 3건 미만'
  return null
}

/**
 * `listings_index.json`을 스크리너 행 배열과 상단 요약 객체로 변환한다.
 *
 * @param {object | null | undefined} listingsIndex
 * @param {object} [opts]
 * @returns {{ rows: Array<object>, summary: object }}
 */
export function buildScreenerRows(listingsIndex, opts = {}) {
  const minSample = Number.isInteger(opts.minSample) && opts.minSample > 0 ? opts.minSample : MIN_SAMPLE
  const complexes = listingsIndex?.complexes && typeof listingsIndex.complexes === 'object'
    ? listingsIndex.complexes
    : {}

  const rows = Object.entries(complexes).map(([idKey, raw]) => {
    const entry = raw || {}
    const id = String(idKey)
    const saleCount = Number(entry.count ?? 0)
    const rawMedianAsking = toFiniteNumber(entry.median_asking)
    const medianAsking = saleCount >= minSample && rawMedianAsking != null && rawMedianAsking > 0
      ? rawMedianAsking
      : null

    const jeonseBlock = entry.rent?.jeonse || null
    const jeonseCount = Number(jeonseBlock?.count ?? entry.rent_summary?.jeonse_count ?? 0)
    const rawJeonseMedian = toFiniteNumber(
      jeonseBlock?.median_deposit ?? entry.rent_summary?.jeonse_median ?? null
    )
    // 파생 규칙 1: 전세 count < 3 이면 jeonse_median은 null (표본 부족 추정 금지)
    const jeonseMedian = jeonseCount >= minSample && rawJeonseMedian != null && rawJeonseMedian > 0
      ? rawJeonseMedian
      : null

    // 파생 규칙 2: gap_asking_manwon(JSON) 우선(단일 소스, 차이>100만원이어도 경고 없이 JSON 우선),
    // 없으면 median_asking - jeonse_median
    const jsonGap = toFiniteNumber(entry.gap_asking_manwon)
    const gapManwon = jsonGap != null
      ? jsonGap
      : (medianAsking != null && jeonseMedian != null ? Math.round(medianAsking - jeonseMedian) : null)

    // 파생 규칙 3: jeonse_ratio_asking_pct(JSON) 우선, 없으면 jeonse_median / median_asking * 100 (0.1 반올림)
    const jsonRatio = toFiniteNumber(entry.jeonse_ratio_asking_pct)
    const jeonseRatioPct = jsonRatio != null
      ? jsonRatio
      : (medianAsking != null && medianAsking > 0 && jeonseMedian != null
        ? round1((jeonseMedian / medianAsking) * 100)
        : null)

    const monthlyBlock = entry.rent?.monthly || null
    const monthlyCount = Number(monthlyBlock?.count ?? entry.rent_summary?.monthly_count ?? 0)
    const rawMonthlyDeposit = toFiniteNumber(monthlyBlock?.median_deposit)
    const rawMonthlyRent = toFiniteNumber(monthlyBlock?.median_monthly_rent)
    const monthlyDeposit = monthlyCount >= minSample && rawMonthlyDeposit != null ? rawMonthlyDeposit : null
    const monthlyRent = monthlyCount >= minSample && rawMonthlyRent != null && rawMonthlyRent > 0
      ? rawMonthlyRent
      : null

    // 파생 규칙 4: 월세 수익률 = median_monthly_rent * 12 / median_asking * 100
    // 주의: 보증금은 수익률 분모/분자에 넣지 않는다(단순 연환산 월세 수익률 기준).
    const monthlyYieldPct = monthlyCount >= minSample && monthlyRent != null && medianAsking != null && medianAsking > 0
      ? round1((monthlyRent * 12 / medianAsking) * 100)
      : null

    const txCount = Number(entry.tx_median_3m_count ?? 0)
    const rawTxMedian = toFiniteNumber(entry.tx_median_3m)
    const txMedian3m = txCount >= minSample && rawTxMedian != null && rawTxMedian > 0 ? rawTxMedian : null
    const askGapPct = txMedian3m != null ? toFiniteNumber(entry.ask_gap_pct) : null

    const jeonseReason = jeonseRatioPct == null || gapManwon == null
      ? buildJeonseReason(jeonseCount)
      : null
    const monthlyReason = monthlyYieldPct == null
      ? buildMonthlyReason(monthlyCount, medianAsking != null)
      : null
    const txReason = buildTxReason(txMedian3m, txCount)

    return {
      id,
      complex_id: Number(id),
      complex_name: entry.complex_name || `단지 ${id}`,
      watch: Boolean(entry.watch),
      stale: Boolean(entry.stale),
      as_of: entry.as_of || listingsIndex?.ref_date || null,
      sale_count: saleCount,
      min_asking: toFiniteNumber(entry.min_asking),
      median_asking: medianAsking,
      jeonse_count: jeonseCount,
      jeonse_median: jeonseMedian,
      jeonse_reason: jeonseReason,
      gap_manwon: gapManwon,
      jeonse_ratio_pct: jeonseRatioPct,
      monthly_count: monthlyCount,
      monthly_deposit: monthlyDeposit,
      monthly_rent: monthlyRent,
      monthly_yield_pct: monthlyYieldPct,
      monthly_reason: monthlyReason,
      tx_median_3m: txMedian3m,
      tx_median_3m_count: txCount,
      tx_reason: txReason,
      ask_gap_pct: askGapPct,
      bargain_count: Number(entry.bargain_count ?? 0),
      new_count: Number(entry.new_count ?? 0),
      cut_count: Number(entry.cut_count ?? 0),
      removed_count: Number(entry.removed_count ?? 0),
    }
  })

  const validRatios = rows.map(r => r.jeonse_ratio_pct).filter(v => v != null)
  const validGaps = rows.map(r => r.gap_manwon).filter(v => v != null)
  const ratioMed = medianOf(validRatios)
  const gapMed = medianOf(validGaps)

  const summary = {
    total_count: rows.length,
    jeonse_valid_count: validRatios.length,
    gap_valid_count: validGaps.length,
    median_jeonse_ratio_pct: ratioMed != null ? round1(ratioMed) : null,
    median_gap_manwon: gapMed != null ? Math.round(gapMed) : null,
    as_of: rows.find(r => r.as_of)?.as_of || listingsIndex?.ref_date || null,
    generated_at: listingsIndex?.generated_at || null,
    collected_at: listingsIndex?.collected_at || null,
    source: listingsIndex?.source || null,
  }

  return { rows, summary }
}

/**
 * 스크리너 행을 지정 키로 정렬한다. null 값은 오름/내림차순 모두 맨 아래로 보낸다.
 *
 * @param {Array<object>} rows
 * @param {'asking_asc'|'asking_desc'|'gap_asc'|'gap_desc'|'ratio_desc'|'yield_desc'} sortKey
 * @returns {Array<object>}
 */
export function sortRows(rows, sortKey = 'gap_asc') {
  const list = Array.isArray(rows) ? [...rows] : []
  const spec = {
    asking_asc: { field: 'median_asking', dir: 1 },
    asking_desc: { field: 'median_asking', dir: -1 },
    gap_asc: { field: 'gap_manwon', dir: 1 },
    gap_desc: { field: 'gap_manwon', dir: -1 },
    ratio_desc: { field: 'jeonse_ratio_pct', dir: -1 },
    yield_desc: { field: 'monthly_yield_pct', dir: -1 },
  }[sortKey]

  if (!spec) return list

  return list.sort((a, b) => {
    const av = a?.[spec.field]
    const bv = b?.[spec.field]
    const aNull = av === null || av === undefined || Number.isNaN(av)
    const bNull = bv === null || bv === undefined || Number.isNaN(bv)
    if (aNull && bNull) {
      return String(a?.complex_name || '').localeCompare(String(b?.complex_name || ''), 'ko')
    }
    if (aNull) return 1
    if (bNull) return -1
    if (av !== bv) return (av - bv) * spec.dir
    return String(a?.complex_name || '').localeCompare(String(b?.complex_name || ''), 'ko')
  })
}

/**
 * 스크리너 행을 필터링한다.
 *
 * - `fav`: `favoriteIds`가 제공되면 해당 ID 집합 기준, 실패(`null`/`undefined`) 시 `watch === true` 기준.
 *
 * @param {Array<object>} rows
 * @param {'all'|'fav'|'jeonse_ok'|'bargain'|'cut'} filter
 * @param {Set<string|number> | Array<string|number> | null | undefined} favoriteIds
 * @returns {Array<object>}
 */
export function filterRows(rows, filter = 'all', favoriteIds = null) {
  const list = Array.isArray(rows) ? rows : []
  switch (filter) {
    case 'fav': {
      if (favoriteIds instanceof Set) {
        const strSet = new Set(Array.from(favoriteIds, x => String(x)))
        return list.filter(r => strSet.has(String(r.id)))
      }
      if (Array.isArray(favoriteIds)) {
        const strSet = new Set(favoriteIds.map(x => String(x)))
        return list.filter(r => strSet.has(String(r.id)))
      }
      return list.filter(r => Boolean(r.watch))
    }
    case 'jeonse_ok':
      return list.filter(r => r.jeonse_ratio_pct != null && r.gap_manwon != null)
    case 'bargain':
      return list.filter(r => (r.bargain_count || 0) > 0)
    case 'cut':
      return list.filter(r => (r.cut_count || 0) > 0)
    case 'all':
    default:
      return [...list]
  }
}

function escapeCsvCell(value) {
  if (value === null || value === undefined) return ''
  const str = String(value)
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`
  }
  return str
}

/**
 * 스크리너 행을 BOM 포함 UTF-8 CSV(12컬럼) 문자열로 직렬화한다.
 *
 * @param {Array<object>} rows
 * @returns {string}
 */
export function toCsv(rows) {
  const headers = [
    '단지ID',
    '단지명',
    '매매호가중위(만원)',
    '전세호가중위(만원)',
    '갭(만원)',
    '전세가율(%)',
    '월세(보증금/월세)',
    '월세수익률(%)',
    '실거래3개월중위(만원)',
    '호가실거래괴리(%)',
    '변동(신규/인하/소멸/급매)',
    '기준일',
  ]

  const lines = [headers.map(escapeCsvCell).join(',')]
  for (const r of rows || []) {
    const monthlyText = r.monthly_deposit != null && r.monthly_rent != null
      ? `${r.monthly_deposit}/${r.monthly_rent}`
      : ''
    const changeText = `신규${r.new_count ?? 0}/인하${r.cut_count ?? 0}/소멸${r.removed_count ?? 0}/급매${r.bargain_count ?? 0}`
    const cols = [
      r.id ?? '',
      r.complex_name ?? '',
      r.median_asking ?? '',
      r.jeonse_median ?? '',
      r.gap_manwon ?? '',
      r.jeonse_ratio_pct ?? '',
      monthlyText,
      r.monthly_yield_pct ?? '',
      r.tx_median_3m ?? '',
      r.ask_gap_pct ?? '',
      changeText,
      r.as_of ?? '',
    ]
    lines.push(cols.map(escapeCsvCell).join(','))
  }

  return '\uFEFF' + lines.join('\r\n')
}
