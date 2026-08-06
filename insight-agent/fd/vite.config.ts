import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {outDir: '../app/static/dist', emptyOutDir: true},
  server: {
    proxy: {
      '/api': {target: 'http://localhost:7300', ws: true},
      '/health': {target: 'http://localhost:7300'},
    },
  },
})
