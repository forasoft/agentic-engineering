// Shared helpers for the MeetLite e2e suite.
const { expect } = require('@playwright/test');

const MEDIA = ['camera', 'microphone'];

/** Unique, valid room code (abc-defg-hij shape) so parallel tests never share a room. */
function roomCode() {
  const letters = n => Array.from({ length: n }, () => String.fromCharCode(97 + Math.floor(Math.random() * 26))).join('');
  return `${letters(3)}-${letters(4)}-${letters(3)}`;
}

/**
 * Opens a fresh browser context (= a separate person) on the lobby.
 * Every getUserMedia stream the app obtains is recorded in window.__testStreams so tests can
 * check that camera/mic tracks were really released (AC-08, AC-09). This only observes; it does
 * not change app behaviour.
 */
async function openUser(browser, { permissions = MEDIA, path = '/' } = {}) {
  const baseURL = require('@playwright/test').test.info().project.use.baseURL;
  const context = await browser.newContext({ baseURL, permissions });
  await context.addInitScript(() => {
    window.__testStreams = [];
    const md = navigator.mediaDevices;
    if (!md) return;
    const orig = md.getUserMedia.bind(md);
    md.getUserMedia = async constraints => {
      const s = await orig(constraints);
      window.__testStreams.push(s);
      return s;
    };
  });
  const page = await context.newPage();
  await page.goto(path);
  return { context, page };
}

function lobby(page) {
  return {
    name: page.getByLabel('Your name'),
    room: page.getByLabel('Room code'),
    join: page.getByRole('button', { name: 'Join call' }),
  };
}

async function fillLobby(page, name, room) {
  const l = lobby(page);
  await l.name.fill(name);
  await l.room.fill(room);
  return l;
}

/** Fills the lobby, clicks Join and waits until the call screen is shown. */
async function join(page, name, room) {
  const l = await fillLobby(page, name, room);
  await expect(l.join).toBeEnabled();
  await l.join.click();
  // getUserMedia + SSE welcome can be slow on a loaded box; give it more than the default 10 s.
  await expect(page.locator('#call')).toBeVisible({ timeout: 20_000 });
  await expect(page.locator('#lobby')).toBeHidden();
}

/** Convenience: open a context and join `room` as `name`. */
async function joinedUser(browser, name, room, opts) {
  const u = await openUser(browser, opts);
  await join(u.page, name, room);
  return u;
}

const localTile = page => page.getByTestId('local-tile');
const remoteTile = (page, name) =>
  page.getByTestId('remote-tile').filter({ has: page.locator('.label', { hasText: new RegExp(`^${name}$`) }) });

/** Asserts a <video> element is playing real, changing frames (not black, time advancing). */
async function expectLiveVideo(video, timeout = 10_000) {
  await expect
    .poll(() => video.evaluate(v => v.readyState >= 2 && v.videoWidth > 0 && !v.paused), { timeout })
    .toBe(true);
  const t0 = await video.evaluate(v => v.currentTime);
  await expect.poll(() => video.evaluate(v => v.currentTime), { timeout: 5_000 }).toBeGreaterThan(t0);
  await expect.poll(() => meanLuma(video), { timeout: 5_000 }).toBeGreaterThan(20);
}

/** Mean brightness (0-255) of the current video frame. The fake camera clip averages ~110; a disabled track sends black (0). */
function meanLuma(video) {
  return video.evaluate(v => {
    if (!v.videoWidth) return -1;
    const c = document.createElement('canvas');
    c.width = 64; c.height = 48;
    const g = c.getContext('2d');
    g.drawImage(v, 0, 0, 64, 48);
    const d = g.getImageData(0, 0, 64, 48).data;
    let s = 0;
    for (let i = 0; i < d.length; i += 4) s += 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    return s / (d.length / 4);
  });
}

/** The app's internal peer id of a page (needed to look up WebRTC stats for that peer). */
const peerIdOf = page => page.evaluate(() => state.peer);

/**
 * Total audio energy received by `page` from peer `fromId` (WebRTC inbound-rtp stats).
 * Chromium's fake microphone emits a periodic beep, so this grows while the peer's mic is live
 * and stays flat while the peer is muted.
 */
function receivedAudioEnergy(page, fromId) {
  return page.evaluate(async id => {
    const pc = state.pcs.get(id);
    if (!pc) return null;
    let e = null;
    (await pc.getStats()).forEach(r => {
      if (r.type === 'inbound-rtp' && r.kind === 'audio') e = r.totalAudioEnergy ?? 0;
    });
    return e;
  }, fromId);
}

/** Resolves true when received audio energy grows within `ms` (i.e. sound is arriving). */
async function audioIsFlowing(page, fromId, ms = 3_000) {
  const start = await receivedAudioEnergy(page, fromId);
  await page.waitForTimeout(ms);
  const end = await receivedAudioEnergy(page, fromId);
  return end - start > 1e-6;
}

/** States of all tracks of every stream the app ever got from getUserMedia. */
const capturedTrackStates = page =>
  page.evaluate(() => window.__testStreams.flatMap(s => s.getTracks().map(t => `${t.kind}:${t.readyState}`)).sort());

module.exports = {
  MEDIA, roomCode, openUser, lobby, fillLobby, join, joinedUser, localTile, remoteTile,
  expectLiveVideo, meanLuma, peerIdOf, receivedAudioEnergy, audioIsFlowing, capturedTrackStates,
};
