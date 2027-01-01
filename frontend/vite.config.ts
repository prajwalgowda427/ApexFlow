import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Compose service hostnames (Playwright container -> frontend:5173) plus
    // localhost. IP addresses are always allowed by Vite, so LAN testing works.
    allowedHosts: ['frontend', 'localhost', '127.0.0.1'],
    // The design tokens live in ../theme (mounted at /theme inside Docker).
    fs: {
      allow: [path.resolve(__dirname, '..')],
    },
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
})
