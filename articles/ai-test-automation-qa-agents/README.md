# AI test automation with QA agents: 3 agent-written Playwright suites vs 10 seeded regressions

Companion to the article **AI Test Automation with QA Agents** on forasoft.com:
https://www.forasoft.com/blog/article/ai-test-automation-qa-agents

Checked: 2026-12-20. MIT license (see repository root).

## What's here

| Folder | Contents |
|---|---|
| `app/` | MeetLite, a ~300-line demo video-call app: Node server with SSE signaling, real WebRTC mesh (max 4), mute/camera toggles, chat, timer, room limit. `ACCEPTANCE.md` holds the 10 acceptance criteria the agents worked from. |
| `harness/` | `bugs.json` (10 seeded regressions, one per build), `seed.js` (builds the regression variants), `oracle.js` (our reference checks: every regression observable, correct build passes), `run_matrix.sh` (each suite × correct build ×3 + each regression ×1), `analyze.js`, `oracle_results.txt`. |
| `suites/suite-A`, `suite-B`, `suite-C` | The three Playwright suites written by three independent agent sessions from `ACCEPTANCE.md` only, unchanged, with each agent's `NOTES.md` (runs until green, stabilization problems, suspected defects). Suite B generates its fake camera clip on first run (`tests/fixtures/make-fake-camera.js`). |
| `example/` | A minimal 39-line WebRTC mute test plus config: passes on the correct build, fails on regression R02. |
| `mcp/` | Playwright MCP config with fake camera/microphone and the stdio probe we used to check it (`@playwright/mcp@0.0.88`). In our sandbox we added `executablePath` for the pre-installed Chromium. |
| `bugreport/` | The failure log of R02 and the bug report an agent wrote from it without running anything. |
| `results/raw/` | Playwright JSON for all 39 matrix runs, plus `matrix.json` and the run log. `run1_R03_rerun.json` is a re-run of one regression whose first run collided with another job on the same 2-vCPU box. |

## Results (2026-12-20)

| Suite | Tests | Full runs until green | Regressions caught | False failures, 3 runs on correct build |
|---|---|---|---|---|
| A | 34 | 2 | 10/10 | 0 of 102 |
| B | 41 | 2 | 10/10 | 0 of 123 |
| C | 38 | 3 | 10/10 | 1 of 114 (audio threshold 1e-6) |

Agent: Claude Opus 5.5 as a coding subagent, three separate sessions (an example on the date; models change every few weeks). 27.7 / 30.8 / 35.3 minutes and 116,739 / 120,028 / 126,114 tokens per suite as reported by our tooling.

Environment: cloud sandbox, 2 vCPU, Linux, Node 22, Chromium 158 (new headless, `channel: 'chromium'`), `@playwright/test` 1.63.0.

## How to run

```bash
npm i -D @playwright/test@1.63.0 && npx playwright install chromium
node harness/seed.js app variants            # build the 10 regression variants
node harness/oracle.js app 3100              # reference checks on the correct build
# run one suite against one build
cp -r suites/suite-A/{playwright.config.js,tests} app/ && (cd app && npx playwright test)
```

`harness/run_matrix.sh` expects the layout we used (`agents/run1..3`, `variants/`); adjust paths if you rerun the full matrix.

## Caveats

Small app, clear criteria, one seeded bug per criterion: 30 of 30 is an upper bound, not a promise. The agents flagged emoji / zero-width name handling as defects; that's a requirement question ("visible characters"), not a seeded bug.
