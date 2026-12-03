import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

// 앱 화면에서 실행·불러올 수 있는 것을 앱 파일로만 제한 (한 겹 더 막기)
// - 화면은 file:// 로 열리므로 'self' 와 file: 를 함께 허용
// - 인라인 style 속성은 React 가 씀 → 'unsafe-inline' 은 style 에만
// - 개발 서버(npm run dev)는 인라인 스크립트·웹소켓을 쓰므로 빌드에만 넣음
const CONTENT_SECURITY_POLICY = [
  "default-src 'none'",
  "script-src 'self' file:",
  "style-src 'self' file: 'unsafe-inline'",
  "img-src 'self' file: data:",
  "font-src 'self' file: data:",
  "connect-src 'none'",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join('; ')

function contentSecurityPolicy(): Plugin {
  return {
    name: 'time-manager-csp',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace(
        '<meta charset="UTF-8" />',
        `<meta charset="UTF-8" />\n    <meta http-equiv="Content-Security-Policy" content="${CONTENT_SECURITY_POLICY}" />`,
      )
    },
  }
}

export default defineConfig({
  base: './',
  plugins: [react(), contentSecurityPolicy()],
  build: {
    outDir: 'dist',
  },
})
