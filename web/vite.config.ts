import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In dev, forward API calls to FastAPI. In production FastAPI serves this build.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
    },
  },
})
