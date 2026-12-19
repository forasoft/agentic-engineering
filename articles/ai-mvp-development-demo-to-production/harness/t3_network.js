// T3. Networks that aren't the founder's laptop.
//  a) UDP blocked (typical strict corporate or hotel Wi-Fi): Chromium is told not to use non-proxied UDP.
//     With no TURN server in the app's ICE config there is nothing left to connect through.
//  b) Opened by IP over plain HTTP, the way a teammate on the office network would open it.
//  c) The signaling server restarts mid-call (a deploy, a crash, a cloud host recycling the process).
const L = require('./lib');
const fs = require('fs');
const IP = process.env.LAN_IP || require('os').networkInterfaces().eth0?.[0]?.address || '192.0.2.2';

async function pair(browser, url, room, waitMs) {
  const a = await L.join(browser, url, room, 'Alice');
  const b = await L.join(browser, url, room, 'Bob');
  const t0 = Date.now();
  let ok = false;
  while (Date.now() - t0 < waitMs) {
    if ((await L.playingRemote(a)) === 1 && (await L.playingRemote(b)) === 1) { ok = true; break; }
    await L.sleep(250);
  }
  return { a, b, ok, ms: Date.now() - t0 };
}

(async () => {
  const out = { test: 't3_network', ip: IP };
  let srv = await L.startServer(3000);

  // a) UDP blocked, 5 tries, 30 s each
  {
    const browser = await L.launch(process.env.UDP_FLAG ? ['--force-webrtc-ip-handling-policy=disable_non_proxied_udp'] : []);
    const tries = [];
    for (let i = 0; i < 5; i++) {
      const r = await pair(browser, 'http://localhost:3000', 'udp-' + i, 30000);
      tries.push({ ok: r.ok, states: await L.pcStates(r.a), err: await L.errText(r.a),
        tiles: await r.a.evaluate(() => document.querySelectorAll('.tile').length) });
      await r.a.context().close(); await r.b.context().close();
    }
    out.udp_blocked = { connected: tries.filter((t) => t.ok).length, of: tries.length, tries };
    await browser.close();
  }

  // b) Opened by IP over HTTP
  {
    const browser = await L.launch();
    const ctx = await browser.newContext(); const p = await ctx.newPage();
    await p.goto(`http://${IP}:3000`);
    out.http_by_ip = await p.evaluate(() => ({ isSecureContext, hasMediaDevices: !!navigator.mediaDevices }));
    await p.fill('#room', 'lan'); await p.fill('#name', 'Carol'); await p.click('#join');
    await L.sleep(1500);
    out.http_by_ip.error_shown = await L.errText(p);
    await browser.close();
  }

  // c) Signaling server restart during a healthy call
  {
    const browser = await L.launch();
    const r = await pair(browser, 'http://localhost:3000', 'restart', 15000);
    const before = [await L.playingRemote(r.a), await L.playingRemote(r.b)];
    srv.kill(); await L.sleep(500);
    srv = await L.startServer(3000);
    await L.sleep(10000);
    const after = { a: await r.a.evaluate(() => ({ inCall: document.getElementById('call')?.style.display === 'flex', url: location.href, lobbyVisible: getComputedStyle(document.getElementById('lobby') || document.body).display !== 'none' })),
      remote: [await L.playingRemote(r.a), await L.playingRemote(r.b)] };
    out.server_restart = { connected_before: r.ok, remote_before: before, after_10s: after };
    await browser.close();
  }
  srv.kill();
  console.log(JSON.stringify(out, (k, v) => (k === 'tries' ? undefined : v)));
  fs.writeFileSync(__dirname + '/../results/' + (process.env.OUT || 't3_network') + '.json', JSON.stringify(out, null, 1));
})();
