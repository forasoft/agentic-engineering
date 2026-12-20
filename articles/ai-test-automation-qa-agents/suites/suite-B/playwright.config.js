// @ts-check
const { defineConfig, devices } = require('@playwright/test');

const { ensureFakeCamera } = require('./tests/fixtures/make-fake-camera');

const PORT = 4201;
const FAKE_CAMERA = ensureFakeCamera();

module.exports = defineConfig({
  testDir: './tests',
  // WebRTC calls with several browser contexts are CPU heavy and the runner box has 2 shared
  // cores; one worker gave the only consistently green runs (see NOTES.md).
  workers: 1,
  fullyParallel: true,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: 'retain-on-failure',
    // Camera/mic permission is granted per test context (see tests/helpers.js),
    // so that AC-03 can create contexts where it is *not* granted.
    launchOptions: {
      // Fake camera = small generated clip (see tests/fixtures/make-fake-camera.js); fake mic =
      // Chromium's built-in periodic beep.
      // Deliberately NOT using --use-fake-ui-for-media-stream: it would auto-accept every
      // permission prompt and make the "blocked" scenario (AC-03) impossible.
      args: ['--use-fake-device-for-media-stream', `--use-file-for-fake-video-capture=${FAKE_CAMERA}`],
    },
  },
  projects: [
    {
      name: 'chromium',
      // channel 'chromium' = full Chromium in new headless mode. The default headless shell
      // rejects every getUserMedia call with NotSupportedError, even with permissions granted.
      use: { ...devices['Desktop Chrome'], channel: 'chromium' },
    },
  ],
  webServer: {
    command: 'node server.js',
    env: { PORT: String(PORT) },
    url: `http://localhost:${PORT}/`,
    reuseExistingServer: false,
    timeout: 15_000,
  },
});
