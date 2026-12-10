import fs from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 서비스워커 캐시 버스팅 — 빌드마다 dist/sw.js 의 __SW_BUILD__ 를 새 식별자로 치환한다.
// public/sw.js 는 그대로 복사되므로 산출물에서 바꾸고, 캐시 이름이 바뀌면 배포 직후
// activate 단계에서 옛 캐시가 지워져 구버전 JS 가 남지 않는다(GitHub Pages 는 sw.js 를
// cache-control max-age=600 으로 내려 주므로, 파일 내용이 바뀌어야 브라우저가 갱신한다).
function stampServiceWorker() {
  return {
    name: 'stamp-service-worker',
    apply: 'build',
    closeBundle() {
      const distDir = process.env.VITE_DIST_DIR
        ? path.resolve(process.env.VITE_DIST_DIR)
        : path.resolve(process.cwd(), 'dist')
      const file = path.join(distDir, 'sw.js')
      if (!fs.existsSync(file)) return
      const buildId =
        (process.env.GITHUB_SHA || '').slice(0, 7) ||
        new Date().toISOString().replace(/[-:TZ.]/g, '').slice(0, 14)
      const source = fs.readFileSync(file, 'utf8')
      const stamped = source.split('__SW_BUILD__').join(buildId)
      if (stamped === source) {
        console.warn('[stamp-service-worker] sw.js 에 빌드 식별자 자리가 없어 캐시 버전을 바꾸지 못했습니다.')
      }
      fs.writeFileSync(file, stamped, 'utf8')
    },
  }
}

export default defineConfig({
  base: process.env.GITHUB_PAGES === 'true' ? '/sweethome/' : '/',
  plugins: [react(), stampServiceWorker()],
  server: {
    port: 5173,
  },
})
