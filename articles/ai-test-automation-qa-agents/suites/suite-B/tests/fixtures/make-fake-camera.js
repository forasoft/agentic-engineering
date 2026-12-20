// Generates a small Y4M clip used as Chromium's fake camera (--use-file-for-fake-video-capture).
// 160x120 @15fps instead of the default 640x480 fake device keeps WebRTC encode/decode cheap,
// which matters when 4–5 participants run on a 2-core CI box. The clip is mid-grey with a
// bright square moving across it, so frames are never black and change every frame.
const fs = require('fs');
const path = require('path');

const W = 160, H = 120, FPS = 15, FRAMES = 30;

function build(file) {
  const header = Buffer.from(`YUV4MPEG2 W${W} H${H} F${FPS}:1 Ip A1:1 C420jpeg\n`);
  const parts = [header];
  for (let f = 0; f < FRAMES; f++) {
    const y = Buffer.alloc(W * H, 110);
    const x0 = Math.floor((f / FRAMES) * (W - 40));
    for (let r = 40; r < 80; r++) for (let c = x0; c < x0 + 40; c++) y[r * W + c] = 235;
    const u = Buffer.alloc((W / 2) * (H / 2), 90);
    const v = Buffer.alloc((W / 2) * (H / 2), 150);
    parts.push(Buffer.from('FRAME\n'), y, u, v);
  }
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, Buffer.concat(parts));
}

function ensureFakeCamera(file = path.join(__dirname, 'fake-camera.y4m')) {
  if (!fs.existsSync(file)) build(file);
  return file;
}

module.exports = { ensureFakeCamera };
if (require.main === module) console.log(ensureFakeCamera());
