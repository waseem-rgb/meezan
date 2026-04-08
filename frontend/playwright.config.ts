import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  use: {
    baseURL: 'http://127.0.0.1:3010',
    headless: true,
  },
  webServer: {
    command: 'npm run dev -- --port 3010',
    url: 'http://127.0.0.1:3010',
    reuseExistingServer: true,
    timeout: 120_000,
  },
})
