const { test, expect } = require('@playwright/test');
const { openUser, fillLobby, joinedUser, roomCode } = require('./helpers');

// Real permission denial: the context simply does not grant the permission, and Chromium
// (new headless, no fake-UI flag) answers getUserMedia with NotAllowedError.
const cases = [
  ['camera and microphone denied', []],
  ['only camera denied', ['microphone']],
  ['only microphone denied', ['camera']],
];

for (const [label, permissions] of cases) {
  test(`AC-03 ${label}: user stays in the lobby and sees "Camera or microphone is blocked"`, async ({ browser }) => {
    const { page, context } = await openUser(browser, { permissions });
    const l = await fillLobby(page, 'Alice', roomCode());
    await l.join.click();
    await expect(page.getByText('Camera or microphone is blocked')).toBeVisible();
    await expect(page.locator('#lobby')).toBeVisible();
    await expect(page.locator('#call')).toBeHidden();
    await expect(page.getByText('Room is full')).toBeHidden();
    await context.close();
  });
}

test('AC-03 blocked user does not appear in the room for others', async ({ browser }) => {
  const room = roomCode();
  const blocked = await openUser(browser, { permissions: [] });
  const l = await fillLobby(blocked.page, 'Mallory', room);
  await l.join.click();
  await expect(blocked.page.getByText('Camera or microphone is blocked')).toBeVisible();

  const alice = await joinedUser(browser, 'Alice', room);
  await expect(alice.page.locator('#count')).toHaveText('1 participant');
  await expect(alice.page.getByTestId('remote-tile')).toHaveCount(0);
  await blocked.context.close();
  await alice.context.close();
});
