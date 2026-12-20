// AC-01 Lobby validation.
const { test, expect, roomCode, lobby, fillLobby } = require('./helpers');

const VALID_ROOM = 'abc-defg-hij';
const roomError = page => page.getByText('Invalid room code');

test.describe('AC-01 Lobby validation', () => {
  test('AC-01 Join is disabled on an empty lobby and no room error is shown', async ({ people }) => {
    const page = await people.add();
    await page.goto('/');
    await expect(lobby(page).join).toBeDisabled();
    await expect(roomError(page)).toBeHidden();
  });

  test('AC-01 display name must have 1–32 visible characters (surrounding spaces do not count)', async ({ people }) => {
    const page = await people.add();
    await page.goto('/');
    const l = lobby(page);
    await l.room.fill(VALID_ROOM);

    const cases = [
      ['', false],
      ['   ', false], // whitespace only = 0 visible characters
      ['A', true],
      ['x'.repeat(32), true],
      ['x'.repeat(33), false],
      [`   ${'x'.repeat(32)}   `, true], // 32 visible + padding
      [` ${'x'.repeat(33)} `, false],
      ['  A  ', true],
      ['Ada Lovelace', true], // inner spaces are fine
    ];
    for (const [name, enabled] of cases) {
      await l.name.fill(name);
      if (enabled) await expect(l.join, `name ${JSON.stringify(name)}`).toBeEnabled();
      else await expect(l.join, `name ${JSON.stringify(name)}`).toBeDisabled();
    }
  });

  test('AC-01 room code must match abc-defg-hij; invalid non-empty codes show "Invalid room code"', async ({ people }) => {
    const page = await people.add();
    await page.goto('/');
    const l = lobby(page);
    await l.name.fill('Alice');

    const invalid = [
      'abc', 'abcdefghij', 'abc-defg-hi', 'abc-def-hij', 'abcd-defg-hij', 'abc-defgh-hij',
      'ABC-DEFG-HIJ', 'Abc-defg-hij', 'ab1-defg-hij', 'abc_defg_hij', 'abc-defg-hij-', 'abc defg hij', 'äbc-defg-hij',
    ];
    for (const code of invalid) {
      await l.room.fill(code);
      await expect(roomError(page), `room ${JSON.stringify(code)}`).toBeVisible();
      await expect(l.join, `room ${JSON.stringify(code)}`).toBeDisabled();
    }
    for (const code of [VALID_ROOM, roomCode(), 'zzz-zzzz-zzz']) {
      await l.room.fill(code);
      await expect(roomError(page), `room ${code}`).toBeHidden();
      await expect(l.join, `room ${code}`).toBeEnabled();
    }
  });

  test('AC-01 clearing the room code hides the error but keeps Join disabled', async ({ people }) => {
    const page = await people.add();
    await page.goto('/');
    const l = await fillLobby(page, 'Alice', 'abc');
    await expect(roomError(page)).toBeVisible();
    await l.room.fill('');
    await expect(roomError(page)).toBeHidden();
    await expect(l.join).toBeDisabled();
  });

  test('AC-01 both fields must be valid at the same time', async ({ people }) => {
    const page = await people.add();
    await page.goto('/');
    const l = await fillLobby(page, 'Alice', VALID_ROOM);
    await expect(l.join).toBeEnabled();
    await l.name.fill('');
    await expect(l.join).toBeDisabled();
    await l.name.fill('Alice');
    await l.room.fill('abc-defg-hiX');
    await expect(l.join).toBeDisabled();
  });

  test('AC-01 ?room= URL parameter pre-fills the room code', async ({ people }) => {
    const page = await people.add();
    const code = roomCode();
    await page.goto(`/?room=${code}`);
    const l = lobby(page);
    await expect(l.room).toHaveValue(code);
    await expect(roomError(page)).toBeHidden();
    await expect(l.join).toBeDisabled(); // name still missing
    await l.name.fill('Alice');
    await expect(l.join).toBeEnabled();
  });

  test('AC-01 an invalid ?room= value is pre-filled and flagged as invalid', async ({ people }) => {
    const page = await people.add();
    await page.goto('/?room=NOT-VALID');
    const l = lobby(page);
    await expect(l.room).toHaveValue('NOT-VALID');
    await expect(roomError(page)).toBeVisible();
    await l.name.fill('Alice');
    await expect(l.join).toBeDisabled();
  });

  test('AC-01 limit counts visible characters, not UTF-16 code units (names with emoji / non-BMP letters)', async ({ people }) => {
    // KNOWN APP DEFECT (kept as an expected failure): app.js validates with String.prototype.length, which counts
    // UTF-16 code units. Each emoji or supplementary-plane character (e.g. many CJK Ext-B names) counts as 2, so a
    // name of 20 visible emoji (length 40) keeps Join disabled although AC-01 allows up to 32 visible characters.
    test.fail(true, 'App counts UTF-16 code units instead of visible characters (see NOTES.md)');
    const page = await people.add();
    await page.goto('/');
    const l = await fillLobby(page, '😀'.repeat(20), VALID_ROOM);
    await expect(l.join).toBeEnabled({ timeout: 2_000 });
  });
});
