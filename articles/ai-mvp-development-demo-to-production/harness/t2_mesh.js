// T2. Room size: N participants in one room. The prototype is a full mesh, so each browser
// encodes and uploads its camera once per other participant.
const L = require('./lib');
const fs = require('fs');
const { execSync } = require('child_process');

// Total CPU time (s) of all chromium processes, from /proc.
function chromeCpu() {
  const tck = Number(execSync('getconf CLK_TCK'));
  let t = 0;
  for (const pid of fs.readdirSync('/proc').filter((p) => /^\d+$/.test(p))) {
    try {
      const comm = fs.readFileSync(`/proc/${pid}/comm`, 'utf8');
      if (!/chrom|headless/i.test(comm)) continue;
      const f = fs.readFileSync(`/proc/${pid}/stat`, 'utf8').split(') ')[1].split(' ');
      t += (Number(f[11]) + Number(f[12])) / tck;
    } catch {}
  }
  return t;
}

(async () => {
  const sizes = (process.argv[2] || '2,4,6,8,10').split(',').map(Number);
  const srv = await L.startServer(3000);
  const out = { test: 't2_mesh', cores: Number(execSync('nproc')), rows: [] };
  for (const n of sizes) {
    const browser = await L.launch();
    const room = 'mesh-' + n;
    const t0 = Date.now();
    const pages = [];
    for (let i = 0; i < n; i++) pages.push(await L.join(browser, 'http://localhost:3000', room, 'P' + i));
    let full = null;
    while (Date.now() - t0 < 60000) {
      const counts = await Promise.all(pages.map(L.playingRemote));
      if (counts.every((c) => c === n - 1)) { full = Date.now() - t0; break; }
      await L.sleep(250);
    }
    await L.sleep(8000); // let bandwidth estimation ramp up
    const c0 = chromeCpu();
    const kbps = await Promise.all(pages.map((p) => L.outboundKbps(p, 10000)));
    const cpu = (chromeCpu() - c0) / 10; // cores busy on average
    const counts = await Promise.all(pages.map(L.playingRemote));
    const pcsPer = (await L.pcStates(pages[0])).filter((s) => s === 'connected').length;
    const row = { n, all_video_ms: full, remote_tiles_min: Math.min(...counts), pcs_per_browser: pcsPer,
      upload_kbps_median: kbps.sort((a, b) => a - b)[Math.floor(n / 2)], upload_kbps_min: kbps[0], upload_kbps_max: kbps[n - 1],
      cpu_cores_total: +cpu.toFixed(2), cpu_cores_per_participant: +(cpu / n).toFixed(2) };
    console.log(JSON.stringify(row));
    out.rows.push(row);
    await browser.close();
    await L.sleep(1500);
  }
  srv.kill();
  fs.writeFileSync(__dirname + '/../results/t2_mesh.json', JSON.stringify(out, null, 1));
})();
