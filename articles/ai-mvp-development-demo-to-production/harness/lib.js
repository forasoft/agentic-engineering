// Shared helpers for the production-readiness checks of the AI-built video call prototype.
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');

const PROTO = process.env.PROTO || path.resolve(__dirname, '../prototype');
const BASE_FLAGS = ['--no-proxy-server', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function startServer(port = 3000) {
  const p = spawn('node', ['server.js'], { cwd: PROTO, env: { ...process.env, PORT: String(port) }, stdio: ['ignore', 'pipe', 'pipe'] });
  p.stderr.on('data', (d) => process.stderr.write('[server] ' + d));
  return new Promise((res) => p.stdout.once('data', () => res(p)));
}

// Wrap RTCPeerConnection so the harness can read stats from every connection the app creates.
const HOOK = () => {
  window.__pcs = [];
  const Orig = window.RTCPeerConnection;
  window.RTCPeerConnection = function (...a) { const pc = new Orig(...a); window.__pcs.push(pc); return pc; };
  window.RTCPeerConnection.prototype = Orig.prototype;
};

async function launch(extraFlags = []) {
  return chromium.launch({ args: [...BASE_FLAGS, ...extraFlags] });
}

async function join(browser, url, room, name) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await page.addInitScript(HOOK);
  await page.goto(url);
  await page.fill('#room', room);
  await page.fill('#name', name);
  await page.click('#join');
  return page;
}

// Number of remote <video> tiles that are actually rendering frames.
const playingRemote = (page) => page.evaluate(() =>
  [...document.querySelectorAll('.tile:not(.me) video')].filter((v) => v.videoWidth > 0 && v.readyState >= 2).length);

const errText = (page) => page.evaluate(() => document.getElementById('err')?.textContent || '');

async function outboundKbps(page, ms = 5000) {
  const total = () => page.evaluate(async () => {
    let bytes = 0;
    for (const pc of window.__pcs) {
      if (pc.connectionState === 'closed') continue;
      const s = await pc.getStats();
      s.forEach((r) => { if (r.type === 'outbound-rtp') bytes += r.bytesSent; });
    }
    return bytes;
  });
  const a = await total(); await sleep(ms); const b = await total();
  return Math.round(((b - a) * 8) / ms); // kbit/s
}

const pcStates = (page) => page.evaluate(() => window.__pcs.map((pc) => pc.connectionState));

module.exports = { sleep, startServer, launch, join, playingRemote, errText, outboundKbps, pcStates, PROTO };
