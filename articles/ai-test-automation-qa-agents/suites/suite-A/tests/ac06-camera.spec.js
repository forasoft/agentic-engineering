// AC-06 Camera off.
const { test, expect, roomCode, localTile, remoteTile, expectVideoPlaying, videoBrightness } = require('./helpers');

// Chromium's fake camera renders a bright test pattern (~85 avg luma). A disabled video track is sent as black frames.
const BLACK = 5;
const PICTURE = 20;

test.describe('AC-06 Camera off', () => {
  test('AC-06 Stop video stops sending video and shows initials locally and remotely; Start video reverses it', async ({ people }) => {
    const room = roomCode();
    const ada = await people.join('Ada Lovelace', room);
    const bob = await people.join('Bob', room);
    const adaAtBob = remoteTile(bob, 'Ada Lovelace');
    await expectVideoPlaying(adaAtBob);
    await expect.poll(() => videoBrightness(adaAtBob)).toBeGreaterThan(PICTURE);
    await expect(localTile(ada).locator('.initials')).toBeHidden();
    await expect(adaAtBob.locator('.initials')).toBeHidden();

    await ada.getByRole('button', { name: 'Stop video', exact: true }).click();
    const start = ada.getByRole('button', { name: 'Start video', exact: true });
    await expect(start).toBeVisible();
    await expect(start).toHaveAttribute('aria-pressed', 'true');
    // Initials instead of video, locally and for Bob.
    await expect(localTile(ada).locator('.initials')).toBeVisible();
    await expect(localTile(ada).locator('.initials')).toHaveText('AL');
    await expect(adaAtBob.locator('.initials')).toBeVisible();
    await expect(adaAtBob.locator('.initials')).toHaveText('AL');
    // No camera picture reaches Bob any more.
    await expect.poll(() => videoBrightness(adaAtBob), { timeout: 10_000 }).toBeLessThan(BLACK);
    // Bob's own camera is unaffected.
    await expect(localTile(bob).locator('.initials')).toBeHidden();

    await start.click();
    const stop = ada.getByRole('button', { name: 'Stop video', exact: true });
    await expect(stop).toBeVisible();
    await expect(stop).toHaveAttribute('aria-pressed', 'false');
    await expect(localTile(ada).locator('.initials')).toBeHidden();
    await expect(adaAtBob.locator('.initials')).toBeHidden();
    await expect.poll(() => videoBrightness(adaAtBob), { timeout: 10_000 }).toBeGreaterThan(PICTURE);
    await expectVideoPlaying(localTile(ada));
  });

  test('AC-06 someone joining after the user stopped video sees initials, not video', async ({ people }) => {
    const room = roomCode();
    const ada = await people.join('Ada Lovelace', room);
    await ada.getByRole('button', { name: 'Stop video', exact: true }).click();
    await expect(localTile(ada).locator('.initials')).toBeVisible();

    const bob = await people.join('Bob', room);
    const adaAtBob = remoteTile(bob, 'Ada Lovelace');
    await expect(adaAtBob.locator('.initials')).toBeVisible();
    await expect(adaAtBob.locator('.initials')).toHaveText('AL');
    await expect.poll(() => videoBrightness(adaAtBob), { timeout: 10_000 }).toBeLessThan(BLACK);
  });

  test('AC-06 initials are derived from the display name', async ({ people }) => {
    for (const [name, initials] of [['alice', 'A'], ['Grace Hopper', 'GH']]) {
      const page = await people.join(name, roomCode());
      await page.getByRole('button', { name: 'Stop video', exact: true }).click();
      await expect(localTile(page).locator('.initials')).toHaveText(initials);
    }
  });
});
