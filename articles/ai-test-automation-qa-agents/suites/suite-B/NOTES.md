# MeetLite e2e suite — notes

Run with `npx playwright test` from this directory. `playwright.config.js` starts `node server.js` on
port 4201 itself (`webServer`, `reuseExistingServer: false`), so if something else is already on
4201 the run stops with an error instead of testing the wrong server. Only the Chromium project is
configured.

## Layout

| File | Purpose |
|---|---|
| `playwright.config.js` | Chromium (`channel: 'chromium'`), fake media flags, webServer on 4201, 1 worker |
| `tests/helpers.js` | room codes, user/context factory, join helper, live-video / audio-energy / track-state probes |
| `tests/fixtures/make-fake-camera.js` | generates `fake-camera.y4m` (160x120 moving square) used as the fake camera; the config regenerates it if it is missing |
| `tests/acNN-*.spec.js` | one file per acceptance criterion; every test title starts with its AC id |

## Tests per AC (41 total)

| AC | Tests | What is covered |
|---|---|---|
| AC-01 | 19 | disabled on an empty form; both fields needed; name 1/32/33 boundaries; whitespace trimming; 9 invalid room-code shapes (each a separate test); error hidden for valid or empty code; error shown while typing; `?room=` pre-fill (valid and invalid); **2 `test.fail` defects** (see below) |
| AC-02 | 2 | own tile shows live video (frames decode, `currentTime` advances, frame is not black) and "Alice (you)"; label uses the trimmed name |
| AC-03 | 4 | both denied, only camera denied, only mic denied (real permission denial, no mocking); a blocked user does not show up in the room for others |
| AC-04 | 2 | both sides get a first remote frame within 10 s, the video is live, the label is the other person's name, the header reads "2 participants"; people in other rooms are not connected |
| AC-05 | 2 | Mute changes the button to Unmute and shows the icon locally and remotely, and **received audio energy at the peer stops growing**; Unmute reverses all of it; someone who joins after the mute sees the icon |
| AC-06 | 2 | Stop video shows initials ("AS") locally and remotely, covering the tile, and **the peer receives black frames**; Start video brings back live video; single-word initials; someone who joins later sees the initials |
| AC-07 | 4 | three participants all see "Alice: …" (Send button and Enter); empty or whitespace-only messages are not sent (checked with a later sentinel message); 500 characters are sent, 501 show "Message too long" and nothing arrives; an HTML/script payload is shown as text, no element is created and no script runs, for sender and receivers |
| AC-08 | 2 | Leave ends the audio and video tracks, shows the lobby and "You left the call"; the other two see the tile go, the count drop from 3 to 2 and "Bob left", and stay connected to each other; the count drops to "1 participant" |
| AC-09 | 1 | 4 people in the room; the 5th sees "Room is full", stays in the lobby, all of their tracks end, members still show 4 and no ghost tile, and the 5th has still not joined 4 s later (no EventSource auto-reconnect) |
| AC-10 | 3 | with a mocked clock: exactly 00:00 at join, then 00:01, 00:09, 00:11, 01:11, 10:11; a late joiner starts at 00:00 while the first user's timer is already higher; leaving and rejoining resets to 00:00 |

## Full suite runs until green

**2 full runs.** Run 1 had 3 failures (2 AC-07 chat, 1 AC-09). Run 2 was fully green after the fixes
below. Then, with no code changes except a faster clock step in AC-10, I ran
`npx playwright test --repeat-each=1` **three times in a row: all green** (41 passed each time,
including the 2 expected failures; 4.4 min, 3.0 min and 1.6 min). After that I fixed only the title
of one AC-01 test and re-ran that file, which was green.

Before the first full run I used small throwaway probe specs (since deleted) to find out how media
behaves in this environment. Those are not counted above.

## Problems hit while stabilising, and fixes

1. **getUserMedia always failed with `NotSupportedError`.** The default Playwright Chromium is the
   *headless shell*, which rejects getUserMedia even when permissions are granted and fake devices are
   enabled. Fix: `channel: 'chromium'`, which runs full Chromium in new headless mode (it was already
   installed, so nothing was downloaded).
2. **Fake media vs. the AC-03 "blocked" scenario.** The usual recipe, `--use-fake-ui-for-media-stream`,
   auto-accepts every prompt, so "denied" could never happen. Fix: use only
   `--use-fake-device-for-media-stream` and grant `camera`/`microphone` per browser context
   (`helpers.openUser({ permissions })`). AC-03 contexts leave out one or both permissions, and
   Chromium then really answers with `NotAllowedError`. No getUserMedia mocking is needed.
