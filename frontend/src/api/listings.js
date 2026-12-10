/**
 * 등록 매물(호가) 스냅샷 로더 (작업 5).
 *
 * 정적(GitHub Pages)·서버 모드 모두 `public/data` 의 JSON만 읽는다(백엔드 API 신설 없음 — 07:00 스냅샷이 유일한 소스).
 * - 대시보드: listings_index.json (단지별 요약, 작게)
 * - 단지 상세: list_<lawd>.json (단지별 매물 배열) — 대시보드에서 무거운 파일을 로드하지 않는다.
 *
 * 수집이 실패했으면 `available: false` 가 오고, UI는 추정 문구 없이 "매물 정보 없음"을 띄운다.
 */

const cache = new Map()

function dataUrl(file) {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
  return `${base}/data/${file}`
}

async function fetchJson(file) {
  if (cache.has(file)) return cache.get(file)
  const promise = fetch(dataUrl(file))
    .then(res => {
      if (!res.ok) throw new Error(`매물 스냅샷 로드 실패: ${file}`)
      return res.json()
    })
    .catch(err => {
      cache.delete(file)
      throw err
    })
  cache.set(file, promise)
  return promise
}

/** 대시보드·관심단지 배지용 — 단지별 {count,new_count,cut_count,bargain_count,...}만 담긴 작은 파일. */
export async function getListingsIndex() {
  try {
    const data = await fetchJson('listings_index.json')
    if (!data || data.available !== true) {
      return { available: false, reason: data?.reason || null, complexes: {} }
    }
    return data
  } catch {
    return { available: false, reason: '매물 스냅샷 없음', complexes: {} }
  }
}

/** 대시보드 호가 변동 이력·전세가율 14일 스파크라인용 — listings_history.json (최대 60일). */
export async function getListingsHistory() {
  try {
    const data = await fetchJson('listings_history.json')
    if (!data || !Array.isArray(data.days)) {
      return { schema: 1, days: [], summary: { latest: null, days: 0 } }
    }
    return data
  } catch {
    return { schema: 1, days: [], summary: { latest: null, days: 0 } }
  }
}

/** 단지 상세용 — listings_index.json의 listings_file(list_<lawd>.json 또는 list_<lawd>_b.json)에서 해당 단지 매매 블록 로드. */
export async function getComplexListings(complexId, lawdCd) {
  const cid = String(complexId)
  const lawd = String(lawdCd || '').slice(0, 5) || '41463'
  try {
    let targetFile = `list_${lawd}.json`
    const idx = await getListingsIndex()
    const idxEntry = idx?.complexes?.[cid]
    if (idxEntry?.listings_file) {
      targetFile = idxEntry.listings_file
    }
    const data = await fetchJson(targetFile)
    const block = data?.complexes?.[cid]
    if (!data || data.available !== true || !block) {
      return { available: false, reason: data?.reason || null, block: null }
    }
    return {
      available: true,
      block,
      source: data.source || block.source || null,
      generated_at: data.generated_at || null,
    }
  } catch {
    return { available: false, reason: '매물 스냅샷 없음', block: null }
  }
}

/** 단지 상세 전월세 호가용 — list_<lawd>_rent.json 의 해당 단지 블록 + listings_index 요약. */
export async function getComplexRentListings(complexId, lawdCd) {
  const cid = String(complexId)
  const lawd = String(lawdCd || '').slice(0, 5) || '41463'
  try {
    const idx = await getListingsIndex()
    const idxEntry = idx?.complexes?.[cid] || null
    const targetFile = idxEntry?.rent_listings_file || `list_${lawd}_rent.json`
    const data = await fetchJson(targetFile)
    const block = data?.complexes?.[cid]
    if (!data || data.available !== true || !block) {
      return { available: false, reason: data?.reason || null, block: null, indexEntry: idxEntry }
    }
    return {
      available: true,
      block,
      indexEntry: idxEntry,
      source: data.source || block.source || null,
      generated_at: data.generated_at || null,
      as_of: data.as_of || block.as_of || null,
    }
  } catch {
    return { available: false, reason: '전월세 호가 스냅샷 없음', block: null, indexEntry: null }
  }
}

/**
 * 호가 출처 라벨(P1). `previous`(이전 수집분)는 collected_at이 비어 있어
 * 언제 자료인지 알 수 없었다 → 기준일(ref_date/as_of)을 붙여 "이전 수집분 · 2026-12-08 기준"으로 표기한다.
 */
export function listingSourceLabel(source, { collectedAt = null, refDate = null } = {}) {
  const base = LISTING_SOURCE_LABEL[source] || '등록 매물'
  if (collectedAt) return base
  const ref = String(refDate || '').slice(0, 10)
  return ref ? `${base} · ${ref} 기준` : base
}

export const LISTING_SOURCE_LABEL = {
  naver_land: '네이버 부동산 매물',
  naver_land_browser: '네이버 부동산 매물 (PC 브라우저)',
  manual_file: '수동 정리 매물',
  hogangnono: '호갱노노 매물',
  previous: '이전 수집분',
}
