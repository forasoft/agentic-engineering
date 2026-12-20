// AC-07 Chat
const { test, expect } = require('@playwright/test');
const { randomRoom, newParticipant, joinCall } = require('./helpers');

async function trio(browser) {
  const room = randomRoom();
  const ps = [];
  for (const name of ['Alice', 'Bob', 'Carol']) {
    const p = await newParticipant(browser);
    p.ui = await joinCall(p.page, name, room);
    ps.push(p);
  }
  for (const p of ps) await expect(p.ui.count).toHaveText('3 participants');
  return { ps, close: () => Promise.all(ps.map(p => p.context.close())) };
}

async function send(u, text) {
  await u.chatInput.fill(text);
  await u.send.click();
}

test.describe('AC-07 Chat', () => {
  test('AC-07 a message appears for everyone in the room as "<sender>: <text>"', async ({ browser }) => {
    const { ps: [a, b, c], close } = await trio(browser);
    await send(a.ui, 'Hello everyone');
    for (const p of [a, b, c]) await expect(p.ui.messages).toHaveText(['Alice: Hello everyone']);
    await send(b.ui, 'Hi Alice');
    for (const p of [a, b, c]) await expect(p.ui.messages).toHaveText(['Alice: Hello everyone', 'Bob: Hi Alice']);
    await expect(a.ui.chatInput).toHaveValue('');
    await close();
  });

  test('AC-07 empty and whitespace-only messages are not sent', async ({ browser }) => {
    const { ps: [a, b], close } = await trio(browser);
    await send(a.ui, '');
    await send(a.ui, '    ');
    await send(a.ui, ' \t ');
    await send(a.ui, 'marker'); // proves delivery is working; nothing before it
    await expect(b.ui.messages).toHaveText(['Alice: marker']);
    await expect(a.ui.messages).toHaveText(['Alice: marker']);
    await expect(a.ui.chatError).toBeHidden();
    await close();
  });

  test('AC-07 a 500-character message is sent; 501 characters is rejected with "Message too long"', async ({ browser }) => {
    const { ps: [a, b], close } = await trio(browser);
    const ok = 'a'.repeat(500);
    await send(a.ui, ok);
    await expect(b.ui.messages).toHaveText([`Alice: ${ok}`]);
    await expect(a.ui.chatError).toBeHidden();

    await send(a.ui, 'b'.repeat(501));
    await expect(a.ui.chatError).toBeVisible();
    await send(a.ui, 'marker');
    await expect(b.ui.messages).toHaveText([`Alice: ${ok}`, 'Alice: marker']);
    await expect(a.ui.messages).toHaveText([`Alice: ${ok}`, 'Alice: marker']);
    await close();
  });

  // DEFECT (suspected): the 500 limit is checked with String.length (UTF-16 code units).
  // 300 emoji = 300 characters, yet it is rejected as "Message too long".
  test('AC-07 limit counts characters: 300 emoji (300 characters) is sent', async ({ browser }) => {
    test.fail(true, 'App uses String.length: each emoji counts as 2 (see NOTES.md)');
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice', room);
    const ub = await joinCall(b.page, 'Bob', room);
    await expect(ub.count).toHaveText('2 participants');
    const text = '👍'.repeat(300);
    await send(ua, text);
    await expect(ua.chatError).toBeHidden();
    await expect(ub.messages).toHaveText([`Alice: ${text}`], { timeout: 5_000 });
    await a.context.close();
    await b.context.close();
  });

  test('AC-07 message text is rendered as plain text, never as HTML', async ({ browser }) => {
    const { ps: [a, b], close } = await trio(browser);
    for (const p of [a, b]) {
      p.dialogs = [];
      p.page.on('dialog', d => { p.dialogs.push(d.message()); d.dismiss(); });
      await p.page.evaluate(() => { window.__xss = 0; });
    }
    const payloads = [
      '<img src=x onerror="window.__xss++;alert(1)">',
      '<b>bold</b> & <i>it</i>',
      '<script>window.__xss++</script>',
    ];
    for (const t of payloads) await send(a.ui, t);
    for (const p of [a, b]) {
      await expect(p.ui.messages).toHaveText(payloads.map(t => `Alice: ${t}`));
      await expect(p.page.locator('#messages img, #messages i, #messages script')).toHaveCount(0);
      // Only the sender-name <b> per message, never one from the payload.
      await expect(p.page.locator('#messages b')).toHaveCount(payloads.length);
      expect(await p.page.evaluate(() => window.__xss)).toBe(0);
      expect(p.dialogs).toEqual([]);
    }
    await close();
  });

  test('AC-07 messages do not leak to other rooms', async ({ browser }) => {
    const room = randomRoom();
    const a = await newParticipant(browser);
    const b = await newParticipant(browser);
    const x = await newParticipant(browser);
    const ua = await joinCall(a.page, 'Alice', room);
    const ub = await joinCall(b.page, 'Bob', room);
    const ux = await joinCall(x.page, 'Xavier', randomRoom());
    await expect(ub.count).toHaveText('2 participants');
    await send(ua, 'private');
    await expect(ub.messages).toHaveText(['Alice: private']);
    await x.page.waitForTimeout(1000);
    await expect(ux.messages).toHaveCount(0);
    await Promise.all([a, b, x].map(p => p.context.close()));
  });
});
