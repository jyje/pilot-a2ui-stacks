import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  use: { baseURL: 'http://127.0.0.1:5183', headless: true },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 1000 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 } } },
  ],
  webServer: [
    { command: 'cd ../src && uv run python server.py', url: 'http://127.0.0.1:8008/api/scenarios/welcome', reuseExistingServer: true },
    { command: 'npm run dev -- --port 5183', url: 'http://127.0.0.1:5183', reuseExistingServer: true },
  ],
});
