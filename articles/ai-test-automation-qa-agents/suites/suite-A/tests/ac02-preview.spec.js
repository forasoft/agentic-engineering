// AC-02 Camera preview.
const { test, expect, roomCode, localTile, expectVideoPlaying, videoBrightness } = require('./helpers');

test.describe('AC-02 Camera preview', () => {
  test('AC-02 own tile shows live camera video labelled "<name> (you)"', async ({ people }) => {
    const page = await people.join('Alice', roomCode());
    const tile = localTile(page);
    await expect(tile.locator('.label')).toHaveText('Alice (you)');
    await expect(tile.locator('video')).toBeVisible();
    await expect(tile.locator('.initials')).toBeHidden();
    // "live": frames keep advancing and the picture is not black.
    await expectVideoPlaying(tile);
    expect(await videoBrightness(tile)).toBeGreaterThan(20);
    // The preview is the camera's stream.
    expect(await tile.locator('video').evaluate(v => {
      const t = v.srcObject && v.srcObject.getVideoTracks()[0];
      return !!t && t.readyState === 'live' && t.enabled;
    })).toBe(true);
  });

  test('AC-02 label uses the trimmed display name', async ({ people }) => {
    const page = await people.join('  Ada Lovelace  ', roomCode());
    await expect(localTile(page).locator('.label')).toHaveText('Ada Lovelace (you)');
  });
});
