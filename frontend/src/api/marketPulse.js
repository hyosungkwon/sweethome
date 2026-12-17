/**
 * 「서울 선행 · 기흥구 거래절벽 · 전세 하방 · 관망 신호」 스냅샷 로더 (v1.27.0).
 *
 * 07:00 스냅샷(`update_snapshot.py` → `export_static()`)이 만드는 `market_pulse.json` 만 읽는다.
 * NAS 07:20 텔레그램 브리핑도 같은 파일을 읽으므로 웹과 브리핑의 판단이 같다.
 * 파일이 없거나(첫 배포 전) 깨졌으면 카드가 스스로 사라지도록 예외를 그대로 던진다.
 */

const cache = new Map()

function dataUrl(file) {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
  return `${base}/data/${file}`
}

export async function getMarketPulse() {
  const file = 'market_pulse.json'
  if (cache.has(file)) return cache.get(file)
  const promise = fetch(dataUrl(file))
    .then(res => {
      if (!res.ok) throw new Error(`시장 신호 스냅샷 로드 실패: ${file}`)
      return res.json()
    })
    .then(data => {
      if (!data || !data.signals || !data.verdict) {
        throw new Error('시장 신호 스냅샷 형식이 올바르지 않습니다')
      }
      return data
    })
    .catch(err => {
      cache.delete(file)
      throw err
    })
  cache.set(file, promise)
  return promise
}
