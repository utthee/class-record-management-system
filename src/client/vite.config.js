import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import app from './src/lib/app.json' with { type: 'json' }

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), { name: 'app-name', transformIndexHtml: (html) => html.replace('%APP_NAME%', app.name) }],
  build: {
    outDir: 'dist'
  },
  server: {
    // Send API calls to Flask while using "npm run dev"
    proxy: {
      '/api': 'http://127.0.0.1:5000'
    }
  },
})
