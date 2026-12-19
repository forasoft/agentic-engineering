# Claude Code skills for engineering teams: experiment kit

Companion code and raw data for the Fora Soft article
[Claude Code Skills for Engineering Teams: What We Measured](https://www.forasoft.com/blog/article/claude-code-skills-engineering-teams).

Checked: 2026-12-19 · ffmpeg 6.1.1 · Python 3 · agents: Claude Opus 5.5 and Claude Haiku 5.5 (an example on that date; models change every few weeks).

## What's here

| Path | What it is |
|---|---|
| `skill/ffmpeg-hls-review/` | The skill used in the test: `SKILL.md` (30 lines), `scripts/hls_lint.py` (113 lines, 9 static checks), `references/ladder.md` |
| `task/package_hls.sh` | The broken HLS packaging script with 8 seeded defects |
| `harness/score.py` | Runs a corrected script on a test file and checks the output (8 checks) |
| `harness/prompts.md` | The task prompt and how the three conditions differ |
| `results/ab_results.json` | Per-run tokens, tool calls, time, defects found (9 runs) |
| `results/results_score.jsonl` | Output checks for every corrected script |
| `results/fixed_scripts/` | The 9 corrected scripts the agents wrote (C0 = no skill, C1 = pasted checklist, C2 = skill) |
| `results/linter_on_original.txt` | Linter output on the broken script |
| `trigger/` | Routing test: 20 requests, 4 listing variants, prompts and results |

## Seeded defects

1. `-g 50` does not divide 4 s x 30 fps = 120 frames
2. Scene-cut keyframes on (no `-sc_threshold 0`)
3. Inverted ladder: 1080p at 800k, 360p at 5000k
4. No `-maxrate` / `-bufsize`
5. Audio at 48 kHz and 44.1 kHz
6. `-var_stream_map` references `a:2`, only two audio streams mapped (the crash)
7. `-hls_segment_filename` without `%v`
8. No `-master_pl_name`

Unseeded, found by 8 of 9 agent runs: `-ar:0` / `-ar:1` address output streams 0 and 1 (video), so both are ignored.

## Run it

```bash
# test input: 12 s, 1080p30, AAC
ffmpeg -f lavfi -i testsrc2=size=1920x1080:rate=30 -f lavfi -i sine=frequency=440:sample_rate=48000 \
  -t 12 -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest task/source.mp4

# lint the broken script
python3 skill/ffmpeg-hls-review/scripts/hls_lint.py task/package_hls.sh --fps 30

# score a corrected script (put it in a folder as package_hls_fixed.sh)
mkdir -p /tmp/run && cp results/fixed_scripts/C2_1_package_hls_fixed.sh /tmp/run/package_hls_fixed.sh
SOURCE=task/source.mp4 python3 harness/score.py /tmp/run
```

To use the skill in Claude Code, copy `skill/ffmpeg-hls-review` to `.claude/skills/` in your repository or to `~/.claude/skills/`.

## Results in one table (means of 3 runs per condition)

| | C0 no skill | C1 pasted checklist | C2 skill |
|---|---|---|---|
| Seeded defects found | 8/8 every run | 8/8 every run | 8/8 every run |
| Output checks passed | 8/8 | 8/8 | 8/8 |
| Ran the linter | 0/3 | 0/3 | 3/3 |
| Restructured audio unasked | 0/3 | 3/3 | 0/3 |
| Tool calls | 11.0 | 7.0 | 10.7 |
| Wall time, s | 192 | 135 | 164 |
| Tokens per run (incl. ~58,700 runtime overhead, see results/overhead_routing_runs.json) | 71,400 | 68,300 | 72,700 |

Routing test (`trigger/results.json`): recall 10/10 in all 16 runs; false triggers 0/10 except generic name + vague description, 3 to 4 of 10.

## Limits

One task, three runs per condition, grading against our own seeded list. The linter parses a single static ffmpeg line: it crashed on a script that used a `$GOP` variable and raised a false scene-cut error on two scripts that built the command as a bash array. The routing test asks a model to choose from a listing in the same format Claude Code uses; it is not Claude Code's internal router.

License: MIT (see repository root).
