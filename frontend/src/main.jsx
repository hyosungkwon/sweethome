import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'

if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
    const hadController = !!navigator.serviceWorker.controller
    // updateViaCache:'none' — sw.js 자체를 HTTP 캐시에 가두지 않고 매번 새로 확인한다.
    // (GitHub Pages 는 max-age=600 이라 이 옵션이 없으면 배포 후 최대 10분간 옛 화면이 보인다.)
    navigator.serviceWorker
      .register(`${base}/sw.js`, { updateViaCache: 'none' })
      .then(() => {
        // 새 배포로 서비스워커가 교체되면 한 번만 새로고침해 최신 JS·자산을 받는다.
        // (첫 방문 설치는 새로고침하지 않는다 — 비교할 이전 화면이 없다.)
        if (!hadController) return
        let reloading = false
        navigator.serviceWorker.addEventListener('controllerchange', () => {
          if (reloading) return
          reloading = true
          window.location.reload()
        })
      })
      .catch(() => {})
  })
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
