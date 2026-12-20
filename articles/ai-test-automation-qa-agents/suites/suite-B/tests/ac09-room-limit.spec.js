const { test, expect } = require('@playwright/test');
const { joinedUser, openUser, fillLobby, capturedTrackStates, roomCode } = require('./helpers');

test('AC-09 a fifth person stays in the lobby with "Room is full" and their camera is not left running', async ({ browser }) => {
  test.slow(); // four WebRTC participants on a small CI box
  const room = roomCode();
  const members = [];
  for (const name of ['Ann', 'Ben', 'Cid', 'Dee']) members.push(await joinedUser(browser, name, room));
  for (const m of members) await expect(m.page.locator('#count')).toHaveText('4 participants');

  const fifth = await openUser(browser);
  const l = await fillLobby(fifth.page, 'Eve', room);
  await l.join.click();
  await expect(fifth.page.getByText('Room is full')).toBeVisible();
  await expect(fifth.page.locator('#lobby')).toBeVisible();
  await expect(fifth.page.locator('#call')).toBeHidden();
  // Camera (and mic) were acquired for the attempt and must be released again.
  await expect.poll(() => capturedTrackStates(fifth.page)).toEqual(['audio:ended', 'video:ended']);

  // Room members are unaffected: nobody sees Eve, the count stays at 4.
  for (const m of members) {
    await expect(m.page.locator('#count')).toHaveText('4 participants');
    await expect(m.page.getByTestId('remote-tile')).toHaveCount(3);
  }
  // Eve stays out (no delayed join, e.g. via EventSource auto-reconnect).
  await fifth.page.waitForTimeout(4_000);
  await expect(fifth.page.locator('#call')).toBeHidden();
  await expect(members[0].page.locator('#count')).toHaveText('4 participants');

  for (const u of [...members, fifth]) await u.context.close();
});
