// Shared helpers and fixtures for the MeetLite E2E suite.
const base = require('@playwright/test');
const { expect } = base;

/** A fresh room code matching abc-defg-hij, unique per test so parallel tests never share a room. */
function roomCode() {
  const letters = n => Array.from({ length: n }, () => String.fromCharCode(97 + Math.floor(Math.random() * 26))).join('');
  return `${letters(3)}-${letters(4)}-${letters(3)}`;
}

/**
 * Test-only instrumentation, injected before any app script runs. It does not change app behaviour:
 * it only keeps references to the MediaStreams returned by getUserMedia and to every RTCPeerConnection,
 * so tests can check "camera is not left running" and read WebRTC stats.
 */
function instrument() {
  window.__streams = [];
  window.__pcs = [];
  const md = navigator.mediaDevices;
  if (md && md.getUserMedia) {
    const orig = md.getUserMedia.bind(md);
    md.getUserMedia = async c => { const s = await orig(c); window.__streams.push(s); return s; };
  }
  const Orig = window.RTCPeerConnection;
  window.RTCPeerConnection = function (...args) { const pc = new Orig(...args); window.__pcs.push(pc); return pc; };
  window.RTCPeerConnection.prototype = Orig.prototype;

  // In-page timing (wall clock, comparable across pages on one machine), unaffected by test-runner latency:
  // when Join was clicked, and when each remote tile's <video> rendered its first frame.
  window.__joinClickedAt = null;
  window.__firstRemoteFrameAt = {}; // label text -> Date.now()
  document.addEventListener('click', e => { if (e.target && e.target.id === 'join') window.__joinClickedAt = Date.now(); }, true);
  new MutationObserver(() => {
    for (const v of document.querySelectorAll('.tile[data-testid="remote-tile"] video:not([data-timed])')) {
      v.dataset.timed = '1';
      const label = v.parentElement.querySelector('.label');
      v.requestVideoFrameCallback(() => { window.__firstRemoteFrameAt[label ? label.textContent : '?'] = Date.now(); });
    }
  }).observe(document, { childList: true, subtree: true });
}

/** Opens a new isolated browser context (= one participant) with camera+mic granted. */
async function newParticipant(browser, { permissions = ['camera', 'microphone'] } = {}) {
  const context = await browser.newContext({ permissions });
  const page = await context.newPage();
  await page.addInitScript(instrument);
  return { context, page };
}

const lobby = page => ({
  name: page.locator('#name'),
  room: page.locator('#room'),
  join: page.getByRole('button', { name: 'Join call' }),
});

async function fillLobby(page, name, room) {
  const l = lobby(page);
  await l.name.fill(name);
  await l.room.fill(room);
  return l;
}

/** Goes to the lobby, joins `room` as `name` and waits until the call view is shown. */
async function joinCall(page, name, room) {
  await page.goto('/');
  const l = await fillLobby(page, name, room);
  await expect(l.join).toBeEnabled();
  await l.join.click();
  await expect(page.locator('#call')).toBeVisible();
  await expect(localTile(page)).toBeVisible();
}

const localTile = page => page.locator('#tiles .tile[data-testid="local-tile"]');
const remoteTiles = page => page.locator('#tiles .tile[data-testid="remote-tile"]');
const remoteTile = (page, name) => remoteTiles(page).filter({ has: page.locator('.label', { hasText: new RegExp(`^${escapeRe(name)}$`) }) });
const participantCount = page => page.locator('#count');

function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

/**
 * Waits until the <video> inside `tile` is actually rendering frames: has dimensions, is not paused
 * and its playback position advances.
 */
async function expectVideoPlaying(tile, timeout = 10_000) {
  const video = tile.locator('video');
  await expect.poll(async () => video.evaluate(v => v.readyState >= 2 && v.videoWidth > 0 && !v.paused), { timeout }).toBe(true);
  const t0 = await video.evaluate(v => v.currentTime);
  await expect.poll(async () => video.evaluate(v => v.currentTime), { timeout }).toBeGreaterThan(t0);
}

/** Average luma (0..255) of the current frame of the <video> inside `tile`. */
async function videoBrightness(tile) {
  return tile.locator('video').evaluate(v => {
    const c = document.createElement('canvas');
    c.width = 64; c.height = 48;
    const ctx = c.getContext('2d');
    ctx.drawImage(v, 0, 0, c.width, c.height);
    const d = ctx.getImageData(0, 0, c.width, c.height).data;
    let sum = 0;
    for (let i = 0; i < d.length; i += 4) sum += 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    return sum / (d.length / 4);
  });
}

/** Sum of inbound-rtp totalAudioEnergy over all peer connections on `page` (audio received from others). */
async function receivedAudioEnergy(page) {
  return page.evaluate(async () => {
    let total = 0;
    for (const pc of window.__pcs) {
      if (pc.connectionState === 'closed') continue;
      const stats = await pc.getStats();
      stats.forEach(r => { if (r.type === 'inbound-rtp' && r.kind === 'audio') total += r.totalAudioEnergy || 0; });
    }
    return total;
  });
}

/** Sum of inbound-rtp audio packetsReceived over all peer connections on `page`. */
async function receivedAudioPackets(page) {
  return page.evaluate(async () => {
    let total = 0;
    for (const pc of window.__pcs) {
      if (pc.connectionState === 'closed') continue;
      (await pc.getStats()).forEach(r => { if (r.type === 'inbound-rtp' && r.kind === 'audio') total += r.packetsReceived || 0; });
    }
    return total;
  });
}

/** Audio energy received on `page` during `ms` milliseconds. */
async function audioEnergyDuring(page, ms) {
  const a = await receivedAudioEnergy(page);
  await page.waitForTimeout(ms);
  const b = await receivedAudioEnergy(page);
  return b - a;
}

/** True if every track of every stream obtained via getUserMedia on this page has ended. */
async function allCaptureTracksEnded(page) {
  return page.evaluate(() => window.__streams.flatMap(s => s.getTracks()).every(t => t.readyState === 'ended'));
}
async function captureTrackCount(page) {
  return page.evaluate(() => window.__streams.flatMap(s => s.getTracks()).length);
}

/**
 * `people` fixture: each participant gets its own browser context (separate camera, separate session).
 * All contexts are closed after the test, which also disconnects them from the signalling server.
 */
const test = base.test.extend({
  people: async ({ browser }, use) => {
    const contexts = [];
    const api = {
      async add(opts) {
        const p = await newParticipant(browser, opts);
        contexts.push(p.context);
        return p.page;
      },
      /** Opens a participant and joins `room` as `name`. */
      async join(name, room, opts) {
        const page = await api.add(opts);
        await joinCall(page, name, room);
        return page;
      },
    };
    await use(api);
    await Promise.all(contexts.map(c => c.close()));
  },
});

module.exports = {
  test, expect, roomCode, newParticipant, lobby, fillLobby, joinCall, localTile, remoteTiles, remoteTile, participantCount,
  expectVideoPlaying, videoBrightness, receivedAudioEnergy, receivedAudioPackets, audioEnergyDuring, allCaptureTracksEnded, captureTrackCount,
};
