// Summarise the matrix: per suite, flaky tests on clean builds and which seeded regressions were caught.
const fs = require('fs'); const path = require('path');
const R = '/home/claude/exp/results';
const bugs = JSON.parse(fs.readFileSync(path.join(__dirname, 'bugs.json')));
function tests(file) {
  const j = JSON.parse(fs.readFileSync(file, 'utf8')); const out = [];
  const walk = s => { (s.suites || []).forEach(walk); (s.specs || []).forEach(sp => sp.tests.forEach(t => out.push({ title: sp.title, status: t.status, dur: t.results.reduce((a, r) => a + r.duration, 0) }))); };
  j.suites.forEach(walk); return { out, stats: j.stats };
}
const summary = {};
for (const s of ['run1', 'run2', 'run3']) {
  const row = { clean: [], caught: {}, failingTests: {} };
  for (const c of ['CLEAN1', 'CLEAN2', 'CLEAN3']) {
    const f = `${R}/${s}_${c}.json`; if (!fs.existsSync(f)) continue;
    const { out, stats } = tests(f);
    row.clean.push({ run: c, total: out.length, unexpected: out.filter(t => t.status === 'unexpected').map(t => t.title), secs: Math.round(stats.duration / 1000) });
  }
  for (const b of bugs) {
    const f = `${R}/${s}_${b.id}.json`; if (!fs.existsSync(f)) continue;
    let res; try { res = tests(f); } catch (e) { row.caught[b.id] = 'ERR'; continue; }
    const fails = res.out.filter(t => t.status === 'unexpected').map(t => t.title);
    row.caught[b.id] = fails.length > 0; row.failingTests[b.id] = fails;
  }
  summary[s] = row;
}
console.log(JSON.stringify(summary, null, 1));
