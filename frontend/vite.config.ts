
import { configDefaults, defineConfig } from 'vitest/config'
import { loadEnv } from 'vite'

import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  const apiTarget =
    env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:8000'

  return {
    plugins: [react(), tailwindcss()],

    server: {
      host: '127.0.0.1',
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: true,
        },
      },
    },

    test: {
      environment: 'jsdom',
      // The e2e folder holds Playwright tests, which Vitest cannot run.
      exclude: [...configDefaults.exclude, 'e2e/**'],
    },
  }
})
