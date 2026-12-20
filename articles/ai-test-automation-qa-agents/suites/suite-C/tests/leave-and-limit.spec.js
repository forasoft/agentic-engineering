// AC-08 Leave, AC-09 Room limit
const { test, expect } = require('@playwright/test');
const { randomRoom, newParticipant, joinCall, fillLobby, ui, trackStates } = require('./helpers');

test.describe('AC-08 Leave', () => {
  test('AC-08 leaving stops camera+mic and returns to the lobby with "You left the call"', async ({ browser }) => {
    const { context, page } = await newParticipant(browser);
    const u = await joinCall(page, 'Alice', randomRoom());
    expect((await trackStates(page)).map(t => t.readyState)).toEqual(['live', 'live']);
    await u.leave.click();
    await expect(u.lobby).toBeVisible();
    await expect(u.call).toBeHidden();
    await expect(u.notice).toHaveText('You left the call');
    const tracks = await trackStates(page);
    expect(tracks.map(t => t.kind).sort()).toEqual(['audio', 'video']);
    expect(tracks.every(t => t.readyState === 'ended')).toBe(true);
    await context.close();
  });

  test('AC-08 others see the tile disappear, the count drop and "<name> left"', async ({ browser }) => {
    const room = randomRoom();
    const ps = [];
    for (const name of ['Alice', 'Bob', 'Carol']) {
      const p = await newParticipant(browser);
      p.ui = await joinCall(p.page, name, room);
      ps.push(p);
    }
    const [a, b, c] = ps;
    for (const p of ps) await expect(p.ui.count).toHaveText('3 participants');
    await expect(b.ui.remoteTile('Alice')).toBeVisible();

    await a.ui.leave.click();
    for (const p of [b, c]) {
      await expect(p.ui.remoteTile('Alice')).toHaveCount(0);
      await expect(p.ui.remoteTiles).toHaveCount(1);
      await expect(p.ui.count).toHaveText('2 participants');
      await expect(p.ui.toast).toHaveText('Alice left');
    }
    await b.ui.leave.click();
    await expect(c.ui.remoteTiles).toHaveCount(0);
    await expect(c.ui.count).toHaveText('1 participant');
    await expect(c.ui.toast).toHaveText('Bob left');
    await Promise.all(ps.map(p => p.context.close()));
  });

  test('AC-08 closing the tab is also seen as leaving by the others', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    await joinCall(a.page, 'Alice', room);
    const ub = await joinCall(b.page, 'Bob', room);
    await expect(ub.count).toHaveText('2 participants');
    await a.page.close();
    await expect(ub.remoteTiles).toHaveCount(0);
    await expect(ub.count).toHaveText('1 participant');
    await expect(ub.toast).toHaveText('Alice left');
    await a.context.close();
    await b.context.close();
  });

  test('AC-08 after leaving, the user can rejoin with a fresh call state', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice', room);
    const ub = await joinCall(b.page, 'Bob', room);
    await ua.mic.click();
    await ua.cam.click();
    await ua.leave.click();
    await expect(ub.count).toHaveText('1 participant');
    await ua.join.click();
    await expect(ua.call).toBeVisible();
    await expect(ua.mic).toHaveText('Mute');
    await expect(ua.cam).toHaveText('Stop video');
    await expect(ua.localTile).toHaveCount(1);
    await expect(ua.remoteTile('Bob')).toBeVisible();
    await expect(ua.count).toHaveText('2 participants');
    await expect(ub.count).toHaveText('2 participants');
    await expect(ub.remoteTile('Alice').locator('.muted')).toBeHidden();
    await a.context.close();
    await b.context.close();
  });
});

test.describe('AC-09 Room limit', () => {
  test('AC-09 a fifth person stays in the lobby with "Room is full" and their camera is not left running', async ({ browser }) => {
    test.setTimeout(180_000); // five browser contexts on a 2-core box
    const room = randomRoom();
    const ps = [];
    for (const name of ['P1', 'P2', 'P3', 'P4']) {
      const p = await newParticipant(browser);
      p.ui = await joinCall(p.page, name, room);
      ps.push(p);
    }
    for (const p of ps) await expect(p.ui.count).toHaveText('4 participants');

    const fifth = await newParticipant(browser);
    const u = ui(fifth.page);
    await fifth.page.goto('/');
    await fillLobby(fifth.page, 'P5', room);
    await u.join.click();
    await expect(u.fullError).toBeVisible();
    await expect(u.lobby).toBeVisible();
    await expect(u.call).toBeHidden();
    // Camera/mic were opened to try joining; they must all be stopped again.
    await expect.poll(async () => (await trackStates(fifth.page)).map(t => t.readyState)).toEqual(['ended', 'ended']);

    // The four participants are not disturbed.
    await fifth.page.waitForTimeout(1000);
    for (const p of ps) {
      await expect(p.ui.count).toHaveText('4 participants');
      await expect(p.ui.remoteTiles).toHaveCount(3);
      await expect(p.ui.remoteTile('P5')).toHaveCount(0);
    }
    await Promise.all([...ps, fifth].map(p => p.context.close()));
  });

  test('AC-09 once someone leaves a full room, a new person can join', async ({ browser }) => {
    test.setTimeout(180_000); // five browser contexts on a 2-core box
    const room = randomRoom();
    const ps = [];
    for (const name of ['P1', 'P2', 'P3', 'P4']) {
      const p = await newParticipant(browser);
      p.ui = await joinCall(p.page, name, room);
      ps.push(p);
    }
    await expect(ps[0].ui.count).toHaveText('4 participants');
    await ps[3].ui.leave.click();
    await expect(ps[0].ui.count).toHaveText('3 participants');
    const fifth = await newParticipant(browser);
    const u = await joinCall(fifth.page, 'P5', room);
    await expect(u.count).toHaveText('4 participants');
    await expect(u.fullError).toBeHidden();
    await Promise.all([...ps, fifth].map(p => p.context.close()));
  });
});
