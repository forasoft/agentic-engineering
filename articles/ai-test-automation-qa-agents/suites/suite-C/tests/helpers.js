// Shared helpers for the MeetLite e2e suite.
const { expect } = require('@playwright/test');

/** Unique, spec-valid room code (abc-defg-hij) so parallel tests never share a room. */
function randomRoom() {
  const l = n => Array.from({ length: n }, () => String.fromCharCode(97 + Math.floor(Math.random() * 26))).join('');
  return `${l(3)}-${l(4)}-${l(3)}`;
}

/**
 * Init script: records every MediaStreamTrack obtained via getUserMedia and every
 * RTCPeerConnection, without touching app code. Lets tests observe "camera left
 * running" and media actually flowing over the wire.
 */
function instrument() {
  window.__tracks = [];
  window.__pcs = [];
  const md = navigator.mediaDevices;
  if (md && md.getUserMedia) {
    const orig = md.getUserMedia.bind(md);
    md.getUserMedia = async c => {
      const s = await orig(c);
      window.__tracks.push(...s.getTracks());
      return s;
    };
  }
  const Orig = window.RTCPeerConnection;
  window.RTCPeerConnection = function (...a) {
    const pc = new Orig(...a);
    window.__pcs.push(pc);
    return pc;
  };
  window.RTCPeerConnection.prototype = Orig.prototype;
}

/** New isolated participant (own context = own "device"). */
async function newParticipant(browser, { permissions = ['camera', 'microphone'] } = {}) {
  const context = await browser.newContext({ permissions });
  await context.addInitScript(instrument);
  const page = await context.newPage();
  return { context, page };
}

function ui(page) {
  return {
    name: page.locator('#name'),
    room: page.locator('#room'),
    join: page.getByRole('button', { name: 'Join call' }),
    lobby: page.locator('#lobby'),
    call: page.locator('#call'),
    roomError: page.getByText('Invalid room code'),
    mediaError: page.getByText('Camera or microphone is blocked'),
    fullError: page.getByText('Room is full'),
    notice: page.locator('#notice'),
    timer: page.locator('#timer'),
    count: page.locator('#count'),
    localTile: page.locator('[data-testid="local-tile"]'),
    remoteTiles: page.locator('[data-testid="remote-tile"]'),
    remoteTile: name => page.locator('[data-testid="remote-tile"]').filter({ has: page.locator('.label', { hasText: new RegExp(`^${escapeRe(name)}$`) }) }),
    mic: page.locator('#mic'),
    cam: page.locator('#cam'),
    leave: page.getByRole('button', { name: 'Leave' }),
    chatInput: page.locator('#chat-input'),
    send: page.getByRole('button', { name: 'Send' }),
    messages: page.locator('#messages li'),
    chatError: page.getByText('Message too long'),
    toast: page.locator('#toast'),
  };
}

function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

async function fillLobby(page, name, room) {
  const u = ui(page);
  await u.name.fill(name);
  await u.room.fill(room);
}

/** Open the app, fill the lobby and join; waits until the call screen is visible. */
async function joinCall(page, name, room) {
  const u = ui(page);
  await page.goto('/');
  await fillLobby(page, name, room);
  await u.join.click();
  await expect(u.call).toBeVisible();
  await expect(u.localTile).toBeVisible();
  return u;
}

/** True once the <video> is rendering frames: has dimensions and its clock advances. */
async function expectVideoPlaying(video, timeout = 10_000) {
  await expect.poll(async () => video.evaluate(v => v.readyState >= 2 && v.videoWidth > 0 && !v.paused), { timeout }).toBe(true);
  const t0 = await video.evaluate(v => v.currentTime);
  await expect.poll(() => video.evaluate(v => v.currentTime), { timeout }).toBeGreaterThan(t0);
}

/** Mean luminance (0-255) of the current frame of a <video>. */
async function frameBrightness(video) {
  return video.evaluate(v => {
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

/** Sum over all peer connections of inbound audio energy received so far. */
async function inboundAudioEnergy(page) {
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

/** Audio energy received during a window of `ms` milliseconds. */
async function audioEnergyOver(page, ms = 2500) {
  const a = await inboundAudioEnergy(page);
  await page.waitForTimeout(ms);
  const b = await inboundAudioEnergy(page);
  return b - a;
}

/** States of all getUserMedia tracks this page ever obtained. */
function trackStates(page) {
  return page.evaluate(() => window.__tracks.map(t => ({ kind: t.kind, readyState: t.readyState, enabled: t.enabled })));
}

module.exports = {
  randomRoom, newParticipant, ui, fillLobby, joinCall, expectVideoPlaying,
  frameBrightness, audioEnergyOver, trackStates,
};
