// Drive @playwright/mcp over stdio: navigate to MeetLite, join, and read the snapshot.
const { spawn } = require('child_process');
const p = spawn('npx', ['-y', '@playwright/mcp@0.0.88', '--config', 'playwright-mcp.config.json'], { stdio: ['pipe', 'pipe', 'inherit'] });
let buf = '', id = 0; const pending = {};
p.stdout.on('data', d => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i); buf = buf.slice(i + 1); try { const m = JSON.parse(line); if (pending[m.id]) { pending[m.id](m); delete pending[m.id]; } } catch {} } });
const rpc = (method, params) => new Promise(r => { const i = ++id; pending[i] = r; p.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: i, method, params }) + '\n'); });
(async () => {
  await rpc('initialize', { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'probe', version: '1' } });
  p.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
  const tools = await rpc('tools/list', {}); console.log('tools:', tools.result.tools.length, tools.result.tools.map(t => t.name).slice(0, 25).join(','));
  const call = (name, args) => rpc('tools/call', { name, arguments: args });
  let r = await call('browser_navigate', { url: 'http://localhost:3900/?room=abc-defg-hij' });
  const fs = require('fs'); const latest = () => fs.readFileSync('mcp-output/' + fs.readdirSync('mcp-output').filter(f => f.endsWith('.yml')).sort().pop(), 'utf8');
  const s1 = latest(); console.log(s1);
  const nameRef = s1.match(/textbox "Your name" \[ref=(e\d+)\]/)[1];
  const tr = await call('browser_type', { element: 'Your name', target: nameRef, text: 'Agent QA' }); console.log('TYPE', JSON.stringify(tr).slice(0,600));
  await call('browser_snapshot', {}); const s2 = latest();
  const jref = s2.match(/button "Join call"[^\n]*\[ref=(e\d+)\]/)[1]; console.log('join ref', jref, /disabled/.test(s2.match(/button "Join call"[^\n]*/)[0]));
  r = await call('browser_click', { element: 'Join call', target: jref });
  await new Promise(r => setTimeout(r, 1500));
  r = await call('browser_evaluate', { function: '() => { const v = document.querySelector("[data-testid=local-tile] video"); return { width: v && v.videoWidth, count: document.getElementById("count").textContent }; }' });
  console.log('after join:', r.result.content[0].text.slice(0, 300));
  p.kill(); process.exit(0);
})();
