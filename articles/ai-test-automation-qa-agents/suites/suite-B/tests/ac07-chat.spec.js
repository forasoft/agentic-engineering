const { test, expect } = require('@playwright/test');
const { joinedUser, roomCode } = require('./helpers');

const chat = page => ({
  input: page.locator('#chat-input'),
  send: page.getByRole('button', { name: 'Send' }),
  messages: page.locator('#messages li'),
  error: page.getByText('Message too long'),
});

async function threeInRoom(browser) {
  const room = roomCode();
  const alice = await joinedUser(browser, 'Alice', room);
  const bob = await joinedUser(browser, 'Bob', room);
  const carol = await joinedUser(browser, 'Carol', room);
  for (const u of [alice, bob, carol]) await expect(u.page.locator('#count')).toHaveText('3 participants');
  return [alice, bob, carol];
}

test.describe('AC-07 Chat', () => {
  let users;
  test.beforeEach(async ({ browser }) => { users = await threeInRoom(browser); });
  test.afterEach(async () => { for (const u of users) await u.context.close(); });

  test('AC-07 a message appears for everyone in the room as "<sender>: <text>"', async () => {
    const [alice, bob, carol] = users;
    await chat(alice.page).input.fill('Hello team');
    await chat(alice.page).send.click();
    for (const u of users) await expect(chat(u.page).messages).toHaveText(['Alice: Hello team']);
    await expect(chat(alice.page).input).toHaveValue('');

    await chat(bob.page).input.fill('Hi Alice');
    await chat(bob.page).input.press('Enter');
    for (const u of users) await expect(chat(u.page).messages).toHaveText(['Alice: Hello team', 'Bob: Hi Alice']);
    void carol;
  });

  test('AC-07 empty and whitespace-only messages are not sent', async () => {
    const [alice, bob] = users;
    const c = chat(alice.page);
    await c.send.click();
    await c.input.fill('   ');
    await c.send.click();
    await c.input.fill('\t \t');
    await c.input.press('Enter');
    // Sentinel: a following valid message must be the only one anybody received.
    await c.input.fill('sentinel');
    await c.send.click();
    for (const u of users) await expect(chat(u.page).messages).toHaveText(['Alice: sentinel']);
    void bob;
  });

  test('AC-07 a 500-character message is sent; 501 characters is rejected with "Message too long"', async () => {
    const [alice] = users;
    const c = chat(alice.page);
    const ok = 'a'.repeat(500);
    const tooLong = 'b'.repeat(501);

    await c.input.fill(tooLong);
    await c.send.click();
    await expect(c.error).toBeVisible();
    for (const u of users.slice(1)) await expect(chat(u.page).error).toBeHidden();

    await c.input.fill(ok);
    await c.send.click();
    for (const u of users) await expect(chat(u.page).messages).toHaveText([`Alice: ${ok}`]);
  });

  test('AC-07 message text is shown as plain text, never interpreted as HTML', async () => {
    const [alice] = users;
    const payload = '<img src=x onerror="window.__pwned=1"><b>bold</b> & <script>window.__pwned=2</script>';
    await chat(alice.page).input.fill(payload);
    await chat(alice.page).send.click();
    for (const u of users) {
      await expect(chat(u.page).messages).toHaveText([`Alice: ${payload}`]);
      await expect(u.page.locator('#messages img, #messages script, #messages li > b > b, #messages li b + b')).toHaveCount(0);
      expect(await u.page.evaluate(() => window.__pwned)).toBeUndefined();
    }
  });
});
