const { test, expect } = require('@playwright/test');
const { joinedUser, remoteTile, expectLiveVideo, roomCode } = require('./helpers');

test('AC-04 two participants see each other\'s live video within 10 s, labelled, with "2 participants"', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room);
  const bob = await joinedUser(browser, 'Bob', room);
  const joinedAt = Date.now();

  const bobOnAlice = remoteTile(alice.page, 'Bob');
  const aliceOnBob = remoteTile(bob.page, 'Alice');
  await expect(bobOnAlice).toHaveCount(1);
  await expect(aliceOnBob).toHaveCount(1);
  // "within 10 seconds": the first decoded remote frame must arrive within 10 s of Bob joining.
  const hasFrame = tile => () => tile.locator('video').evaluate(v => v.readyState >= 2 && v.videoWidth > 0);
  await Promise.all([
    expect.poll(hasFrame(bobOnAlice), { timeout: 10_000 }).toBe(true),
    expect.poll(hasFrame(aliceOnBob), { timeout: 10_000 }).toBe(true),
  ]);
  expect(Date.now() - joinedAt).toBeLessThanOrEqual(10_000);
  // ...and it must be live video, not a frozen/black frame.
  await Promise.all([
    expectLiveVideo(bobOnAlice.locator('video')),
    expectLiveVideo(aliceOnBob.locator('video')),
  ]);

  await expect(alice.page.locator('#count')).toHaveText('2 participants');
  await expect(bob.page.locator('#count')).toHaveText('2 participants');
  // each sees exactly one remote tile and their own
  await expect(alice.page.getByTestId('remote-tile')).toHaveCount(1);
  await expect(bob.page.getByTestId('remote-tile')).toHaveCount(1);
  await alice.context.close();
  await bob.context.close();
});

test('AC-04 people in a different room are not part of the call', async ({ browser }) => {
  const alice = await joinedUser(browser, 'Alice', roomCode());
  const carol = await joinedUser(browser, 'Carol', roomCode());
  await carol.page.waitForTimeout(1_000);
  await expect(alice.page.locator('#count')).toHaveText('1 participant');
  await expect(carol.page.locator('#count')).toHaveText('1 participant');
  await expect(alice.page.getByTestId('remote-tile')).toHaveCount(0);
  await alice.context.close();
  await carol.context.close();
});
