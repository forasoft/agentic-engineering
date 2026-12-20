// AC-03 Media blocked. Permissions are really denied at the browser-context level (no getUserMedia stubbing).
const { test, expect, roomCode, fillLobby, participantCount } = require('./helpers');

const cases = [
  { title: 'camera and microphone denied', permissions: [] },
  { title: 'only camera denied', permissions: ['microphone'] },
  { title: 'only microphone denied', permissions: ['camera'] },
];

test.describe('AC-03 Media blocked', () => {
  for (const c of cases) {
    test(`AC-03 ${c.title}: user stays in the lobby and sees "Camera or microphone is blocked"`, async ({ people }) => {
      const page = await people.add({ permissions: c.permissions });
      await page.goto('/');
      const l = await fillLobby(page, 'Alice', roomCode());
      await expect(page.getByText('Camera or microphone is blocked')).toBeHidden();
      await l.join.click();
      await expect(page.getByText('Camera or microphone is blocked')).toBeVisible();
      await expect(page.locator('#lobby')).toBeVisible();
      await expect(page.locator('#call')).toBeHidden();
      await expect(l.join).toBeVisible();
    });
  }

  test('AC-03 a blocked user never enters the room as seen by others', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.add({ permissions: [] });
    await bob.goto('/');
    const l = await fillLobby(bob, 'Bob', room);
    await l.join.click();
    await expect(bob.getByText('Camera or microphone is blocked')).toBeVisible();
    // Give a would-be join time to propagate, then check Alice is still alone.
    await alice.waitForTimeout(1000);
    await expect(participantCount(alice)).toHaveText('1 participant');
    await expect(alice.getByTestId('remote-tile')).toHaveCount(0);
  });
});
