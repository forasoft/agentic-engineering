// AC-01 Lobby validation, AC-03 Media blocked
const { test, expect } = require('@playwright/test');
const { randomRoom, newParticipant, ui, fillLobby, trackStates } = require('./helpers');

test.describe('AC-01 Lobby validation', () => {
  test.beforeEach(async ({ page }) => { await page.goto('/'); });

  test('AC-01 Join is disabled on an empty lobby and enabled for a valid name + room', async ({ page }) => {
    const u = ui(page);
    await expect(u.join).toBeDisabled();
    await fillLobby(page, 'Alice', 'abc-defg-hij');
    await expect(u.join).toBeEnabled();
    await expect(u.roomError).toBeHidden();
  });

  test('AC-01 display name must have 1–32 visible characters (trimmed)', async ({ page }) => {
    const u = ui(page);
    await u.room.fill('abc-defg-hij');
    const cases = [
      ['', false],
      ['   ', false],                       // only spaces: 0 visible characters
      ['A', true],                          // lower bound
      ['x'.repeat(32), true],               // upper bound
      ['x'.repeat(33), false],              // above upper bound
      ['  ' + 'y'.repeat(32) + '   ', true], // surrounding spaces don't count
      ['  ' + 'y'.repeat(33) + '  ', false],
      ['Mary Ann', true],                   // inner space is fine
    ];
    for (const [name, enabled] of cases) {
      await u.name.fill(name);
      if (enabled) await expect(u.join, `name ${JSON.stringify(name)}`).toBeEnabled();
      else await expect(u.join, `name ${JSON.stringify(name)}`).toBeDisabled();
    }
  });

  test('AC-01 room code must match abc-defg-hij; non-empty invalid code shows "Invalid room code"', async ({ page }) => {
    const u = ui(page);
    await u.name.fill('Alice');
    const invalid = [
      'abc', 'abcdefghij', 'abc-defg-hi', 'abcd-efg-hij', 'abc-defg-hijk', 'ABC-DEFG-HIJ',
      'abc-dEfg-hij', 'ab1-defg-hij', 'abc_defg_hij', 'abc-defg-hij-', 'äbc-defg-hij',
    ];
    for (const code of invalid) {
      await u.room.fill(code);
      await expect(u.join, `room ${code}`).toBeDisabled();
      await expect(u.roomError, `room ${code}`).toBeVisible();
    }
    await u.room.fill('qwe-rtyu-iop');
    await expect(u.join).toBeEnabled();
    await expect(u.roomError).toBeHidden();
    // Empty room code: disabled, but no error message.
    await u.room.fill('');
    await expect(u.join).toBeDisabled();
    await expect(u.roomError).toBeHidden();
  });

  test('AC-01 names in non-Latin scripts are accepted', async ({ page }) => {
    const u = ui(page);
    await u.room.fill('abc-defg-hij');
    for (const name of ['Zoë', 'Łukasz', 'Анна', '李雷', 'Nguyễn Văn An']) {
      await u.name.fill(name);
      await expect(u.join, `name ${name}`).toBeEnabled();
    }
  });

  // DEFECT (suspected): the app counts UTF-16 code units (String.length), not visible
  // characters. 20 emoji = 20 visible characters (within 1–32) but length 40, so Join
  // stays disabled. Remove test.fail() once fixed.
  test('AC-01 name length counts visible characters, not code units (20 emoji is valid)', async ({ page }) => {
    test.fail(true, 'App uses String.length: astral-plane characters count twice (see NOTES.md)');
    const u = ui(page);
    await u.room.fill('abc-defg-hij');
    await u.name.fill('😀'.repeat(20));
    await expect(u.join).toBeEnabled({ timeout: 2_000 });
  });

  // DEFECT (suspected): a name made only of zero-width characters has 0 visible
  // characters but trim() does not remove U+200B, so Join is enabled.
  test('AC-01 a name of only zero-width characters is not valid', async ({ page }) => {
    test.fail(true, 'trim() does not strip U+200B ZERO WIDTH SPACE (see NOTES.md)');
    const u = ui(page);
    await u.room.fill('abc-defg-hij');
    await u.name.fill('\u200B\u200B');
    await expect(u.join).toBeDisabled({ timeout: 2_000 });
  });

  test('AC-01 valid room but missing name keeps Join disabled', async ({ page }) => {
    const u = ui(page);
    await u.room.fill('abc-defg-hij');
    await expect(u.join).toBeDisabled();
    await expect(u.roomError).toBeHidden();
  });

  test('AC-01 ?room= URL parameter pre-fills the room code', async ({ page }) => {
    const room = randomRoom();
    await page.goto(`/?room=${room}`);
    const u = ui(page);
    await expect(u.room).toHaveValue(room);
    await expect(u.roomError).toBeHidden();
    await expect(u.join).toBeDisabled(); // still needs a name
    await u.name.fill('Bob');
    await expect(u.join).toBeEnabled();
  });

  test('AC-01 invalid ?room= parameter is pre-filled and flagged', async ({ page }) => {
    await page.goto('/?room=not-a-room');
    const u = ui(page);
    await expect(u.room).toHaveValue('not-a-room');
    await expect(u.roomError).toBeVisible();
    await u.name.fill('Bob');
    await expect(u.join).toBeDisabled();
  });
});

test.describe('AC-03 Media blocked', () => {
  const variants = [
    { title: 'camera and microphone denied', permissions: [] },
    { title: 'only camera denied', permissions: ['microphone'] },
    { title: 'only microphone denied', permissions: ['camera'] },
  ];
  for (const v of variants) {
    test(`AC-03 ${v.title}: user stays in lobby and sees "Camera or microphone is blocked"`, async ({ browser }) => {
      const { context, page } = await newParticipant(browser, { permissions: v.permissions });
      const u = ui(page);
      await page.goto('/');
      await fillLobby(page, 'Alice', randomRoom());
      await expect(u.mediaError).toBeHidden();
      await u.join.click();
      await expect(u.mediaError).toBeVisible();
      await expect(u.lobby).toBeVisible();
      await expect(u.call).toBeHidden();
      // Nothing was captured, so nothing can be left running.
      expect((await trackStates(page)).filter(t => t.readyState === 'live')).toEqual([]);
      await context.close();
    });
  }
});
