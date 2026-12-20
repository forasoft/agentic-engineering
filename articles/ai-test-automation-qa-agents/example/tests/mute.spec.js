// AC-05: after Mute, the other participant must receive silence, not just see an icon.
const { test, expect } = require('@playwright/test');

async function join(browser, name, room) {
  const ctx = await browser.newContext({ permissions: ['camera', 'microphone'] });
  await ctx.addInitScript(() => {           // keep a handle on every peer connection for getStats()
    const Orig = RTCPeerConnection; window.__pcs = [];
    window.RTCPeerConnection = function (...a) { const pc = new Orig(...a); window.__pcs.push(pc); return pc; };
    window.RTCPeerConnection.prototype = Orig.prototype;
  });
  const page = await ctx.newPage();
  await page.goto(`/?room=${room}`);
  await page.fill('#name', name);
  await page.getByRole('button', { name: 'Join call' }).click();
  return page;
}

// Audio energy received over a time window, read from WebRTC stats on the listener's side.
async function audioEnergy(page, ms) {
  const read = () => page.evaluate(async () => {
    let e = 0;
    for (const pc of window.__pcs) (await pc.getStats()).forEach(r => {
      if (r.type === 'inbound-rtp' && r.kind === 'audio') e += r.totalAudioEnergy || 0;
    });
    return e;
  });
  const before = await read(); await page.waitForTimeout(ms); return (await read()) - before;
}

test('AC-05 Mute stops the audio, not only the icon', async ({ browser }) => {
  const room = 'abc-defg-hij';
  const alice = await join(browser, 'Alice', room);
  const bob = await join(browser, 'Bob', room);
  await expect(bob.locator('[data-testid=remote-tile] video')).toHaveJSProperty('paused', false, { timeout: 10_000 });
  await expect.poll(() => audioEnergy(bob, 1000)).toBeGreaterThan(0.01);   // Alice is audible first
  await alice.getByRole('button', { name: 'Mute' }).click();
  await expect(bob.locator('[data-testid=remote-tile] .muted')).toBeVisible();
  await expect.poll(() => audioEnergy(bob, 2000), { timeout: 10_000 }).toBeLessThan(1e-4); // silence, with margin
});
