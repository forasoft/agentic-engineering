const { test, expect } = require('@playwright/test');
const { joinedUser, localTile, remoteTile, peerIdOf, audioIsFlowing, expectLiveVideo, roomCode } = require('./helpers');

test('AC-05 Mute stops sending mic audio, shows Unmute and a muted icon locally and remotely; Unmute reverses it', async ({ browser }) => {
  test.slow(); // audio-energy sampling windows
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room);
  const bob = await joinedUser(browser, 'Bob', room);
  const aliceId = await peerIdOf(alice.page);
  const aliceOnBob = remoteTile(bob.page, 'Alice');
  await expectLiveVideo(aliceOnBob.locator('video'));

  const mic = alice.page.locator('#mic');
  await expect(mic).toHaveText('Mute');
  await expect(localTile(alice.page).locator('.muted')).toBeHidden();
  await expect(aliceOnBob.locator('.muted')).toBeHidden();
  // Baseline: Bob is receiving sound from Alice's (fake, beeping) microphone.
  await expect.poll(() => audioIsFlowing(bob.page, aliceId, 1_500), { timeout: 15_000 }).toBe(true);

  await mic.click();
  await expect(mic).toHaveText('Unmute');
  await expect(localTile(alice.page).locator('.muted')).toBeVisible();
  await expect(aliceOnBob.locator('.muted')).toBeVisible();
  // No audio energy arrives at Bob any more (allow jitter buffer to drain first).
  await expect.poll(() => audioIsFlowing(bob.page, aliceId, 1_500), { timeout: 15_000 }).toBe(false);
  expect(await audioIsFlowing(bob.page, aliceId, 2_000)).toBe(false);

  await mic.click();
  await expect(mic).toHaveText('Mute');
  await expect(localTile(alice.page).locator('.muted')).toBeHidden();
  await expect(aliceOnBob.locator('.muted')).toBeHidden();
  await expect.poll(() => audioIsFlowing(bob.page, aliceId, 1_500), { timeout: 15_000 }).toBe(true);

  // Muting Alice must not affect Bob's own state.
  await expect(bob.page.locator('#mic')).toHaveText('Mute');
  await expect(localTile(bob.page).locator('.muted')).toBeHidden();
  await alice.context.close();
  await bob.context.close();
});

test('AC-05 a participant who joins after someone muted sees the muted icon on that tile', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room);
  await alice.page.locator('#mic').click();
  await expect(alice.page.locator('#mic')).toHaveText('Unmute');

  const bob = await joinedUser(browser, 'Bob', room);
  const aliceOnBob = remoteTile(bob.page, 'Alice');
  await expect(aliceOnBob).toHaveCount(1);
  await expect(aliceOnBob.locator('.muted')).toBeVisible();
  await alice.context.close();
  await bob.context.close();
});
