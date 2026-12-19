// T4. The signaling server under load and under a hostile participant.
//  a) Many sockets in one room: join latency and message size for the next person.
//  b) One oversized message: server memory.
//  c) Forged messages from a participant: the server relays any {to, type} it gets.
//     - forged "left" for another participant: does the victim drop a healthy call?
//     - a burst of junk "offer" messages: how many RTCPeerConnections does the victim create?
const L = require('./lib');
const fs = require('fs');
const WebSocket = require(require('path').join(L.PROTO, 'node_modules/ws'));

const rssMB = (pid) => Math.round(Number(fs.readFileSync(`/proc/${pid}/status`, 'utf8').match(/VmRSS:\s+(\d+)/)[1]) / 1024);
const open = (room, name) => new Promise((res, rej) => {
  const ws = new WebSocket('ws://localhost:3000');
  ws.on('error', rej);
  ws.on('open', () => ws.send(JSON.stringify({ type: 'join', room, name })));
  ws.once('message', (m) => res({ ws, joined: JSON.parse(m), bytes: m.length }));
});

(async () => {
  const out = { test: 't4_server' };
  const srv = await L.startServer(3000);
  out.rss_idle_mb = rssMB(srv.pid);

  // a) crowd
  const crowd = [];
  for (const target of [100, 1000, 3000]) {
    while (crowd.length < target) crowd.push(await open('townhall', 'bot' + crowd.length));
    const t0 = Date.now();
    const x = await open('townhall', 'late');
    out['room_' + target] = { join_ms: Date.now() - t0, joined_msg_kb: Math.round(x.bytes / 1024), server_rss_mb: rssMB(srv.pid),
      note: 'room has no size limit; a real browser would now try to open this many peer connections' };
    x.ws.close();
  }
  crowd.forEach((c) => c.ws.close());
  await L.sleep(2000);

  // b) one 50 MB message
  {
    const before = rssMB(srv.pid);
    const c = await open('big', 'x');
    c.ws.send(JSON.stringify({ to: 'nobody', type: 'ice', pad: 'A'.repeat(50 * 1024 * 1024) }));
    await L.sleep(3000);
    out.big_message = { size_mb: 50, accepted: c.ws.readyState === 1, rss_before_mb: before, rss_after_mb: rssMB(srv.pid) };
    c.ws.close();
  }

  // c) hostile participant
  {
    const browser = await L.launch();
    const alice = await L.join(browser, 'http://localhost:3000', 'team', 'Alice');
    const bob = await L.join(browser, 'http://localhost:3000', 'team', 'Bob');
    const t0 = Date.now();
    while (Date.now() - t0 < 15000 && !((await L.playingRemote(alice)) === 1 && (await L.playingRemote(bob)) === 1)) await L.sleep(200);
    const mallory = await open('team', 'Mallory');
    const ids = mallory.joined.peers.map((p) => p.id); // [aliceId, bobId]
    const before = await L.playingRemote(alice);
    // forged "left": tell Alice that Bob has left
    mallory.ws.send(JSON.stringify({ to: ids[0], type: 'left', id: ids[1] }));
    await L.sleep(1500);
    out.forged_left = { alice_remote_tiles_before: before, alice_remote_tiles_after: await L.playingRemote(alice),
      bob_still_connected_on_his_side: (await L.pcStates(bob)).includes('connected') };
    // junk offers to Alice
    const pcsBefore = await alice.evaluate(() => window.__pcs.length);
    for (let i = 0; i < 200; i++) mallory.ws.send(JSON.stringify({ to: ids[0], type: 'offer', sdp: { type: 'offer', sdp: 'v=0 junk' } }));
    await L.sleep(4000);
    out.junk_offers = { sent: 200, alice_new_peer_connections: (await alice.evaluate(() => window.__pcs.length)) - pcsBefore,
      alice_open_peer_connections: await alice.evaluate(() => window.__pcs.filter((p) => p.connectionState !== 'closed').length) };
    mallory.ws.close();
    await browser.close();
  }
  srv.kill();
  console.log(JSON.stringify(out));
  fs.writeFileSync(__dirname + '/../results/' + (process.env.OUT || 't4_server') + '.json', JSON.stringify(out, null, 1));
  process.exit(0);
})();
