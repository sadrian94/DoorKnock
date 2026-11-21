import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), {
    name: 'doorknock-appearance-bootstrap',
    transformIndexHtml: {
      order: 'pre',
      handler(html) {
        // Keep preferences and the current UI together: the SPA entry is not cached.
        const source = readFileSync(new URL('./src/appearance-init.js', import.meta.url), 'utf8')
        return html.replace('<!-- doorknock-appearance-bootstrap -->', () => `<script>${source}</script>`)
      },
    },
  }],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      }
    }
  }
})
