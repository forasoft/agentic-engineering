const { test, expect } = require('@playwright/test');
const { openUser, lobby, roomCode } = require('./helpers');

const VALID_ROOM = 'abc-defg-hij';

test.describe('AC-01 Lobby validation', () => {
  let page, l;
  test.beforeEach(async ({ browser }) => {
    ({ page } = await openUser(browser));
    l = lobby(page);
  });
  test.afterEach(async () => { await page.context().close(); });

  test('AC-01 Join is disabled on an empty lobby and no error is shown', async () => {
    await expect(l.join).toBeDisabled();
    await expect(page.getByText('Invalid room code')).toBeHidden();
  });

  test('AC-01 Join enables only when both name and room code are valid', async () => {
    await l.name.fill('Alice');
    await expect(l.join).toBeDisabled();
    await l.room.fill(VALID_ROOM);
    await expect(l.join).toBeEnabled();
    await l.name.fill('');
    await expect(l.join).toBeDisabled();
    await l.name.fill('Alice');
    await l.room.fill('abc-defg-hi');
    await expect(l.join).toBeDisabled();
  });

  test('AC-01 name length boundaries: 1 and 32 characters accepted, 33 rejected', async () => {
    await l.room.fill(VALID_ROOM);
    await l.name.fill('A');
    await expect(l.join).toBeEnabled();
    await l.name.fill('x'.repeat(32));
    await expect(l.join).toBeEnabled();
    await l.name.fill('x'.repeat(33));
    await expect(l.join).toBeDisabled();
  });

  test('AC-01 leading/trailing spaces do not count towards the name', async () => {
    await l.room.fill(VALID_ROOM);
    await l.name.fill('     ');
    await expect(l.join).toBeDisabled();
    await l.name.fill('\t  \t');
    await expect(l.join).toBeDisabled();
    await l.name.fill('   ' + 'x'.repeat(32) + '   ');
    await expect(l.join).toBeEnabled();
    await l.name.fill('  ' + 'x'.repeat(33) + '  ');
    await expect(l.join).toBeDisabled();
    // inner spaces are visible characters of the name
    await l.name.fill('Ann Lee');
    await expect(l.join).toBeEnabled();
  });

  test('AC-01 non-ASCII names are counted in visible characters (20 emoji are a valid name)', async () => {
    // Known defect: app counts UTF-16 code units (String.length). Each emoji below is ONE visible
    // character but two code units, so a name of 17–32 emoji is wrongly rejected.
    test.fail(true, 'App uses String.length (UTF-16 units) instead of visible characters for the 1–32 limit');
    await l.room.fill(VALID_ROOM);
    await l.name.fill('😀'.repeat(20));
    await expect(l.join).toBeEnabled({ timeout: 2_000 });
  });

  test('AC-01 a name made only of invisible characters is not accepted', async () => {
    // Known defect: trim() does not strip zero-width characters, so a name with 0 visible
    // characters enables Join (and later shows an empty label in the call).
    test.fail(true, 'Zero-width-space-only name enables Join although it has 0 visible characters');
    await l.room.fill(VALID_ROOM);
    await l.name.fill('\u200B\u200B');
    await expect(l.join).toBeDisabled({ timeout: 2_000 });
  });

  const invalidCodes = [
    ['uppercase', 'ABC-DEFG-HIJ'],
    ['digits', 'ab1-defg-hij'],
    ['too short', 'ab-defg-hij'],
    ['too long', 'abcd-defg-hij'],
    ['wrong middle group', 'abc-def-hij'],
    ['missing dashes', 'abcdefghij'],
    ['wrong separator', 'abc_defg_hij'],
    ['extra suffix', 'abc-defg-hijk'],
    ['non-ASCII letter', 'abc-dégf-hij'],
  ];
  for (const [label, code] of invalidCodes) {
    test(`AC-01 invalid room code (${label}: "${code}") shows "Invalid room code" and keeps Join disabled`, async () => {
      await l.name.fill('Alice');
      await l.room.fill(code);
      await expect(page.getByText('Invalid room code')).toBeVisible();
      await expect(l.join).toBeDisabled();
    });
  }

  test('AC-01 error disappears for a valid code and for an empty code', async () => {
    await l.name.fill('Alice');
    await l.room.fill('abc');
    await expect(page.getByText('Invalid room code')).toBeVisible();
    await l.room.fill(VALID_ROOM);
    await expect(page.getByText('Invalid room code')).toBeHidden();
    await expect(l.join).toBeEnabled();
    await l.room.fill('x');
    await expect(page.getByText('Invalid room code')).toBeVisible();
    await l.room.fill('');
    await expect(page.getByText('Invalid room code')).toBeHidden();
    await expect(l.join).toBeDisabled();
  });

  test('AC-01 error is shown while typing, before Join is attempted', async () => {
    await l.room.pressSequentially('abc-de');
    await expect(page.getByText('Invalid room code')).toBeVisible();
    await l.room.pressSequentially('fg-hij');
    await expect(page.getByText('Invalid room code')).toBeHidden();
  });
});

test.describe('AC-01 ?room= URL parameter', () => {
  test('AC-01 ?room= pre-fills the room code; entering a name is enough to join', async ({ browser }) => {
    const code = roomCode();
    const { page, context } = await openUser(browser, { path: `/?room=${code}` });
    const l = lobby(page);
    await expect(l.room).toHaveValue(code);
    await expect(page.getByText('Invalid room code')).toBeHidden();
    await expect(l.join).toBeDisabled();
    await l.name.fill('Alice');
    await expect(l.join).toBeEnabled();
    await context.close();
  });

  test('AC-01 an invalid ?room= value is pre-filled and flagged as invalid', async ({ browser }) => {
    const { page, context } = await openUser(browser, { path: '/?room=not-a-room' });
    const l = lobby(page);
    await expect(l.room).toHaveValue('not-a-room');
    await expect(page.getByText('Invalid room code')).toBeVisible();
    await l.name.fill('Alice');
    await expect(l.join).toBeDisabled();
    await context.close();
  });
});
