// MeetLite client: lobby, WebRTC mesh, mic/cam toggles, chat, leave.
const ROOM_RE = /^[a-z]{3}-[a-z]{4}-[a-z]{3}$/;
const MAX_CHAT = 500;
const $ = id => document.getElementById(id);
const state = { name: '', room: '', peer: '', stream: null, es: null, pcs: new Map(), names: new Map(), joinedAt: 0, timer: null };

const params = new URLSearchParams(location.search);
if (params.get('room')) $('room').value = params.get('room');

function validName() { const n = $('name').value.trim(); return n.length >= 1 && n.length <= 32; }
function validRoom() { return ROOM_RE.test($('room').value.trim()); }
function refreshJoin() {
  $('room-error').hidden = $('room').value.trim() === '' || validRoom();
  $('join').disabled = !(validName() && validRoom());
}
$('name').addEventListener('input', refreshJoin);
$('room').addEventListener('input', refreshJoin);
refreshJoin();

function initials(name) { return name.split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join(''); }

function makeTile(id, name, stream, local) {
  const tile = document.createElement('div');
  tile.className = 'tile'; tile.dataset.peer = id; tile.dataset.testid = local ? 'local-tile' : 'remote-tile';
  const v = document.createElement('video'); v.autoplay = true; v.playsInline = true; v.muted = !!local;
  if (stream) v.srcObject = stream;
  const ini = document.createElement('div'); ini.className = 'initials'; ini.textContent = initials(name); ini.hidden = true;
  const label = document.createElement('span'); label.className = 'label'; label.textContent = local ? `${name} (you)` : name;
  const muted = document.createElement('span'); muted.className = 'muted'; muted.textContent = '🔇'; muted.hidden = true;
  tile.append(v, ini, label, muted);
  $('tiles').append(tile);
  return tile;
}
function tileOf(id) { return document.querySelector(`.tile[data-peer="${id}"]`); }

function updateCount() {
  const n = 1 + state.pcs.size;
  $('count').textContent = `${n} participant${n === 1 ? '' : 's'}`;
}

async function signal(type, data, to) {
  await fetch('/send', { method: 'POST', body: JSON.stringify({ room: state.room, from: state.peer, to, type, data }) });
}

function createPc(id, name) {
  const pc = new RTCPeerConnection();
  state.pcs.set(id, pc); state.names.set(id, name);
  state.stream.getTracks().forEach(t => pc.addTrack(t, state.stream));
  pc.onicecandidate = e => { if (e.candidate) signal('ice', e.candidate, id); };
  pc.ontrack = e => {
    const tile = tileOf(id) || makeTile(id, name, null, false);
    const v = tile.querySelector('video');
    if (v.srcObject !== e.streams[0]) v.srcObject = e.streams[0];
  };
  if (!tileOf(id)) makeTile(id, name, null, false);
  updateCount();
  return pc;
}

function sendState(to) { signal('state', { mic: micOn(), cam: camOn() }, to); }
function micOn() { return state.stream.getAudioTracks().every(t => t.enabled); }
function camOn() { return state.stream.getVideoTracks().every(t => t.enabled); }

