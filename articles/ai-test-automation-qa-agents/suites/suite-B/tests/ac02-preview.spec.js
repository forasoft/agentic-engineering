const { test, expect } = require('@playwright/test');
const { joinedUser, localTile, expectLiveVideo, roomCode } = require('./helpers');

test('AC-02 own tile shows live camera video and the label "<name> (you)"', async ({ browser }) => {
  const { page, context } = await joinedUser(browser, 'Alice', roomCode());
  const tile = localTile(page);
  await expect(tile).toHaveCount(1);
  await expect(tile.locator('.label')).toHaveText('Alice (you)');
  await expect(tile.locator('video')).toBeVisible();
  await expect(tile.locator('.initials')).toBeHidden();
  await expectLiveVideo(tile.locator('video'));
  await context.close();
});

test('AC-02 label uses the trimmed display name', async ({ browser }) => {
  const { page, context } = await joinedUser(browser, '   Bob Stone  ', roomCode());
  await expect(localTile(page).locator('.label')).toHaveText('Bob Stone (you)');
  await context.close();
});
