// AC-05 Mute.
const { test, expect, roomCode, localTile, remoteTile, expectVideoPlaying, audioEnergyDuring, receivedAudioPackets } = require('./helpers');

const mutedIcon = tile => tile.locator('.muted');
// Chromium's fake microphone beeps; an unmuted sender yields ~0.3 energy/s at the receiver. A muted (disabled)
// track yields digital silence / comfort noise in the order of 1e-9. Thresholds sit orders of magnitude apart.
const AUDIBLE = 0.01;
const SILENCE = 1e-4;

test.describe('AC-05 Mute', () => {
  test('AC-05 Mute stops sending audio and shows the muted icon locally and remotely; Unmute reverses it', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.join('Bob', room);
    await expectVideoPlaying(remoteTile(bob, 'Alice')); // media flowing
    const aliceAtBob = remoteTile(bob, 'Alice');

    // Baseline: unmuted, Bob hears Alice's microphone.
    await expect(mutedIcon(localTile(alice))).toBeHidden();
    await expect(mutedIcon(aliceAtBob)).toBeHidden();
    await expect.poll(() => audioEnergyDuring(bob, 1000), { timeout: 10_000, intervals: [0] }).toBeGreaterThan(AUDIBLE);

    // Mute.
    await alice.getByRole('button', { name: 'Mute', exact: true }).click();
    const unmute = alice.getByRole('button', { name: 'Unmute', exact: true });
    await expect(unmute).toBeVisible();
    await expect(unmute).toHaveAttribute('aria-pressed', 'true');
    await expect(mutedIcon(localTile(alice))).toBeVisible();
    await expect(mutedIcon(aliceAtBob)).toBeVisible();
    // Bob's own tile is unaffected.
    await expect(mutedIcon(localTile(bob))).toBeHidden();
    // No audio energy reaches Bob any more (silence over a full 2 s window).
    await expect.poll(() => audioEnergyDuring(bob, 2000), { timeout: 10_000, intervals: [0] }).toBeLessThan(SILENCE);
    // ...while video still flows (mute is audio-only).
    await expectVideoPlaying(aliceAtBob);

    // Unmute.
    await unmute.click();
    const mute = alice.getByRole('button', { name: 'Mute', exact: true });
    await expect(mute).toBeVisible();
    await expect(mute).toHaveAttribute('aria-pressed', 'false');
    await expect(mutedIcon(localTile(alice))).toBeHidden();
    await expect(mutedIcon(aliceAtBob)).toBeHidden();
    await expect.poll(() => audioEnergyDuring(bob, 1000), { timeout: 10_000, intervals: [0] }).toBeGreaterThan(AUDIBLE);
  });

  test('AC-05 someone joining after the user muted sees the muted icon on that user\'s tile', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    await alice.getByRole('button', { name: 'Mute', exact: true }).click();
    await expect(mutedIcon(localTile(alice))).toBeVisible();

    const bob = await people.join('Bob', room);
    await expect(mutedIcon(remoteTile(bob, 'Alice'))).toBeVisible();
    // The connection is up (video flows, audio RTP packets arrive), yet no audio energy arrives.
    await expectVideoPlaying(remoteTile(bob, 'Alice'));
    const p0 = await receivedAudioPackets(bob);
    await expect.poll(() => receivedAudioPackets(bob), { timeout: 10_000 }).toBeGreaterThan(p0);
    await expect.poll(() => audioEnergyDuring(bob, 2000), { timeout: 10_000, intervals: [0] }).toBeLessThan(SILENCE);
  });
});
