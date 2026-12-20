// AC-10 Call timer.
const { test, expect, roomCode, fillLobby } = require('./helpers');

const timer = page => page.locator('#timer');
const seconds = async page => {
  const [m, s] = (await timer(page).textContent()).split(':').map(Number);
  return m * 60 + s;
};

test.describe('AC-10 Call timer', () => {
  test('AC-10 timer starts at 00:00 on join (lobby time not counted) and shows elapsed time as mm:ss', async ({ people }) => {
    const page = await people.add();
    // Fake clock, paused, so the display is deterministic.
    await page.clock.install({ time: new Date('2026-01-01T10:00:00Z') });
    await page.goto('/');
    await page.clock.pauseAt(new Date('2026-01-01T10:00:05Z'));
    const l = await fillLobby(page, 'Alice', roomCode());
    await page.clock.fastForward('00:30'); // time spent in the lobby must not count
    await l.join.click();
    await expect(page.locator('#call')).toBeVisible();

    await expect(timer(page)).toHaveText('00:00');
    await page.clock.fastForward(5_000);
    await expect(timer(page)).toHaveText('00:05');
    await page.clock.fastForward(54_000);
    await expect(timer(page)).toHaveText('00:59');
    await page.clock.fastForward(1_000);
    await expect(timer(page)).toHaveText('01:00');
    await page.clock.fastForward('10:01');
    await expect(timer(page)).toHaveText('11:01');
  });

  test('AC-10 timer runs in real time and is formatted mm:ss', async ({ people }) => {
    const page = await people.join('Alice', roomCode());
    await expect(timer(page)).toHaveText(/^\d{2}:\d{2}$/);
    const t0 = await seconds(page);
    expect(t0).toBeLessThanOrEqual(1);
    await expect.poll(() => seconds(page), { timeout: 5_000 }).toBeGreaterThanOrEqual(t0 + 2);
    await expect(timer(page)).toHaveText(/^\d{2}:\d{2}$/);
  });

  test('AC-10 each user\'s timer counts from their own join, not from the start of the call', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    await expect.poll(() => seconds(alice), { timeout: 10_000 }).toBeGreaterThanOrEqual(5);
    const bob = await people.join('Bob', room);
    // Read both as close together as possible.
    const [a, b] = await Promise.all([seconds(alice), seconds(bob)]);
    expect(b).toBeLessThanOrEqual(2); // Bob just joined (allowing for a slow CI machine)
    expect(a - b).toBeGreaterThanOrEqual(3);
  });
});
