// T1. The demo: two people join one room on localhost. Repeated N times to measure reliability.
const L = require('./lib');
(async () => {
  const N = Number(process.argv[2] || 20);
  const srv = await L.startServer(3000);
  const browser = await L.launch();
  const runs = [];
  for (let i = 0; i < N; i++) {
    const room = 'demo-' + i;
    const t0 = Date.now();
    const a = await L.join(browser, 'http://localhost:3000', room, 'Alice');
    const b = await L.join(browser, 'http://localhost:3000', room, 'Bob');
    let ok = false, ms = null;
    while (Date.now() - t0 < 15000) {
      if ((await L.playingRemote(a)) === 1 && (await L.playingRemote(b)) === 1) { ok = true; ms = Date.now() - t0; break; }
      await L.sleep(100);
    }
    runs.push({ i, ok, ms, states: [await L.pcStates(a), await L.pcStates(b)] });
    await a.context().close(); await b.context().close();
  }
  await browser.close(); srv.kill();
  const ok = runs.filter((r) => r.ok);
  const ms = ok.map((r) => r.ms).sort((x, y) => x - y);
  const out = { test: 't1_demo', n: N, passed: ok.length, median_ms: ms[Math.floor(ms.length / 2)] || null, max_ms: ms[ms.length - 1] || null, runs };
  console.log(JSON.stringify({ ...out, runs: undefined }));
  require('fs').writeFileSync(__dirname + '/../results/' + (process.env.OUT || 't1_demo') + '.json', JSON.stringify(out, null, 1));
})();