3. **CPU starvation → timeouts (run 1).** The box has 2 cores and is shared with other workloads
   (load average was ~50 during run 1). With 2 workers and the default 640x480 fake camera, the
   3-person chat tests ran out of the 60 s test timeout in `beforeEach`/clicks ("waiting for element
   to be stable"), and one of the four AC-09 members did not reach the call within 10 s. Fixes:
   - a 160x120 @15 fps generated Y4M clip as the fake camera (`--use-file-for-fake-video-capture`),
     which cuts VP8 encode/decode cost by about 16x;
   - `workers: 1`, because the WebRTC tests compete with each other for CPU;
   - the join helper waits up to 20 s for the call screen;
   - `test.slow()` on the AC-05 (audio sampling) and AC-09 (5 contexts) tests.
4. **Timer race (AC-10).** Checking for "00:00" in real time breaks as soon as an assertion takes more
   than 1 s. Fix: `page.clock.install()` + `pauseAt()` before Join, then `runFor`/`fastForward`.
   `runFor(9 min)` fired the 250 ms render interval about 2,000 times and took around 20 s, so big jumps
   now use `fastForward`. For the late-joiner case only Bob's clock is mocked; Alice uses real time.
5. **Proving "stops sending" (AC-05/06) without trusting the UI.** `track.enabled = false` still sends
   RTP (silence or black frames), so packet counters are useless. Instead:
   - audio: the receiver's `inbound-rtp.totalAudioEnergy` (Chromium's fake mic beeps) grows while the
     mic is on and stays flat while muted. Checked in polled 1.5 s windows, because the jitter buffer
     needs a moment to drain after a toggle;
   - video: the mean brightness of the remote `<video>` frame drawn to a canvas is about 110 with the
     camera on and 0 with it off.
6. **Track order.** "Camera/mic released" compares the sorted `kind:readyState` list of every stream
   the app obtained, so it does not depend on the order of `getTracks()`.

Other choices:
- Every test uses a random room code, so tests never share a room.
- Negative chat checks use a later "sentinel" message instead of fixed sleeps.
- There are only two fixed waits: 1 s in the AC-04 different-rooms check and 4 s in the AC-09
  "still not joined" check. Both prove that something does *not* happen.

## Use of app internals (page.evaluate)

- `state.peer` and `state.pcs`: used to find a peer's `RTCPeerConnection` and read WebRTC stats for
  the AC-05 audio check.
- An init script wraps `navigator.mediaDevices.getUserMedia` to *record* the streams it returns
  (`window.__testStreams`). It does not change behaviour. AC-08 and AC-09 use it to check that the
  camera and mic were really released, because the headless browser has no camera indicator.
- Tiles are found by the app's own `data-testid="local-tile"` / `"remote-tile"`, then by label text.
  Lobby fields are found by their labels and buttons by their role and name. The chat input has no
  label, so it uses `#chat-input`. Visibility checks use `#call` and `#lobby`.

## App defects found (kept as `test.fail`)

Both are in AC-01 ("1–32 **visible** characters, leading/trailing spaces don't count"):

1. **Length is counted in UTF-16 code units, not visible characters.** `validName()` uses
   `String.length`. A name of 20 emoji (20 visible characters, 40 code units) keeps Join disabled.
   The same applies to any name outside the BMP, e.g. some CJK extension characters. The server also
   cuts names to 32 code units (`slice(0, 32)`), which can split a surrogate pair.
2. **A name with no visible characters is accepted.** `trim()` does not strip zero-width characters,
   so `"\u200B\u200B"` enables Join and produces an empty label in the call.

When either one is fixed, its `test.fail` will report "expected to fail but passed", which is the
signal to remove the annotation.

Observation, not filed as a defect: the room code is trimmed before validation, so `" abc-defg-hij "`
is accepted. AC-01 only defines trimming for the name, so this is a question for the spec, not a test.

## Not automated, or only partly

- **Real devices and hardware indicators** (camera LED, OS mic indicator): only fake devices are
  possible in CI. "Camera and microphone off" (AC-08/09) is checked as `MediaStreamTrack.readyState ===
  'ended'`.
- **AC-04 "within 10 seconds" on real networks**: measured on localhost with host ICE candidates
  only. No STUN/TURN, NAT or packet loss.
- **Hearing the audio**: AC-05 checks received audio energy, not that a person would hear it.
- **AC-10 above 99:59**: "mm:ss" is not defined past 99 minutes. The app would show "100:00"; this is
  not tested.
- **Other browsers**: Chromium only, as required.
- **Remote tile label for someone who joins already mid-toggle**: covered for mute and camera-off
  before join, but not for toggles that race with the offer/answer exchange.
