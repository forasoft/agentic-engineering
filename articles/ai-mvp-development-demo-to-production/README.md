# An AI-built video call prototype vs. production checks

Companion code for the Fora Soft article **[AI MVP Development: A Demo in Hours, Production Takes Work](https://www.forasoft.com/blog/article/ai-mvp-development-demo-to-production)**.

**Checked:** 2026-12-19. License: MIT (see the repository root).

## What this is

1. **`prototype/`** — a group video call app written by a coding agent from a one-paragraph, founder-style prompt (`PROMPT.md`). It was generated on 2026-12-19 by a Claude Code subagent on a Claude Sonnet-tier model in about 30 seconds (one tool call). Files are exactly as generated: `server.js` 52 lines, `public/index.html` 148 lines. Models change every few weeks; treat the model as an example as of that date.
2. **`harness/`** — Playwright scripts that run the checks a production video app has to pass: the demo itself, room size, hostile networks, a server restart mid-call, hostile participants and oversized messages.
3. **`hardened/`** — the same app after fixing what the checks found. Every change is marked `FIX-n` in the code (about 160 changed lines across two files). It is *still not* a production app: see "What the hardened version still lacks".
4. **`results/`** — raw JSON from every run used in the article.
5. **`CHECKLIST.md`** — the production-readiness checklist we use for AI-built prototypes.

## Environment

Cloud Linux sandbox, 2 vCPU (Intel Xeon 2.1 GHz), 8 GB RAM. Node.js 22.23.5, `ws` 8.23.4, Playwright 1.63.0 with Chrome for Testing 158.0.8127.107 (headless, fake camera and microphone), coturn 4.6.1. All browsers ran on the same machine, which matters for the room-size test (see Limits).

## How to run

```bash
cd prototype && npm install && cd ..
cd hardened && npm install && cd ..
cd harness && npm install
node t1_demo.js 30          # 30 two-person calls on localhost
node t2_mesh.js 2,4,6,8,10  # room sizes
node t3_network.js          # (b) opened by IP over HTTP, (c) server restart; (a) see below
node t4_server.js           # crowd, oversized message, forged messages
node t4b_big.js 8           # eight 90 MB messages at once
PROTO=../hardened node t1_demo.js 30   # same checks against the hardened version
```

Check (a), "direct UDP between peers blocked", needs root and iptables. We allowed only UDP to and from the TURN server and its relay ports and dropped everything else, then ran `t3_network.js`:

```bash
iptables -A OUTPUT -p udp --dport 3478 -j ACCEPT
iptables -A OUTPUT -p udp --sport 3478 -j ACCEPT
iptables -A OUTPUT -p udp --sport 40000:40100 --dport 40000:40100 -j ACCEPT
iptables -A OUTPUT -p udp -j DROP
# ... run, then: iptables -F OUTPUT
```

`turn/turnserver.conf` is a sandbox-only coturn config with a throwaway secret. Never deploy it.

## Results (2026-12-19)

| Check | AI prototype | Hardened |
|---|---|---|
| Two people, localhost, 30 calls | 30/30, median 563 ms to video | 30/30, median 605 ms |
| Opened by IP over plain HTTP | `Cannot read properties of undefined (reading 'getUserMedia')` | Clear message that an https:// link is needed (HTTPS itself is a deployment task) |
| Direct UDP between peers blocked, 5 calls | 0/5; remote tile stays black, no error shown | 0/5 in our sandbox, see Limits |
| Room of 4 / 6 / 8 / 10 (all on one 2-vCPU host) | all video after 2.2 s / 7.2 s / 29.6 s / never within 60 s | Rooms capped at 6 with a "room is full" message |
| Upload per participant, room of 4 | 1.59 Mbit/s (3 copies of the camera) | same; mesh is a design limit |
| Signaling server restart mid-call | both pages reload into a browser error page; call lost | call continues; signaling reconnects with the same ids |
| Participant forges a "left" message | victim's view of a third person disappears although that person is still connected | blocked by the server |
| Participant sends 200 junk offers | 200 open RTCPeerConnections in the victim's tab | socket closed by rate limit after 100; 1 open connection (the real call) |
| One 50 MB message | accepted; server RSS 99 → 247 MB | rejected (64 KB limit) |
| Eight 90 MB messages | server peak RSS 1,210 MB | peak 48 MB |
| 3,000 sockets in one room | server fine (about 89 MB RSS, join 1–3 ms); no room limit | "room is full" after 6 |

### What the agent got right

`JSON.parse` wrapped in try/catch, names rendered with `textContent` (no XSS through the name field), input length limits, and an honest hand-back note that mentioned HTTPS, a 4–6 person mesh limit and the missing TURN server. The note was correct. The code shipped without any of it.

### Our own mistake, kept on purpose

The first hardened server set `maxPayload` but had no `ws.on('error')` handler. The oversized-message test then crashed the whole process (`RangeError: Max payload size exceeded`, unhandled `error` event): the fix turned a memory problem into a one-message kill switch. `FIX-12` is the repair. This is why fixes get re-tested, not just reviewed.

## Limits — read before quoting numbers

- **One host, two vCPUs.** In the room-size test every participant's browser shared the same two cores, so CPU ran out sooner than it would on separate laptops. The upload numbers (each participant sends N−1 copies of the camera) do not depend on that.
- **TURN not verified end to end.** With direct UDP blocked, both versions failed. The hardened version receives TURN relay candidates from coturn, but in a single-host sandbox the relayed call did not complete (relay-to-relay on one IP). We don't claim the TURN fix works from this run; test it on real networks.
- **No packet loss or jitter test.** The sandbox gives no reliable way to shape traffic for the browsers' WebRTC sockets.
- **Small numbers.** 30 calls, 5 blocked-network attempts, one prototype from one prompt. A different model or prompt will produce different code. The classes of problems are what we see repeatedly; the exact numbers are from this run.

## What the hardened version still lacks

HTTPS and a domain; accounts, authentication and room access control; an SFU (for example LiveKit, mediasoup or Janus) for rooms above ~6 people; a verified TURN deployment; recording; monitoring and call-quality metrics; automated tests in CI; load tests on real devices and networks; a privacy policy and data retention rules.
