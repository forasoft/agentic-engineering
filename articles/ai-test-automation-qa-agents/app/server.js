// MeetLite demo server: static files + SSE signaling for a small WebRTC mesh (max 4 per room).
const http = require('http');
const fs = require('fs');
const path = require('path');
const PORT = Number(process.env.PORT || 3000);
const MAX_PEERS = 4;
const ROOM_RE = /^[a-z]{3}-[a-z]{4}-[a-z]{3}$/;
const rooms = new Map(); // room -> Map(peerId -> {res, name})
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' };

function send(res, event, data) { res.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`); }

const server = http.createServer((req, res) => {
  const url = new URL(req.url, `http://${req.headers.host}`);
  if (url.pathname === '/events') {
    const room = url.searchParams.get('room') || '';
    const peer = url.searchParams.get('peer') || '';
    const name = (url.searchParams.get('name') || '').slice(0, 32);
    if (!ROOM_RE.test(room) || !peer) { res.writeHead(400); return res.end('bad request'); }
    res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache', Connection: 'keep-alive' });
    if (!rooms.has(room)) rooms.set(room, new Map());
    const members = rooms.get(room);
    if (members.size >= MAX_PEERS) { send(res, 'full', {}); return res.end(); }
    send(res, 'welcome', { peers: [...members].map(([id, m]) => ({ id, name: m.name })) });
    for (const [, m] of members) send(m.res, 'peer-joined', { id: peer, name });
    members.set(peer, { res, name });
    req.on('close', () => {
      members.delete(peer);
      for (const [, m] of members) send(m.res, 'peer-left', { id: peer, name });
      if (members.size === 0) rooms.delete(room);
    });
    return;
  }
  if (url.pathname === '/send' && req.method === 'POST') {
    let body = '';
    req.on('data', c => { body += c; if (body.length > 1e6) req.destroy(); });
    req.on('end', () => {
      try {
        const msg = JSON.parse(body);
        const members = rooms.get(msg.room);
        if (!members || !members.has(msg.from)) { res.writeHead(404); return res.end(); }
        for (const [id, m] of members) {
          if (id === msg.from) continue;
          if (msg.to && msg.to !== id) continue;
          send(m.res, 'msg', { from: msg.from, type: msg.type, data: msg.data });
        }
        res.writeHead(204); res.end();
      } catch { res.writeHead(400); res.end(); }
    });
    return;
  }
  const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
  const full = path.join(__dirname, 'public', path.normalize(file));
  if (!full.startsWith(path.join(__dirname, 'public'))) { res.writeHead(403); return res.end(); }
  fs.readFile(full, (err, data) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(full)] || 'application/octet-stream' });
    res.end(data);
  });
});
server.listen(PORT, () => console.log(`MeetLite on http://localhost:${PORT}`));
