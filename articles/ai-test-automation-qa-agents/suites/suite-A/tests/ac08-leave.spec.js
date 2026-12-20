// AC-08 Leave.
const { test, expect, roomCode, remoteTile, remoteTiles, participantCount, allCaptureTracksEnded, captureTrackCount, expectVideoPlaying } = require('./helpers');

test.describe('AC-08 Leave', () => {
  test('AC-08 leaving turns camera and microphone off and returns to the lobby with "You left the call"', async ({ people }) => {
    const alice = await people.join('Alice', roomCode());
    expect(await captureTrackCount(alice)).toBe(2); // one audio + one video track were running
    expect(await allCaptureTracksEnded(alice)).toBe(false);

    await alice.getByRole('button', { name: 'Leave', exact: true }).click();
    await expect(alice.locator('#lobby')).toBeVisible();
    await expect(alice.locator('#call')).toBeHidden();
    await expect(alice.getByText('You left the call')).toBeVisible();
    await expect.poll(() => allCaptureTracksEnded(alice)).toBe(true);
  });

  test('AC-08 leaving while muted and with video stopped still releases camera and microphone', async ({ people }) => {
    const alice = await people.join('Alice', roomCode());
    await alice.getByRole('button', { name: 'Mute', exact: true }).click();
    await alice.getByRole('button', { name: 'Stop video', exact: true }).click();
    await alice.getByRole('button', { name: 'Leave', exact: true }).click();
    await expect(alice.getByText('You left the call')).toBeVisible();
    await expect.poll(() => allCaptureTracksEnded(alice)).toBe(true);
  });

  test('AC-08 the others see the tile disappear, the count drop and "<name> left"', async ({ people }) => {
    test.slow(); // three participants in a WebRTC mesh
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.join('Bob', room);
    const carol = await people.join('Carol', room);
    for (const p of [bob, carol]) {
      await expect(participantCount(p)).toHaveText('3 participants');
      await expect(remoteTile(p, 'Alice')).toHaveCount(1);
    }
    await expectVideoPlaying(remoteTile(bob, 'Alice'));

    await alice.getByRole('button', { name: 'Leave', exact: true }).click();
    await expect(alice.getByText('You left the call')).toBeVisible();

    for (const p of [bob, carol]) {
      await expect(remoteTile(p, 'Alice')).toHaveCount(0);
      await expect(remoteTiles(p)).toHaveCount(1);
      await expect(participantCount(p)).toHaveText('2 participants');
      await expect(p.getByText('Alice left')).toBeVisible();
    }
  });
});
