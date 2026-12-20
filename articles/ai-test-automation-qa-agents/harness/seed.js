// Build one copy of the app per seeded regression. Each patch must match exactly once.
const fs = require('fs'); const path = require('path');
const [,, appDir, outDir] = process.argv;
const bugs = JSON.parse(fs.readFileSync(path.join(__dirname, 'bugs.json'), 'utf8'));
fs.rmSync(outDir, { recursive: true, force: true });
for (const b of bugs) {
  const dst = path.join(outDir, b.id);
  fs.cpSync(appDir, dst, { recursive: true });
  for (const [file, find, repl] of b.patches) {
    const p = path.join(dst, file); const src = fs.readFileSync(p, 'utf8');
    const n = src.split(find).length - 1;
    if (n !== 1) throw new Error(`${b.id}: patch matched ${n} times in ${file}`);
    fs.writeFileSync(p, src.replace(find, () => repl));
  }
  console.log('built', b.id, '-', b.title);
}
