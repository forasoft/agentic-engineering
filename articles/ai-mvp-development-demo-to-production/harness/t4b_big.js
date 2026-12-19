// T4b. Several oversized messages at once: does the server process survive?
const L = require('./lib'); const fs = require('fs');
const WebSocket = require(require('path').join(L.PROTO, 'node_modules/ws'));
const rssMB = (pid) => { try { return Math.round(Number(fs.readFileSync(`/proc/${pid}/status`, 'utf8').match(/VmRSS:\s+(\d+)/)[1]) / 1024); } catch { return null; } };
(async () => {
  const srv = await L.startServer(3000); let exited = null; srv.on('exit', (c, s) => exited = { code: c, signal: s });
  const pad = 'A'.repeat(90 * 1024 * 1024); let peak = 0; const n = Number(process.argv[2] || 8);
  const socks = await Promise.all([...Array(n)].map(() => new Promise((r) => { const w = new WebSocket('ws://localhost:3000'); w.on('error', () => r(null)); w.on('open', () => { w.send(JSON.stringify({ type: 'join', room: 'big', name: 'x' })); r(w); }); })));
  socks.forEach((w) => w && w.send(JSON.stringify({ to: 'nobody', type: 'ice', pad })));
  for (let i = 0; i < 40; i++) { await L.sleep(250); const r = rssMB(srv.pid); if (r) peak = Math.max(peak, r); }
  const alive = await new Promise((r) => { const w = new WebSocket('ws://localhost:3000'); w.on('open', () => { w.close(); r(true); }); w.on('error', () => r(false)); });
  const out = { test: 't4b_big', messages: n, size_mb: 90, server_peak_rss_mb: peak, server_alive_after: alive, exited };
  console.log(JSON.stringify(out)); fs.writeFileSync(__dirname + '/../results/' + (process.env.OUT || 't4b_big') + '.json', JSON.stringify(out, null, 1));
  srv.kill(); process.exit(0);
})();
