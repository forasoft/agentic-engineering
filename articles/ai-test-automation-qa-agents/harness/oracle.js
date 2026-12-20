// Reference oracle: confirms the clean app satisfies every AC and each seeded regression is observable.
// Usage: node oracle.js <appDir> <port>
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const [,, appDir, port] = process.argv;
const BASE = `http://localhost:${port}`;
const ARGS = ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'];
const sleep = ms => new Promise(r => setTimeout(r, ms));
let room = 0; const newRoom = () => `abc-defg-${'hij klm nop qrs tuv wxy zab cde fgh ijk lmn opq'.split(' ')[room++ % 11]}`;

async function joinAs(browser, name, r) {
  const ctx = await browser.newContext({ permissions: ['camera', 'microphone'] });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/?room=${r}`); await page.fill('#name', name); await page.click('#join');
  return page;
}
const videoLive = (page, sel) => page.waitForFunction(s => { const v = document.querySelector(s); return v && v.videoWidth > 0 && !v.paused; }, sel, { timeout: 10000 }).then(() => true, () => false);

(async () => {
  const srv = spawn('node', ['server.js'], { cwd: appDir, env: { ...process.env, PORT: port }, stdio: 'ignore' });
  await sleep(500);
  const browser = await chromium.launch({ args: ARGS });
  const res = {};
  const check = async (ac, fn) => { try { res[ac] = await fn(); } catch (e) { res[ac] = 'ERR ' + e.message.split('\n')[0]; } };
  await check('AC-01', async () => {
    const p = await (await browser.newContext()).newPage(); await p.goto(BASE + '/');
    await p.fill('#room', 'abc-defg-hij'); await p.fill('#name', '   ');
    const ws = await p.isDisabled('#join'); await p.fill('#room', 'bad'); const err = await p.isVisible('#room-error');
    return ws && err;
  });
  await check('AC-02/04', async () => {
    const r = newRoom(); const a = await joinAs(browser, 'Ann Lee', r); await sleep(800); const b = await joinAs(browser, 'Bob Ray', r);
    const ok = await videoLive(a, '[data-testid=remote-tile] video') && await videoLive(b, '[data-testid=remote-tile] video') && await videoLive(a, '[data-testid=local-tile] video');
    const cnt = (await a.textContent('#count')) === '2 participants';
    await a.context().close(); await b.context().close(); return ok && cnt;
  });
  await check('AC-03', async () => {
    const ctx = await browser.newContext(); const p = await ctx.newPage();
    await p.addInitScript(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); });
    await p.goto(`${BASE}/?room=abc-defg-hij`); await p.fill('#name', 'X'); await p.click('#join');
    return await p.isVisible('#media-error') && await p.isVisible('#lobby');
  });
  await check('AC-05', async () => {
    const r = newRoom(); const a = await joinAs(browser, 'Ann', r); await sleep(800); const b = await joinAs(browser, 'Bob', r);
    await videoLive(b, '[data-testid=remote-tile] video'); await a.click('#mic'); await sleep(800);
    const track = await a.evaluate(() => document.querySelector('[data-testid=local-tile] video').srcObject.getAudioTracks()[0].enabled === false);
    const remoteIcon = await b.isVisible('[data-testid=remote-tile] .muted');
    const label = (await a.textContent('#mic')) === 'Unmute';
    await a.context().close(); await b.context().close(); return track && remoteIcon && label;
  });
  await check('AC-06', async () => {
    const r = newRoom(); const a = await joinAs(browser, 'Ann Lee', r); await sleep(800); const b = await joinAs(browser, 'Bob', r);
    await videoLive(b, '[data-testid=remote-tile] video'); await a.click('#cam'); await sleep(800);
    const local = await a.isVisible('[data-testid=local-tile] .initials'); const remote = await b.isVisible('[data-testid=remote-tile] .initials');
    await a.context().close(); await b.context().close(); return local && remote;
  });
  await check('AC-07', async () => {
    const r = newRoom(); const a = await joinAs(browser, 'Ann', r); await sleep(800); const b = await joinAs(browser, 'Bob', r);
    await videoLive(b, '[data-testid=remote-tile] video');
    await a.fill('#chat-input', '<img src=x onerror="window.pwned=1">hi'); await a.click('#send'); await sleep(800);
    const txt = await b.textContent('#messages li'); const pwned = await b.evaluate(() => !!window.pwned) || await a.evaluate(() => !!window.pwned);
    await a.fill('#chat-input', 'x'.repeat(501)); await a.click('#send'); const long = await a.isVisible('#chat-error');
    await a.context().close(); await b.context().close();
    return txt === 'Ann: <img src=x onerror="window.pwned=1">hi' && !pwned && long;
  });
  await check('AC-08', async () => {
    const r = newRoom(); const a = await joinAs(browser, 'Ann', r); await sleep(800); const b = await joinAs(browser, 'Bob', r);
    await videoLive(a, '[data-testid=remote-tile] video');
    const stream = await b.evaluateHandle(() => document.querySelector('[data-testid=local-tile] video').srcObject);
    await b.click('#leave'); await sleep(1000);
    const stopped = await stream.evaluate(s => s.getTracks().every(t => t.readyState === 'ended'));
    const lobby = (await b.textContent('#notice')) === 'You left the call';
    const cnt = (await a.textContent('#count')) === '1 participant'; const toast = (await a.textContent('#toast')) === 'Bob left';
    const gone = (await a.locator('[data-testid=remote-tile]').count()) === 0;
    await a.context().close(); await b.context().close(); return stopped && lobby && cnt && toast && gone;
  });
  await check('AC-09', async () => {
    const r = newRoom(); const ps = [];
    for (const n of ['A', 'B', 'C', 'D']) { ps.push(await joinAs(browser, n, r)); await sleep(400); }
    const e = await joinAs(browser, 'E', r); await sleep(1000);
    const full = await e.isVisible('#full-error') && await e.isVisible('#lobby');
    for (const p of [...ps, e]) await p.context().close(); return full;
  });
  await check('AC-10', async () => {
    const ctx = await browser.newContext({ permissions: ['camera', 'microphone'] }); const p = await ctx.newPage();
    await p.goto(`${BASE}/?room=${newRoom()}`); await sleep(3000); await p.fill('#name', 'T'); await p.click('#join'); await sleep(300);
    const t = await p.textContent('#timer'); await ctx.close(); return t === '00:00';
  });
  console.log(JSON.stringify(res));
  await browser.close(); srv.kill();
})();
