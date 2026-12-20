const { test, expect } = require('@playwright/test');
const { joinedUser, remoteTile, capturedTrackStates, roomCode } = require('./helpers');

test('AC-08 Leave releases camera and mic, returns to lobby with "You left the call"; others see tile removed, count drop and "<name> left"', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room);
  const bob = await joinedUser(browser, 'Bob', room);
  const carol = await joinedUser(browser, 'Carol', room);
  for (const u of [alice, carol]) {
    await expect(u.page.locator('#count')).toHaveText('3 participants');
    await expect(remoteTile(u.page, 'Bob')).toHaveCount(1);
  }
  expect(await capturedTrackStates(bob.page)).toEqual(expect.arrayContaining(['audio:live', 'video:live']));

  await bob.page.getByRole('button', { name: 'Leave' }).click();

  // Leaver
  await expect(bob.page.locator('#lobby')).toBeVisible();
  await expect(bob.page.locator('#call')).toBeHidden();
  await expect(bob.page.getByText('You left the call')).toBeVisible();
  await expect.poll(() => capturedTrackStates(bob.page)).toEqual(['audio:ended', 'video:ended']);

  // Others
  for (const u of [alice, carol]) {
    await expect(remoteTile(u.page, 'Bob')).toHaveCount(0);
    await expect(u.page.locator('#count')).toHaveText('2 participants');
    await expect(u.page.getByText('Bob left')).toBeVisible();
  }
  // Remaining participants are still connected to each other.
  await expect(remoteTile(alice.page, 'Carol')).toHaveCount(1);
  await expect(remoteTile(carol.page, 'Alice')).toHaveCount(1);
  for (const u of [alice, bob, carol]) await u.context.close();
});

test('AC-08 last remote participant leaving drops the count to "1 participant"', async ({ browser }) => {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room);
  const bob = await joinedUser(browser, 'Bob', room);
  await expect(alice.page.locator('#count')).toHaveText('2 participants');
  await alice.page.getByRole('button', { name: 'Leave' }).click();
  await expect(alice.page.getByText('You left the call')).toBeVisible();
  await expect(bob.page.locator('#count')).toHaveText('1 participant');
  await expect(bob.page.getByTestId('remote-tile')).toHaveCount(0);
  await expect(bob.page.getByText('Alice left')).toBeVisible();
  await alice.context.close();
  await bob.context.close();
});
