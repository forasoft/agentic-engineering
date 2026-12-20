// Minimal Playwright config for WebRTC tests with fake camera and microphone (checked 2026-12-20).
const { defineConfig, devices } = require('@playwright/test');
module.exports = defineConfig({
  testDir: './tests',
  workers: 1,                 // each participant encodes video; parallel calls starve small CI boxes
  retries: 0,                 // fix flaky tests, don't hide them
  use: { baseURL: 'http://localhost:3000' },
  projects: [{
    name: 'chromium',
    use: {
      ...devices['Desktop Chrome'],
      channel: 'chromium',    // full Chromium, new headless: honours per-context camera/mic permissions
      launchOptions: { args: ['--use-fake-device-for-media-stream'] }, // synthetic camera + beeping mic
    },
  }],
  webServer: { command: 'node server.js', url: 'http://localhost:3000/', reuseExistingServer: false },
});
