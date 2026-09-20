import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // The backend binds explicitly to IPv4 loopback. Avoid localhost
      // resolving to ::1 on systems where the proxy then cannot connect.
      '/api': 'http://127.0.0.1:8080',
      '/generate': 'http://127.0.0.1:8080',
      '/artifacts': 'http://127.0.0.1:8080'
    }
  }
})
