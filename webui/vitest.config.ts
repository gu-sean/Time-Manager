// 화면 로직 테스트 (npm test). 앱 빌드 설정(vite.config.ts)과 분리: 빌드 전용 CSP 플러그인과 섞지 않음
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    clearMocks: true,
    // UTC 보다 늦은 시간대에서 실행: 날짜를 UTC 로 잘못 읽으면 하루 밀리는 실수가 드러남
    // (한국 시간에서는 같은 날로 보여 테스트가 놓침)
    env: { TZ: 'America/New_York' },
  },
})
