// AC-04 Two-way call.
const { test, expect, roomCode, joinCall, remoteTiles, remoteTile, participantCount, expectVideoPlaying, videoBrightness } = require('./helpers');

test.describe('AC-04 Two-way call', () => {
  test('AC-04 two people see each other\'s live, named video within 10 s and "2 participants"', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.add();

    await joinCall(bob, 'Bob', room);

    const aliceAtBob = remoteTile(bob, 'Alice');
    const bobAtAlice = remoteTile(alice, 'Bob');
    await expectVideoPlaying(aliceAtBob, 20_000);
    await expectVideoPlaying(bobAtAlice, 20_000);

    // "within 10 seconds" is measured inside the browsers (Join click -> first decoded remote frame), so the
    // test runner's own latency on a loaded CI machine does not count against the app.
    const joinedAt = await bob.evaluate(() => window.__joinClickedAt);
    const aliceSeenAt = await bob.evaluate(() => window.__firstRemoteFrameAt['Alice']);
    const bobSeenAt = await alice.evaluate(() => window.__firstRemoteFrameAt['Bob']);
    expect(aliceSeenAt - joinedAt, 'Bob sees Alice within 10 s').toBeLessThan(10_000);
    expect(bobSeenAt - joinedAt, 'Alice sees Bob within 10 s').toBeLessThan(10_000);
    test.info().annotations.push({ type: 'time-to-video', description: `Bob→Alice ${aliceSeenAt - joinedAt} ms, Alice→Bob ${bobSeenAt - joinedAt} ms` });

    await expect(remoteTiles(bob)).toHaveCount(1);
    await expect(remoteTiles(alice)).toHaveCount(1);
    await expect(aliceAtBob.locator('.label')).toHaveText('Alice');
    await expect(bobAtAlice.locator('.label')).toHaveText('Bob');
    await expect(participantCount(alice)).toHaveText('2 participants');
    await expect(participantCount(bob)).toHaveText('2 participants');

    // The remote picture is a real camera image, not a black placeholder.
    expect(await videoBrightness(aliceAtBob)).toBeGreaterThan(20);
    expect(await videoBrightness(bobAtAlice)).toBeGreaterThan(20);
  });

  test('AC-04 header reads "1 participant" while alone and updates for the first person when the second joins', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    await expect(participantCount(alice)).toHaveText('1 participant');
    await people.join('Bob', room);
    await expect(participantCount(alice)).toHaveText('2 participants');
  });

  test('AC-04 people in different rooms do not see each other', async ({ people }) => {
    const alice = await people.join('Alice', roomCode());
    const bob = await people.join('Bob', roomCode());
    await alice.waitForTimeout(1000);
    await expect(participantCount(alice)).toHaveText('1 participant');
    await expect(participantCount(bob)).toHaveText('1 participant');
    await expect(remoteTiles(alice)).toHaveCount(0);
  });
});
