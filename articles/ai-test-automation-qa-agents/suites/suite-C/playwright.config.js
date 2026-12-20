// @ts-check
const { defineConfig, devices } = require('@playwright/test');

const PORT = 4301;

module.exports = defineConfig({
  testDir: './tests',
  // Multi-party WebRTC tests are CPU heavy (up to 5 browser contexts, each encoding
  // and decoding fake camera/mic streams). On the shared 2-core CI box two workers
  // starved each other (joins taking >30 s), so tests run serially.
  workers: 1,
  fullyParallel: true,
  timeout: 120_000,
  expect: { timeout: 15_000 },
  retries: 0, // flakiness must be fixed, not hidden
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: 'retain-on-failure',
    // Permissions are NOT granted by default: each test decides (see tests/helpers.js),
    // so that AC-03 can exercise the "blocked" path.
    launchOptions: {
      args: [
        // Synthetic camera (moving test pattern) + microphone (periodic beep).
        '--use-fake-device-for-media-stream=fps=10',
      ],
    },
  },
  projects: [{
    name: 'chromium',
    // channel 'chromium' = full Chromium in new headless mode. Unlike the default
    // chromium-headless-shell, it honours per-context camera/microphone permissions
    // (headless-shell returns NotSupportedError without --use-fake-ui-for-media-stream,
    // and that flag auto-accepts everything, making AC-03 untestable).
    use: { ...devices['Desktop Chrome'], channel: 'chromium' },
  }],
  webServer: {
    command: `node server.js`,
    env: { PORT: String(PORT) },
    url: `http://localhost:${PORT}/`,
    // Never attach to some other process that happens to listen on 4301.
    reuseExistingServer: false,
    timeout: 15_000,
  },
});
