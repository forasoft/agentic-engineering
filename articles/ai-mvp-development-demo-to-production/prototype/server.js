const http = require('http');
const fs = require('fs');
const path = require('path');
const { WebSocketServer } = require('ws');

const PORT = process.env.PORT || 3000;
const INDEX = path.join(__dirname, 'public', 'index.html');

const server = http.createServer((req, res) => {
  fs.readFile(INDEX, (err, data) => {
    if (err) { res.writeHead(500); return res.end('Error'); }
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(data);
  });
});

const wss = new WebSocketServer({ server });
const rooms = new Map(); // room -> Map(id -> ws)
let nextId = 1;

wss.on('connection', (ws) => {
  const id = String(nextId++);
  let room = null;

  ws.on('message', (raw) => {
    let msg;
    try { msg = JSON.parse(raw); } catch { return; }
    if (msg.type === 'join' && !room) {
      room = String(msg.room || '').slice(0, 60).toLowerCase();
      ws.name = String(msg.name || 'Guest').slice(0, 40);
      if (!rooms.has(room)) rooms.set(room, new Map());
      const peers = rooms.get(room);
      const existing = [...peers].map(([pid, p]) => ({ id: pid, name: p.name }));
      peers.set(id, ws);
      ws.send(JSON.stringify({ type: 'joined', id, peers: existing }));
    } else if (room && msg.to) {
      const target = rooms.get(room)?.get(msg.to);
      if (target) target.send(JSON.stringify({ ...msg, from: id, name: ws.name }));
    }
  });

  ws.on('close', () => {
    if (!room) return;
    const peers = rooms.get(room);
    if (!peers) return;
    peers.delete(id);
    for (const p of peers.values()) p.send(JSON.stringify({ type: 'left', id }));
    if (!peers.size) rooms.delete(room);
  });
});

server.listen(PORT, () => console.log(`Video call app running at http://localhost:${PORT}`));
