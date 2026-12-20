const { test, expect } = require('@playwright/test');
const { openUser, join, joinedUser, roomCode } = require('./helpers');

const T0 = new Date('2026-01-01T10:00:00Z');
const at = s => new Date(T0.getTime() + s * 1000);

test('AC-10 timer starts at 00:00 on join and counts mm:ss', async ({ browser }) => {
  const { page, context } = await openUser(browser);
  await page.clock.install({ time: T0 });
  await page.reload();
  await page.clock.pauseAt(at(5)); // freeze time so "00:00" is deterministic
  await join(page, 'Alice', roomCode());
  const timer = page.locator('#timer');
  await expect(timer).toHaveText('00:00');
  await page.clock.runFor(1_000);
  await expect(timer).toHaveText('00:01');
  await page.clock.runFor(8_000);
  await expect(timer).toHaveText('00:09');
  await page.clock.runFor(2_000);
  await expect(timer).toHaveText('00:11');
  // Big jumps: fastForward fires the 250 ms render interval once instead of thousands of times.
  await page.clock.fastForward(60_000);
  await expect(timer).toHaveText('01:11');
  await page.clock.fastForward(9 * 60_000);
  await expect(timer).toHaveText('10:11');
  await context.close();
});

test('AC-10 timer measures time since *this* user joined (late joiner starts at 00:00)', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room); // real time
  await expect(alice.page.locator('#timer')).toHaveText(/^00:0[3-9]$/, { timeout: 10_000 });

  const bob = await openUser(browser);
  await bob.page.clock.install({ time: T0 });
  await bob.page.reload();
  await bob.page.clock.pauseAt(at(5));
  await join(bob.page, 'Bob', room);
  await expect(bob.page.locator('#timer')).toHaveText('00:00');
  await expect(bob.page.locator('#count')).toHaveText('2 participants');
  await expect(alice.page.locator('#timer')).not.toHaveText(/^00:0[0-2]$/);
  await alice.context.close();
  await bob.context.close();
});

test('AC-10 timer restarts at 00:00 when the user leaves and joins again', async ({ browser }) => {
  const { page, context } = await openUser(browser);
  await page.clock.install({ time: T0 });
  await page.reload();
  await page.clock.pauseAt(at(5));
  const room = roomCode();
  await join(page, 'Alice', room);
  await page.clock.runFor(30_000);
  await expect(page.locator('#timer')).toHaveText('00:30');
  await page.getByRole('button', { name: 'Leave' }).click();
  await expect(page.getByText('You left the call')).toBeVisible();
  await page.clock.runFor(10_000);
  await page.getByRole('button', { name: 'Join call' }).click();
  await expect(page.locator('#call')).toBeVisible();
  await expect(page.locator('#timer')).toHaveText('00:00');
  await context.close();
});
