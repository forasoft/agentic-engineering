// @ts-check
const { defineConfig, devices } = require('@playwright/test');

const PORT = 4101;

module.exports = defineConfig({
  testDir: './tests',
  // Multi-party WebRTC tests open up to 5 browser contexts each; keep CPU contention low.
  workers: 2,
  fullyParallel: true,
  timeout: 90_000,
  expect: { timeout: 10_000 },
  retries: 0, // a flaky test must be fixed, not retried
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    // Real getUserMedia with Chromium's synthetic camera/microphone; permissions granted per context.
    permissions: ['camera', 'microphone'],
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        // channel 'chromium' = full Chromium in new headless mode. Unlike the default headless shell it
        // honours per-context camera/microphone permissions, so AC-03 can deny real permissions.
        channel: 'chromium',
        launchOptions: {
          args: [
            '--use-fake-device-for-media-stream',
          ],
        },
      },
    },
  ],
  webServer: {
    command: 'node server.js',
    env: { PORT: String(PORT) },
    url: `http://localhost:${PORT}/`,
    // Always test this build: fail loudly if something else already holds the port.
    reuseExistingServer: false,
    timeout: 15_000,
  },
});
