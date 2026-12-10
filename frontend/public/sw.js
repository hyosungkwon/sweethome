// SweetHome lightweight PWA service worker (network-first so snapshots stay fresh)
//
// 캐시 이름에는 빌드 식별자가 들어간다. `frontend/vite.config.js` 의 stamp-service-worker
// 플러그인이 빌드 산출물(dist/sw.js)의 __SW_BUILD__ 를 커밋 해시(없으면 빌드 시각)로
// 치환하므로, 배포마다 activate 단계에서 옛 캐시가 지워지고 새 JS 가 내려온다.
// (치환되지 않은 개발 빌드는 v1 로 동작한다.)
const SW_BUILD = '__SW_BUILD__'
const CACHE_NAME = `sweethome-cache-${SW_BUILD === '__SW_BUILD__' ? 'v1' : SW_BUILD}`

self.addEventListener('install', (event) => {
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  )
})

self.addEventListener('fetch', (event) => {
  const req = event.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)
  if (url.origin !== self.location.origin) return
  // sw.js 자체는 캐시에 넣지 않는다 — 새 배포를 확인하는 통로이기 때문.
  if (url.pathname.endsWith('/sw.js')) return

  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res && res.status === 200) {
          const copy = res.clone()
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {})
        }
        return res
      })
      .catch(() => caches.match(req))
  )
})
