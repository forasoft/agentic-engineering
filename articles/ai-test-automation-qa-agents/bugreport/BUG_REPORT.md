# Mute shows the muted icon but the microphone audio is still sent

**Severity:** Critical. It is a privacy failure: everyone sees "muted", but the others still hear the user.

**Criterion violated:** AC-05, "Clicking Mute stops sending the user's microphone audio". The UI part of AC-05 works.

**Environment:** Nightly regression run of build 2026-12-20, Chromium 158 (new headless) with its fake microphone (a beep), @playwright/test 1.63.0, two isolated browser contexts. 2 of 34 tests failed, both in AC-05.

## Steps to reproduce
1. Run `node server.js` and open http://localhost:3000 in two browser profiles, A and B, each with a microphone.
2. Join room `abc-defg-hij` as "Alice" in A and as "Bob" in B. B hears Alice.
3. In A, click **Mute**.
4. Listen in B, or watch inbound-rtp audio `totalAudioEnergy` in B's `chrome://webrtc-internals`.
5. Variant: Alice mutes before Bob joins.

## Expected vs actual
- **Expected:** B receives silence, under 0.0001 energy per 2 s (a muted track gives about 1e-9).
- **Actual:** The button changes to "Unmute" and 🔇 appears in both A and B, yet audio keeps arriving: **0.580** energy per 2 s in the mute test and **0.689** in the late-joiner test. The test notes give about 0.3/s when unmuted, so the audio is not reduced at all.

## Evidence
- `ac05-mute.spec.js:33`: `audioEnergyDuring(bob, 2000)` stayed above 1e-4 for the full 10 s poll. Every earlier assertion passed (label, `aria-pressed`, both icons).
- `ac05-mute.spec.js:59` (late joiner): the icon showed for Bob and audio packets arrived, but the same energy assertion failed.
- How it was measured: `helpers.js` `audioEnergyDuring` takes the change in inbound-rtp `totalAudioEnergy` from `getStats()` on Bob's page over 2 s.

## Root-cause hypothesis (not confirmed)
In `public/app.js`, the Mute handler at **lines 148–155** only sets the `state.muted` flag (line 150) and updates the UI and the signalled state. It never disables the audio track. `micOn()` (**line 61**) reads only that flag. The camera handler (line 159) does set `t.enabled`. That would also explain the late-joiner failure: `createPc` (line 48) sends a still-enabled audio track to them. A likely fix is `state.stream.getAudioTracks().forEach(t => { t.enabled = on; })`, with `micOn()` read from the track.

## Not verified
- Nothing was run or reproduced; this report is based on reading the files.
- Unmute: test 1 stopped before reaching it.
- Real microphones, other browsers, and calls with 3–4 people.
- The Playwright config, which is not in this folder.

## Suggested regression check
Keep both AC-05 tests and add:
- After Mute, every audio sender on Alice has `track.enabled === false` (check `window.__pcs[*].getSenders()`).
- The same check for the late-joiner case.
- After Unmute, Bob's audio energy goes back above 0.01.