async function join() {
  state.name = $('name').value.trim(); state.room = $('room').value.trim();
  state.peer = Math.random().toString(36).slice(2, 10);
  ['media-error', 'full-error'].forEach(id => $(id).hidden = true); $('notice').textContent = '';
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: true });
  } catch (err) {
    $('media-error').hidden = false; return;
  }
  const es = new EventSource(`/events?room=${encodeURIComponent(state.room)}&peer=${state.peer}&name=${encodeURIComponent(state.name)}`);
  state.es = es;
  es.addEventListener('full', () => { es.close(); stopMedia(); $('full-error').hidden = false; });
  es.addEventListener('welcome', async e => {
    enterCall();
    for (const p of JSON.parse(e.data).peers) {
      const pc = createPc(p.id, p.name);
      await pc.setLocalDescription(await pc.createOffer());
      signal('offer', { sdp: pc.localDescription, name: state.name }, p.id);
    }
  });
  es.addEventListener('peer-joined', e => { const p = JSON.parse(e.data); createPc(p.id, p.name); });
  es.addEventListener('peer-left', e => {
    const p = JSON.parse(e.data);
    const pc = state.pcs.get(p.id); if (pc) pc.close();
    state.pcs.delete(p.id);
    const t = tileOf(p.id); if (t) t.remove();
    updateCount();
    toast(`${p.name} left`);
  });
  es.addEventListener('msg', async e => {
    const m = JSON.parse(e.data);
    if (m.type === 'offer') {
      const pc = state.pcs.get(m.from) || createPc(m.from, m.data.name);
      await pc.setRemoteDescription(m.data.sdp);
      await pc.setLocalDescription(await pc.createAnswer());
      signal('answer', { sdp: pc.localDescription }, m.from);
      sendState(m.from);
    } else if (m.type === 'answer') {
      await state.pcs.get(m.from).setRemoteDescription(m.data.sdp);
      sendState(m.from);
    } else if (m.type === 'ice') {
      const pc = state.pcs.get(m.from); if (pc) await pc.addIceCandidate(m.data).catch(() => {});
    } else if (m.type === 'state') {
      const t = tileOf(m.from); if (!t) return;
      t.querySelector('.initials').hidden = m.data.cam;
      t.querySelector('.muted').hidden = m.data.mic;
    } else if (m.type === 'chat') {
      addMessage(state.names.get(m.from), m.data.text);
    }
  });
}

function enterCall() {
  $('lobby').hidden = true; $('call').hidden = false;
  makeTile(state.peer, state.name, state.stream, true);
  state.joinedAt = Date.now();
  state.timer = setInterval(renderTimer, 250); renderTimer();
  updateCount();
}
function renderTimer() {
  const s = Math.floor((Date.now() - state.joinedAt) / 1000);
  $('timer').textContent = `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

function toast(text) { $('toast').textContent = text; }

function addMessage(name, text) {
  const li = document.createElement('li');
  const b = document.createElement('b'); b.textContent = name;
  li.append(b, document.createTextNode(`: ${text}`));
  $('messages').append(li);
}

$('chat-form').addEventListener('submit', e => {
  e.preventDefault();
  const text = $('chat-input').value;
  $('chat-error').hidden = true;
  if (text.trim() === '') return;
  if (text.length > MAX_CHAT) { $('chat-error').hidden = false; return; }
  addMessage(state.name, text);
  signal('chat', { text });
  $('chat-input').value = '';
});

$('mic').addEventListener('click', () => {
  const on = !micOn();
  state.stream.getAudioTracks().forEach(t => { t.enabled = on; });
  $('mic').textContent = on ? 'Mute' : 'Unmute';
  $('mic').setAttribute('aria-pressed', String(!on));
  tileOf(state.peer).querySelector('.muted').hidden = on;
  sendState();
});

$('cam').addEventListener('click', () => {
  const on = !camOn();
  state.stream.getVideoTracks().forEach(t => { t.enabled = on; });
  $('cam').textContent = on ? 'Stop video' : 'Start video';
  $('cam').setAttribute('aria-pressed', String(!on));
  tileOf(state.peer).querySelector('.initials').hidden = on;
  sendState();
});

function stopMedia() { if (state.stream) state.stream.getTracks().forEach(t => t.stop()); }

$('leave').addEventListener('click', () => {
  stopMedia();
  state.pcs.forEach(pc => pc.close()); state.pcs.clear();
  if (state.es) state.es.close();
  clearInterval(state.timer);
  $('tiles').innerHTML = ''; $('messages').innerHTML = '';
  $('call').hidden = true; $('lobby').hidden = false;
  $('notice').textContent = 'You left the call';
  $('mic').textContent = 'Mute'; $('mic').setAttribute('aria-pressed', 'false');
  $('cam').textContent = 'Stop video'; $('cam').setAttribute('aria-pressed', 'false');
});

$('join').addEventListener('click', join);
