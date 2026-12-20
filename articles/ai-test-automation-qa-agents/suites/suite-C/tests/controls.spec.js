// AC-05 Mute, AC-06 Camera off
const { test, expect } = require('@playwright/test');
const {
  randomRoom, newParticipant, joinCall, expectVideoPlaying, frameBrightness, audioEnergyOver,
} = require('./helpers');

/** Alice and Bob in a connected call with live media both ways. */
async function connectedPair(browser) {
  const room = randomRoom();
  const a = await newParticipant(browser);
  const b = await newParticipant(browser);
  a.ui = await joinCall(a.page, 'Alice Smith', room);
  b.ui = await joinCall(b.page, 'Bob Jones', room);
  await expectVideoPlaying(a.ui.remoteTile('Bob Jones').locator('video'));
  await expectVideoPlaying(b.ui.remoteTile('Alice Smith').locator('video'));
  return { a, b, close: async () => { await a.context.close(); await b.context.close(); } };
}

test.describe('AC-05 Mute', () => {
  test('AC-05 Mute shows "Unmute" and the muted icon locally and for the other participant; Unmute reverses it', async ({ browser }) => {
    const { a, b, close } = await connectedPair(browser);
    const aliceSeenByBob = b.ui.remoteTile('Alice Smith');

    await expect(a.ui.mic).toHaveText('Mute');
    await expect(a.ui.localTile.locator('.muted')).toBeHidden();
    await expect(aliceSeenByBob.locator('.muted')).toBeHidden();

    await a.ui.mic.click();
    await expect(a.ui.mic).toHaveText('Unmute');
    await expect(a.ui.localTile.locator('.muted')).toBeVisible();
    await expect(aliceSeenByBob.locator('.muted')).toBeVisible();
    // Bob's own state is unaffected.
    await expect(b.ui.localTile.locator('.muted')).toBeHidden();
    await expect(a.ui.remoteTile('Bob Jones').locator('.muted')).toBeHidden();

    await a.ui.mic.click();
    await expect(a.ui.mic).toHaveText('Mute');
    await expect(a.ui.localTile.locator('.muted')).toBeHidden();
    await expect(aliceSeenByBob.locator('.muted')).toBeHidden();
    await close();
  });

  test('AC-05 muting stops the microphone audio reaching the other participant; unmuting restores it', async ({ browser }) => {
    const { a, b, close } = await connectedPair(browser);
    // Baseline: the fake microphone emits a beep, so Bob receives audio energy from Alice.
    await expect.poll(() => audioEnergyOver(b.page, 2000), { timeout: 15_000 }).toBeGreaterThan(0.001);

    await a.ui.mic.click();
    await expect(a.ui.mic).toHaveText('Unmute');
    await b.page.waitForTimeout(500); // let in-flight audio drain
    expect(await audioEnergyOver(b.page, 2500)).toBeLessThan(1e-6);

    await a.ui.mic.click();
    await expect(a.ui.mic).toHaveText('Mute');
    await expect.poll(() => audioEnergyOver(b.page, 2000), { timeout: 15_000 }).toBeGreaterThan(0.001);
    await close();
  });

  test('AC-05 someone joining after Alice muted still sees her muted icon', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice', room);
    await ua.mic.click();
    await expect(ua.mic).toHaveText('Unmute');
    const ub = await joinCall(b.page, 'Bob', room);
    await expect(ub.remoteTile('Alice').locator('.muted')).toBeVisible();
    await a.context.close();
    await b.context.close();
  });
});

test.describe('AC-06 Camera off', () => {
  test('AC-06 Stop video shows initials instead of video locally and remotely; Start video reverses it', async ({ browser }) => {
    const { a, b, close } = await connectedPair(browser);
    const aliceSeenByBob = b.ui.remoteTile('Alice Smith');

    await expect(a.ui.cam).toHaveText('Stop video');
    await a.ui.cam.click();
    await expect(a.ui.cam).toHaveText('Start video');
    await expect(a.ui.localTile.locator('.initials')).toBeVisible();
    await expect(a.ui.localTile.locator('.initials')).toHaveText('AS');
    await expect(aliceSeenByBob.locator('.initials')).toBeVisible();
    await expect(aliceSeenByBob.locator('.initials')).toHaveText('AS');
    // Bob's own camera is unaffected.
    await expect(b.ui.localTile.locator('.initials')).toBeHidden();
    await expect(a.ui.remoteTile('Bob Jones').locator('.initials')).toBeHidden();

    await a.ui.cam.click();
    await expect(a.ui.cam).toHaveText('Stop video');
    await expect(a.ui.localTile.locator('.initials')).toBeHidden();
    await expect(aliceSeenByBob.locator('.initials')).toBeHidden();
    await expect(a.ui.localTile.locator('video')).toBeVisible();
    await expect(aliceSeenByBob.locator('video')).toBeVisible();
    await close();
  });

  test('AC-06 stopping video stops picture reaching the other participant; starting restores it', async ({ browser }) => {
    const { a, b, close } = await connectedPair(browser);
    const remoteVideo = b.ui.remoteTile('Alice Smith').locator('video');
    // Fake camera renders a bright test pattern.
    await expect.poll(() => frameBrightness(remoteVideo)).toBeGreaterThan(20);

    await a.ui.cam.click();
    await expect(a.ui.cam).toHaveText('Start video');
    // A disabled track is transmitted as black frames: Bob receives no picture.
    await expect.poll(() => frameBrightness(remoteVideo), { timeout: 10_000 }).toBeLessThan(2);
    expect(await a.page.evaluate(() => window.__tracks.filter(t => t.kind === 'video').every(t => !t.enabled))).toBe(true);

    await a.ui.cam.click();
    await expect(a.ui.cam).toHaveText('Stop video');
    await expect.poll(() => frameBrightness(remoteVideo), { timeout: 10_000 }).toBeGreaterThan(20);
    await close();
  });

  test('AC-06 someone joining after Alice stopped video sees her initials', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice Smith', room);
    await ua.cam.click();
    await expect(ua.cam).toHaveText('Start video');
    const ub = await joinCall(b.page, 'Bob', room);
    await expect(ub.remoteTile('Alice Smith').locator('.initials')).toBeVisible();
    await expect(ub.remoteTile('Alice Smith').locator('.initials')).toHaveText('AS');
    await a.context.close();
    await b.context.close();
  });

  test('AC-06 initials for a single-word name', async ({ browser }) => {
    const { context, page } = await newParticipant(browser);
    const u = await joinCall(page, 'zoe', randomRoom());
    await u.cam.click();
    await expect(u.localTile.locator('.initials')).toHaveText('Z');
    await context.close();
  });
});
