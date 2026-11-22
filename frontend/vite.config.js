import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    // Autorise les domaines des tunnels gratuits (accès public de démonstration).
    allowedHosts: [
      ".pinggy.net",
      ".pinggy-free.link",
      ".lhr.life",
      ".localhost.run",
      ".ngrok-free.app",
      ".ngrok-free.dev",
      ".ngrok.app",
      ".ngrok.dev",
      ".trycloudflare.com",
      ".ts.net",
    ],
    proxy: {
      '/api': {
        target: process.env.VITE_API_PROXY || 'http://localhost:8080',
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 3000,
  },
})
