// AC-02 Camera preview, AC-04 Two-way call, AC-10 Call timer
const { test, expect } = require('@playwright/test');
const { randomRoom, newParticipant, joinCall, expectVideoPlaying } = require('./helpers');

test.describe('AC-02 Camera preview', () => {
  test('AC-02 own tile shows live camera video labelled "<name> (you)"', async ({ browser }) => {
    const { context, page } = await newParticipant(browser);
    const u = await joinCall(page, 'Alice', randomRoom());
    await expect(u.localTile.locator('.label')).toHaveText('Alice (you)');
    const video = u.localTile.locator('video');
    await expect(video).toBeVisible();
    await expectVideoPlaying(video);
    // The preview is the user's own capture device.
    expect(await video.evaluate(v => v.srcObject.getVideoTracks().map(t => t.readyState))).toEqual(['live']);
    await expect(u.localTile.locator('.initials')).toBeHidden();
    await expect(u.count).toHaveText('1 participant');
    await context.close();
  });

  test('AC-02 label uses the trimmed display name', async ({ browser }) => {
    const { context, page } = await newParticipant(browser);
    const u = await joinCall(page, '  Mary Ann  ', randomRoom());
    await expect(u.localTile.locator('.label')).toHaveText('Mary Ann (you)');
    await context.close();
  });
});

test.describe('AC-04 Two-way call', () => {
  test('AC-04 two people in the same room see each other\'s live video within 10s', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice', room);
    // The 10 s budget starts when the second person clicks Join.
    const start = Date.now();
    const ub = await joinCall(b.page, 'Bob', room);

    // Each side: exactly one remote tile, labelled with the other's name, playing live video.
    await expect(ua.remoteTiles).toHaveCount(1);
    await expect(ub.remoteTiles).toHaveCount(1);
    await expect(ua.remoteTile('Bob')).toBeVisible();
    await expect(ub.remoteTile('Alice')).toBeVisible();
    await Promise.all([
      expectVideoPlaying(ua.remoteTile('Bob').locator('video'), 10_000),
      expectVideoPlaying(ub.remoteTile('Alice').locator('video'), 10_000),
    ]);
    expect(Date.now() - start, 'both remote videos live within 10 s').toBeLessThan(10_000);

    await expect(ua.count).toHaveText('2 participants');
    await expect(ub.count).toHaveText('2 participants');
    await a.context.close();
    await b.context.close();
  });

  test('AC-04 people in different rooms do not see each other', async ({ browser }) => {
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice', randomRoom());
    const ub = await joinCall(b.page, 'Bob', randomRoom());
    await a.page.waitForTimeout(1500);
    await expect(ua.remoteTiles).toHaveCount(0);
    await expect(ub.remoteTiles).toHaveCount(0);
    await expect(ua.count).toHaveText('1 participant');
    await expect(ub.count).toHaveText('1 participant');
    await a.context.close();
    await b.context.close();
  });
});

test.describe('AC-10 Call timer', () => {
  const T0 = new Date('2026-03-01T09:00:00Z');
  /** Freeze the page clock just before joining so the timer is fully deterministic. */
  async function frozenClock(page) {
    await page.clock.install({ time: T0 });
    await page.clock.pauseAt(new Date(T0.getTime() + 1_000));
  }
  const secs = txt => { const [m, s] = txt.split(':').map(Number); return m * 60 + s; };

  test('AC-10 timer is shown as mm:ss, starts near 00:00 and counts up (real clock)', async ({ browser }) => {
    const { context, page } = await newParticipant(browser);
    const u = await joinCall(page, 'Alice', randomRoom());
    const first = await u.timer.textContent();
    expect(first).toMatch(/^\d{2}:\d{2}$/);
    // Real-time check only proves it starts low; exact 00:00 is asserted with the fake clock below.
    expect(secs(first)).toBeLessThanOrEqual(5);
    await expect.poll(async () => secs(await u.timer.textContent()), { timeout: 10_000 }).toBeGreaterThanOrEqual(secs(first) + 2);
    await expect(u.timer).toHaveText(/^\d{2}:\d{2}$/);
    await context.close();
  });

  test('AC-10 timer starts at exactly 00:00 and rolls over into minutes (fake clock)', async ({ browser }) => {
    const { context, page } = await newParticipant(browser);
    await frozenClock(page);
    const u = await joinCall(page, 'Alice', randomRoom());
    await expect(u.timer).toHaveText('00:00');
    await page.clock.runFor(9_000);
    await expect(u.timer).toHaveText('00:09');
    await page.clock.runFor(50_000);
    await expect(u.timer).toHaveText('00:59');
    await page.clock.runFor(1_000);
    await expect(u.timer).toHaveText('01:00');
    // fastForward jumps without replaying every 250 ms tick (runFor over minutes took ~20 s).
    await page.clock.fastForward(9 * 60_000 + 5_000);
    await expect(u.timer).toHaveText('10:05');
    await context.close();
  });

  test('AC-10 timer measures time since *this* user joined, not since the call started', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    await frozenClock(a.page);
    await frozenClock(b.page);
    const ua = await joinCall(a.page, 'Alice', room);
    await a.page.clock.fastForward(5 * 60_000);
    await expect(ua.timer).toHaveText('05:00');
    const ub = await joinCall(b.page, 'Bob', room);
    await expect(ub.count).toHaveText('2 participants');
    await expect(ub.timer).toHaveText('00:00');
    await expect(ua.timer).toHaveText('05:00');
    await a.context.close();
    await b.context.close();
  });
});
