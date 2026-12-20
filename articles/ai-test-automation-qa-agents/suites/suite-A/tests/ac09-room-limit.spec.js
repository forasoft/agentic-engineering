// AC-09 Room limit.
const { test, expect, roomCode, fillLobby, participantCount, remoteTiles, allCaptureTracksEnded, captureTrackCount } = require('./helpers');

test.describe('AC-09 Room limit', () => {
  test('AC-09 a fifth person stays in the lobby, sees "Room is full" and their camera is not left running', async ({ people }) => {
    test.slow(); // five browser contexts and a 4-way WebRTC mesh
    const room = roomCode();
    const four = [];
    for (const name of ['Alice', 'Bob', 'Carol', 'Dave']) four.push(await people.join(name, room));
    for (const p of four) await expect(participantCount(p)).toHaveText('4 participants', { timeout: 20_000 });

    const eve = await people.add();
    await eve.goto('/');
    const l = await fillLobby(eve, 'Eve', room);
    await l.join.click();

    await expect(eve.getByText('Room is full')).toBeVisible();
    await expect(eve.locator('#lobby')).toBeVisible();
    await expect(eve.locator('#call')).toBeHidden();
    // Camera and microphone were opened for the attempt and then released.
    expect(await captureTrackCount(eve)).toBeGreaterThan(0);
    await expect.poll(() => allCaptureTracksEnded(eve)).toBe(true);

    // The four participants are unaffected.
    for (const p of four) {
      await expect(participantCount(p)).toHaveText('4 participants');
      await expect(remoteTiles(p)).toHaveCount(3);
      await expect(p.locator('#tiles .label', { hasText: 'Eve' })).toHaveCount(0);
    }
  });
});
