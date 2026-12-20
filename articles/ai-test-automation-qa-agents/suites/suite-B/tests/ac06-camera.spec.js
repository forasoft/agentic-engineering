const { test, expect } = require('@playwright/test');
const { joinedUser, localTile, remoteTile, expectLiveVideo, meanLuma, roomCode } = require('./helpers');

test('AC-06 Stop video stops sending video and shows initials locally and remotely; Start video reverses it', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice Smith', room);
  const bob = await joinedUser(browser, 'Bob', room);
  const aliceOnBob = remoteTile(bob.page, 'Alice Smith');
  const remoteVideo = aliceOnBob.locator('video');
  await expectLiveVideo(remoteVideo);

  const cam = alice.page.locator('#cam');
  const local = localTile(alice.page);
  await expect(cam).toHaveText('Stop video');
  await expect(local.locator('.initials')).toBeHidden();
  await expect(aliceOnBob.locator('.initials')).toBeHidden();

  await cam.click();
  await expect(cam).toHaveText('Start video');
  await expect(local.locator('.initials')).toBeVisible();
  await expect(local.locator('.initials')).toHaveText('AS');
  await expect(aliceOnBob.locator('.initials')).toBeVisible();
  await expect(aliceOnBob.locator('.initials')).toHaveText('AS');
  // Initials cover the whole tile, i.e. they are shown *instead of* the video.
  const box = await aliceOnBob.boundingBox();
  const iniBox = await aliceOnBob.locator('.initials').boundingBox();
  expect(iniBox.width).toBeCloseTo(box.width, 0);
  expect(iniBox.height).toBeCloseTo(box.height, 0);
  // Video is no longer sent: Bob only receives black frames.
  await expect.poll(() => meanLuma(remoteVideo), { timeout: 10_000 }).toBeLessThan(5);

  await cam.click();
  await expect(cam).toHaveText('Stop video');
  await expect(local.locator('.initials')).toBeHidden();
  await expect(aliceOnBob.locator('.initials')).toBeHidden();
  await expectLiveVideo(remoteVideo);
  await expectLiveVideo(local.locator('video'));

  // Bob's own camera state is unaffected.
  await expect(bob.page.locator('#cam')).toHaveText('Stop video');
  await expect(localTile(bob.page).locator('.initials')).toBeHidden();
  await alice.context.close();
  await bob.context.close();
});

test('AC-06 single-word name shows one initial; late joiner sees initials of a camera-off participant', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'alice', room);
  await alice.page.locator('#cam').click();
  await expect(localTile(alice.page).locator('.initials')).toHaveText('A');

  const bob = await joinedUser(browser, 'Bob', room);
  const aliceOnBob = remoteTile(bob.page, 'alice');
  await expect(aliceOnBob.locator('.initials')).toBeVisible();
  await expect(aliceOnBob.locator('.initials')).toHaveText('A');
  await alice.context.close();
  await bob.context.close();
});
