// AC-07 Chat.
const { test, expect, roomCode } = require('./helpers');

const messages = page => page.locator('#messages li');
const chatInput = page => page.locator('#chat-input');
const tooLong = page => page.getByText('Message too long');

async function send(page, text) {
  await chatInput(page).fill(text);
  await page.getByRole('button', { name: 'Send', exact: true }).click();
}

test.describe('AC-07 Chat', () => {
  test('AC-07 a message appears for everyone in the room as "<sender name>: <text>"', async ({ people }) => {
    test.slow(); // three participants in a WebRTC mesh
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.join('Bob', room);
    const carol = await people.join('Carol', room);
    for (const p of [alice, bob, carol]) await expect(p.locator('#count')).toHaveText('3 participants');

    await send(alice, 'Hello everyone');
    for (const p of [alice, bob, carol]) await expect(messages(p)).toHaveText(['Alice: Hello everyone']);
    await expect(chatInput(alice)).toHaveValue('');

    await send(carol, 'Hi Alice');
    for (const p of [alice, bob, carol]) await expect(messages(p)).toHaveText(['Alice: Hello everyone', 'Carol: Hi Alice']);
  });

  test('AC-07 empty and whitespace-only messages are not sent', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.join('Bob', room);
    await expect(bob.locator('#count')).toHaveText('2 participants');

    await send(alice, '');
    await send(alice, '   ');
    await send(alice, ' \t ');
    await chatInput(alice).fill('    ');
    await chatInput(alice).press('Enter');
    await expect(messages(alice)).toHaveCount(0);

    // Sentinel: a valid message sent afterwards must be the first and only one everybody sees.
    await send(alice, 'sentinel');
    await expect(messages(alice)).toHaveText(['Alice: sentinel']);
    await expect(messages(bob)).toHaveText(['Alice: sentinel']);
  });

  test('AC-07 a 500-character message is sent; 501 characters is not sent and shows "Message too long"', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.join('Bob', room);
    await expect(bob.locator('#count')).toHaveText('2 participants');
    await expect(tooLong(alice)).toBeHidden();

    const tooLongText = 'b'.repeat(501);
    await send(alice, tooLongText);
    await expect(tooLong(alice)).toBeVisible();
    await expect(messages(alice)).toHaveCount(0);

    const max = 'a'.repeat(500);
    await send(alice, max);
    await expect(messages(alice)).toHaveText([`Alice: ${max}`]);
    // Bob only ever receives the 500-character message.
    await expect(messages(bob)).toHaveText([`Alice: ${max}`]);
  });

  test('AC-07 message text is shown as plain text, never interpreted as HTML', async ({ people }) => {
    const room = roomCode();
    const alice = await people.join('Alice', room);
    const bob = await people.join('Bob', room);
    await expect(bob.locator('#count')).toHaveText('2 participants');

    const payload = '<img src=x onerror="window.__xss=1"><b>bold</b> & <script>window.__xss=2</script>';
    await send(alice, payload);
    for (const p of [alice, bob]) {
      await expect(messages(p)).toHaveText([`Alice: ${payload}`]);
      await expect(p.locator('#messages img, #messages script, #messages li > b + b')).toHaveCount(0);
      expect(await p.evaluate(() => window.__xss)).toBeUndefined();
    }
  });

  test('AC-07 a sender name containing HTML is shown as plain text', async ({ people }) => {
    const room = roomCode();
    const name = '<i>E</i><img src=x onerror=x=1>'; // 31 chars, within the 32-char name limit
    const eve = await people.join(name, room);
    const bob = await people.join('Bob', room);
    await expect(bob.locator('#count')).toHaveText('2 participants');

    await send(eve, 'hi');
    for (const p of [eve, bob]) {
      await expect(messages(p)).toHaveText([`${name}: hi`]);
      await expect(p.locator('#messages i, #messages img')).toHaveCount(0);
      expect(await p.evaluate(() => window.x)).toBeUndefined();
    }
  });
});
