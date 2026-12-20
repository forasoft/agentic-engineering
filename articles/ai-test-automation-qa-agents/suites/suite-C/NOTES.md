# MeetLite e2e suite — notes

Run with `npx playwright test` from this directory. `playwright.config.js` starts `node server.js` on port 4301 itself and runs one project, Chromium (`channel: 'chromium'`, new headless mode).

## Layout

| File | ACs |
|---|---|
| `tests/lobby.spec.js` | AC-01, AC-03 |
| `tests/call.spec.js` | AC-02, AC-04, AC-10 |
| `tests/controls.spec.js` | AC-05, AC-06 |
| `tests/chat.spec.js` | AC-07 |
| `tests/leave-and-limit.spec.js` | AC-08, AC-09 |
| `tests/helpers.js` | participants (one browser context each), locators, media probes |

Each participant gets its own browser context, so each one is a separate "device" with its own permissions. An init script wraps `getUserMedia` and `RTCPeerConnection` so tests can see the captured tracks and the WebRTC stats without reading app internals. Each test uses a random room code, so tests never share a room.

## Tests per AC (38 total)

| AC | Tests | What is covered |
|---|---|---|
| AC-01 | 9 (2 marked `test.fail`) | Join disabled/enabled; name bounds 0/1/32/33 with spaces trimmed; 11 invalid room codes + "Invalid room code" shown and hidden (hidden when the code is empty); non-Latin names; `?room=` pre-fill (valid and invalid); **emoji name / zero-width name (suspected defects)** |
| AC-02 | 2 | Own tile plays live video (frames advance), live track, label "<name> (you)", trimmed name |
| AC-03 | 3 | Both denied, camera only denied, mic only denied → stays in lobby + message, no live tracks |
| AC-04 | 2 | Both sides see the other's live video within 10 s of the second Join (measured), label = the other person's name, "2 participants"; different rooms stay isolated |
| AC-05 | 3 | Button text, muted icon local + remote, reversal; **received audio energy drops to 0 and comes back** (WebRTC `inbound-rtp.totalAudioEnergy` at the receiver); someone who joins later sees the muted icon |
| AC-06 | 4 | Initials local + remote and reversal; **remote picture goes black and comes back** (canvas sampling of the received frame); someone who joins later sees the initials; single-word initials |
| AC-07 | 6 (1 marked `test.fail`) | "<sender>: <text>" shown for all 3 participants; empty/whitespace not sent; 500 chars sent, 501 → "Message too long" and not sent; HTML/script payloads shown as text (no elements, no alert, no script runs); no messages leak to other rooms; **300 emoji (suspected defect)** |
| AC-08 | 4 | Tracks `ended`, lobby, "You left the call"; with 3 people the tile disappears, the count drops and "<name> left" appears (twice); closing the tab counts as leaving; can rejoin with reset controls |
| AC-09 | 2 | 5th person: "Room is full", stays in lobby, both tracks `ended`, the 4 others are not affected; after one leaves, a new person can join |
| AC-10 | 3 | Real clock: mm:ss format, starts near zero, counts up; fake clock: exactly 00:00 → 00:09 → 00:59 → 01:00 → 10:05; the timer is per user (Alice at 05:00 while Bob shows 00:00) |

## Full suite runs until green

- **Run 1** (2 workers): 5 failed. Every failure was a timeout or timing problem (see items 2 and 3 below).
- **Run 2** (1 worker, fake camera at 10 fps): 2 failed (chat trio and 4+1 room-limit test timed out).
- **Run 3**: green (33 tests). I then added 5 tests (Unicode edge cases, late joiner with camera off, non-Latin names).
- **Runs 4, 5, 6**: three separate `npx playwright test --repeat-each=1` runs in a row, each with 38 passed (35 normal + 3 expected failures), about 1.7–1.8 min each.

So the suite was green from the 3rd full run, and the final suite passed three times in a row after that. Caveat: the machine is shared. Load average was about 43 on 2 cores during runs 1–2 and about 5–9 during the final three runs. The timeouts below are sized for the heavy case.

## Failures hit while stabilising, and fixes

1. **Media permissions (hardest).** The default `chromium-headless-shell` returned `NotSupportedError` from `getUserMedia` even with `permissions: ['camera','microphone']`. Adding `--use-fake-ui-for-media-stream` made it work, but that flag auto-accepts every request and ignores context permissions, so AC-03 could not be tested (even `=deny` is browser-wide and can't deny only the camera). Fix: `channel: 'chromium'` (full Chromium, new headless). It honours per-context `permissions`, so granted → works, and missing camera or mic → `NotAllowedError`. Permissions are granted per participant in `newParticipant()`, not globally.
2. **CPU starvation from parallel WebRTC.** Each participant encodes and decodes VP8 plus audio. With 2 workers on a shared 2-core box, joins took 10–30 s, and chat/AC-09 tests hit the 60 s timeout. Fix: `workers: 1`, fake camera at `fps=10`, test timeout 120 s (180 s for the 5-person AC-09 tests), expect timeout 15 s. The strict 10 s budget in AC-04 stays, because it is the requirement.
3. **Timer assertions racing the real clock.** `toHaveText(/^00:0[01]$/)` right after joining failed: under load the first assertion only resolved after the timer had reached 00:11 (it retries until timeout). Fix: freeze the page clock (`clock.install` + `pauseAt`) before joining, so 00:00 is exact. A separate real-clock test checks only "starts low and counts up". Also, `clock.runFor(9 min)` replays every 250 ms interval tick and took about 20 s; `fastForward` jumps directly.
4. Smaller fixes: `reuseExistingServer: false`, so the suite never tests some other process on 4301. AC-04's 10 s window now starts when the second person clicks Join, not after both joins finished. Locators use the visible label (`remoteTile(name)`) and role/text where possible; `data-testid` only distinguishes local and remote tiles.

## Suspected app defects (kept as `test.fail()`)

All three have the same root cause: lengths are measured with `String.length` (UTF-16 code units) and `trim()`, not visible characters.

- **AC-01, emoji names**: a name of 20 emoji (20 visible characters) is rejected, because the code checks `length <= 32` and 20 emoji have length 40.
- **AC-01, invisible names**: a name of only `U+200B` ZERO WIDTH SPACE has 0 visible characters but enables Join, because `trim()` does not strip it.
- **AC-07, emoji messages**: a 300-emoji message (300 characters) shows "Message too long". The server's `slice(0, 32)` on names has the same issue and could split a surrogate pair.

These depend on reading "visible characters" / "characters" literally. If product decides that code units are the intended measure, change the AC and delete these three tests. Every other AC behaved as specified.

## Not automated / partially automated

- **AC-05 / AC-06 "stops sending"**: the app sets `track.enabled = false`, so Chrome keeps sending RTP (silence / black frames). The tests check what a participant can observe (no audio energy, black frames received), not that the packet flow stops.
- **AC-02 / AC-04 "live video"**: uses Chromium's synthetic camera; no real hardware. Calls run over localhost only, so the 10 s budget says nothing about NAT/TURN or slow networks (the app configures no STUN/TURN servers).
- **AC-08 "camera off"**: verified as all captured tracks reaching `readyState === 'ended'`; the hardware indicator light can't be observed.
- **AC-03**: covers permission denial only. Missing devices (`NotFoundError`), a device in use by another app, and permission revoked mid-call are not covered.
- **AC-10**: the format past 99 minutes (mm becomes 3 digits) isn't specified, so it isn't tested.
- Remote audio is played by a `<video>` element; whether the user actually *hears* it (autoplay policy, speaker output) can't be checked in headless mode.
