import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    port: 5173,
    // 캡처 스크립트 · 빌드 결과는 지켜보지 않는다 (Chrome 이 잠근 파일을 감시하다 꺼지는 것 방지)
    watch: { ignored: ['**/.capture-profile/**', '**/dist/**'] },
    // 개발 중 /api 요청은 FastAPI(8000)로 넘긴다
    proxy: { '/api': { target: 'http://localhost:8000', changeOrigin: true } },
  },
})
