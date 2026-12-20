# MeetLite E2E suite — notes

Run with `npx playwright test` from this directory. `playwright.config.js` starts the app itself with
`node server.js` on port 4101 (`reuseExistingServer: false`, so the suite always tests this build). It uses only the
Chromium project, 2 workers and no retries.

## Setup decisions
- **Real media, real permissions.** The browser runs as `channel: 'chromium'` (full Chromium, new headless) with
  `--use-fake-device-for-media-stream`. Camera and microphone are granted or denied per browser context through
  Playwright `permissions`. getUserMedia is not stubbed anywhere.
- **One browser context per participant** (`people` fixture in `tests/helpers.js`). Every test uses its own random
  room code, so parallel tests never meet.
- **Test-only instrumentation** (`addInitScript`). This does not change the app. It records the streams that
  getUserMedia returns, so tests can check that the camera and microphone were released. It records each
  RTCPeerConnection, so tests can read WebRTC stats. It also records in-page timestamps: when Join was clicked
  and when each remote video drew its first frame.
- "Stops sending audio" is checked as user-observable silence at the receiver: inbound-rtp `totalAudioEnergy`.
  "Stops sending video" is checked as black frames at the receiver: average brightness sampled from the remote
  `<video>` through a canvas.

## Tests per AC (34 tests total)
| AC | Tests | File |
|----|------:|------|
| AC-01 Lobby validation | 8 (1 is `test.fail`, see defects) | ac01-lobby.spec.js |
| AC-02 Camera preview | 2 | ac02-preview.spec.js |
| AC-03 Media blocked | 4 (both denied, camera only, mic only, others don't see the user) | ac03-media-blocked.spec.js |
| AC-04 Two-way call | 3 | ac04-two-way.spec.js |
| AC-05 Mute | 2 (toggle round trip; someone who joins later sees the muted state) | ac05-mute.spec.js |
| AC-06 Camera off | 3 (toggle round trip; someone who joins later; initials) | ac06-camera.spec.js |
| AC-07 Chat | 5 (3-person delivery, empty/whitespace, 500/501 boundary, HTML in text, HTML in sender name) | ac07-chat.spec.js |
| AC-08 Leave | 3 | ac08-leave.spec.js |
| AC-09 Room limit | 1 (4 in the room plus a 5th person) | ac09-room-limit.spec.js |
| AC-10 Call timer | 3 (fake clock: 00:00 → mm:ss rollover; real time; each user's own join time) | ac10-timer.spec.js |

## Runs until green
- Full suite run 1: 32 passed, 1 failed (AC-04 10-second budget, see #4 below).
- Full suite run 2: all green.
- I then added the AC-01 Unicode test (`test.fail`).
- Runs 3, 4 and 5 (`npx playwright test --repeat-each=1`): three in a row, all green, 34 passed (one of them is
  the expected failure). Wall time was 1.7–3.0 min per run on this 2-vCPU machine.
- So 2 full runs were needed for the first green, and 5 full runs in total.
- Before the first full run I also ran a spike and single files.

## Failures hit while stabilising, and fixes
1. **getUserMedia failed with `NotSupportedError`.** The default headless shell has no permission UI.
   `--use-fake-ui-for-media-stream` fixes that, but it grants everything and ignores context permissions.
   That makes AC-03 "camera only" and "mic only" impossible to test; `=deny` only denies both.
   Fix: switch to `channel: 'chromium'`, which honours per-context permissions.
2. **The muted-audio check expected 0 energy, but the receiver got ~2e-9** (comfort noise). Fix: use thresholds.
   Silence is < 1e-4 and audible is > 0.01. The fake microphone gives about 0.3 per second.
3. **The 3-person chat test timed out at 60 s.** The box is CPU-starved, and every Playwright action took
   0.4–0.7 s with 2–3 video encoders running. Fix: raise the global timeout to 90 s and mark the 3-person and
   5-person tests `test.slow()`. I deliberately did not add retries.
4. **The AC-04 "within 10 s" check failed in full run 1.** The budget was measured on the test-runner clock,
   so the runner's own latency under load counted against the app. Fix: measure inside the browsers, from the
   Join click to the first decoded remote frame (`requestVideoFrameCallback`). Locally this is well under 1 s.
5. **A false-pass risk, not a failure.** In "muted before the other person joins", zero audio energy would also
   be true if no audio flowed at all. Fix: first require that the video plays and that audio RTP packets
   arrive, then assert silence.
6. Selectors use roles or text where the UI offers them (buttons, error texts, labels). Tiles use the app's
   `data-testid` (local-tile / remote-tile). The mute icon and initials use their `.muted` and `.initials`
   classes, because they have no accessible name.

## Clauses not (fully) automated, and caveats
- **"Live camera video"** uses Chromium's synthetic camera and microphone. It does not cover real devices,
  OS-level camera indicators or device-switching.
- **"Stops sending" in AC-05 and AC-06.** The app disables the tracks (`track.enabled = false`), so RTP keeps
  flowing as silence and black frames. The suite checks what the other person gets: silence, black video and
  the icon or initials. If the AC means "no packets at all", the app would not meet it, and that is a product
  decision.
- **"Camera not left running" in AC-08 and AC-09** is checked as every captured MediaStreamTrack being `ended`.
  The OS camera LED is not observable.
- **AC-03:** only permission denial is covered. "No device" and "device busy" (NotFound / NotReadable) are not
  simulated.
- **AC-09:** two people racing for the 4th seat at the same moment is not tested.
- **AC-10:** the format for 100 minutes or more is not specified. The app shows "100:00", which is not asserted.
- **Negative "nothing happened" checks** use a short fixed wait. Examples: a blocked user does not appear to
  others, and different rooms are isolated. Where possible I used a sentinel message instead: empty, whitespace
  and too-long chat.

## Suspected app defects / risks
- **AC-01 (marked `test.fail`).** Name length is validated with `String.length`, which counts UTF-16 code units,
  not visible characters. A name of 20 emoji (20 visible characters) keeps Join disabled. The server's
  `slice(0, 32)` can also split a surrogate pair. AC-07's 500-character limit has the same counting issue; that
  one is not marked.
- **Risk, never observed failing.** Signalling messages are separate `fetch` POSTs. An ICE candidate can reach
  the peer before the offer or answer, and the app then silently drops it (`addIceCandidate(...).catch(() => {})`).
  On localhost the call still connects. On real networks this could cause occasional failures to connect.
