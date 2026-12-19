// Hardened version of the AI-built prototype's signaling server. Changes are marked FIX-n.
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { WebSocketServer } = require('ws');

const PORT = process.env.PORT || 3000;
const INDEX = path.join(__dirname, 'public', 'index.html');
const MAX_ROOM = Number(process.env.MAX_ROOM || 6);           // FIX-1: mesh rooms need a hard cap
const MAX_MSG = 64 * 1024;                                    // FIX-2: SDP fits in 64 KB; ws default is 100 MiB
const RELAYED = new Set(['offer', 'answer', 'ice']);          // FIX-3: peers may only relay these types
const TURN_URLS = (process.env.TURN_URLS || '').split(',').filter(Boolean);
const TURN_SECRET = process.env.TURN_SECRET || '';

// FIX-4: short-lived TURN credentials (coturn "use-auth-secret" REST scheme), so UDP-blocked networks can relay.
function iceServers(id) {
  const list = [{ urls: 'stun:stun.l.google.com:19302' }];
  if (TURN_URLS.length && TURN_SECRET) {
    const username = `${Math.floor(Date.now() / 1000) + 3600}:${id}`;
    const credential = crypto.createHmac('sha1', TURN_SECRET).update(username).digest('base64');
    list.push({ urls: TURN_URLS, username, credential });
  }
  return list;
}

const server = http.createServer((req, res) => {
  fs.readFile(INDEX, (err, data) => {
    if (err) { res.writeHead(500); return res.end('Error'); }
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(data);
  });
});

const wss = new WebSocketServer({ server, maxPayload: MAX_MSG });
const rooms = new Map(); // room -> Map(id -> ws)
const send = (ws, m) => ws.readyState === 1 && ws.send(JSON.stringify(m));

wss.on('connection', (ws) => {
  let id = null, room = null, budget = 100;
  ws.isAlive = true;
  // FIX-12: without this handler, an oversized message (FIX-2) throws an unhandled 'error' and kills the process.
  // Our first hardened version had exactly that bug; the oversized-message test caught it.
  ws.on('error', () => ws.terminate());
  ws.on('pong', () => { ws.isAlive = true; });
  const refill = setInterval(() => { budget = 100; }, 1000);  // FIX-5: 100 messages per second per socket

  ws.on('message', (raw) => {
    if (--budget < 0) return ws.close(1008, 'rate limit');
    let msg;
    try { msg = JSON.parse(raw); } catch { return; }
    if (!msg || typeof msg !== 'object') return;
    if (msg.type === 'join' && !room) {
      const r = String(msg.room || '').slice(0, 60).toLowerCase();
      // FIX-6: the client keeps its own id, so it can rejoin after a server restart without dropping media
      id = /^[0-9a-f-]{36}$/.test(msg.id) ? msg.id : crypto.randomUUID();
      if (!rooms.has(r)) rooms.set(r, new Map());
      const peers = rooms.get(r);
      if (peers.has(id)) peers.get(id).terminate();           // stale socket of the same client
      else if (peers.size >= MAX_ROOM) return send(ws, { type: 'full', max: MAX_ROOM });
      room = r;
      ws.name = String(msg.name || 'Guest').slice(0, 40);
      const existing = [...peers].filter(([pid]) => pid !== id).map(([pid, p]) => ({ id: pid, name: p.name }));
      peers.set(id, ws);
      send(ws, { type: 'joined', id, peers: existing, iceServers: iceServers(id) });
    } else if (room && RELAYED.has(msg.type) && typeof msg.to === 'string') {
      const target = rooms.get(room)?.get(msg.to);
      // FIX-3: rebuild the message instead of spreading it, so a peer can't inject fields
      if (target) send(target, { type: msg.type, sdp: msg.sdp, candidate: msg.candidate, from: id, name: ws.name });
    }
  });

  ws.on('close', () => {
    clearInterval(refill);
    if (!room) return;
    const peers = rooms.get(room);
    if (!peers || peers.get(id) !== ws) return;
    peers.delete(id);
    for (const p of peers.values()) send(p, { type: 'left', id });
    if (!peers.size) rooms.delete(room);
  });
});

// FIX-7: drop sockets that stopped answering (closed laptops, dead Wi-Fi) so rooms don't fill with ghosts
setInterval(() => {
  for (const ws of wss.clients) {
    if (!ws.isAlive) { ws.terminate(); continue; }
    ws.isAlive = false; ws.ping();
  }
}, 15000);

server.listen(PORT, () => console.log(`Video call app running at http://localhost:${PORT}`));
