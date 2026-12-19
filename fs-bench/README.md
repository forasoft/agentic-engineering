# FS-Bench: local LLMs on real multimedia engineering tasks

FS-Bench is a small benchmark from Fora Soft. It checks how local language models handle the kind of code we write every day: WebRTC, HLS and FFmpeg, RTSP/ONVIF cameras and video archives. Public coding benchmarks rarely test this domain, and leaderboard scores do not tell you which model to run on your own machine.

Every task is checked by code, not by another model. A solution passes only if it passes the checker's test cases.

**Status:** v0.1 (December 2026). 12 code tasks and 8 tool-calling scenarios. Results are published with the articles of the [AI-Native Software Engineering](../README.md) series and in `results/`.

## What it measures

| Metric | How |
|---|---|
| Code pass rate | Share of attempts whose code passes the task checker. Each task runs `--runs` times (default 3) with different seeds |
| First-run pass rate | Pass rate of run 1 only: what you get without retries |
| Tool-call accuracy | Share of scenarios where the model calls the right tool with valid, schema-correct arguments, or correctly calls no tool |
| Generation speed | Tokens per second while generating. With Ollama, taken from Ollama's own timings |
| Prompt processing speed | Tokens per second while reading the prompt |
| Model memory | Size of the loaded model as reported by Ollama |
| Peak memory in use | System memory in use (active + wired + compressed) during requests, sampled on macOS |

`speed.py` separately measures speed and memory at long contexts (8K, 32K and 128K tokens).

## Tasks

| Task | Area | What the model has to do |
|---|---|---|
| `t01_sdp_codecs` | webrtc | Parse codecs from an SDP offer |
| `t02_webrtc_interval_quality` | webrtc | Packet loss, jitter and bitrate from two getStats() snapshots |
| `t03_turn_relay_config` | webrtc | RTCPeerConnection config for strict corporate networks |
| `t04_hls_master_playlist` | streaming | Build an HLS multivariant (master) playlist |
| `t05_hls_media_validate` | streaming | Validate an HLS media playlist |
| `t06_ffmpeg_hls_gop` | streaming | Fix keyframe interval vs HLS segment duration in an FFmpeg command |
| `t07_rtsp_reconnect_backoff` | surveillance | Reconnect schedule for a dropped RTSP camera |
| `t08_onvif_motion_event` | surveillance | Parse an ONVIF motion event notification |
| `t09_archive_rotation` | surveillance | Archive rotation under a disk quota |
| `t10_rtp_sequence_loss` | webrtc | Count lost RTP packets across sequence-number wraparound |
| `t11_av_sync_offset` | webrtc | Audio/video sync offset from RTCP sender reports |
| `t12_fix_segment_lookup` | streaming | Find and fix the bug in a segment lookup used for seeking |

Each task folder has `task.json` (the prompt) and `check.py` (the tests). `reference/` holds a correct solution for each task, and `tests/wrong/` holds known-wrong solutions that the checkers must reject. `python3 selftest.py` verifies both.

Tool-calling scenarios are in `toolcall/scenarios.json`: five operations tools for a video platform (camera status, stream restart, bitrate, tickets, log search) and eight requests, including one where no tool should be called.

## Run it on a Mac with Ollama

Requirements: macOS on Apple Silicon, [Ollama](https://ollama.com) running, Python 3.9+ (the system `python3` is enough). No packages to install.

```bash
git clone https://github.com/forasoft/agentic-engineering.git
cd agentic-engineering/fs-bench
python3 selftest.py                       # checks the benchmark itself, takes seconds

ollama list                               # see which models you have
python3 run.py --models all --exclude cloud          # every local model, 3 runs each
python3 run.py --models <model-a>,<model-b>        # or pick models by their names from ollama list

python3 report.py results/<timestamp>     # summary.md and summary.csv
python3 speed.py --models <model> --contexts 8192,32768,131072
```

A run is resumable: if it stops, start it again with `--out-dir results/<timestamp>`, and finished attempts are skipped.

**How long it takes.** One model is 12 tasks plus 8 scenarios, times 3 runs, so 60 requests. A mid-size model on an M-series Max chip usually needs 10–30 minutes. A model of 100B+ parameters in 3-bit quantization can take one to two hours. Close other heavy apps: memory figures are system-wide.

### Other local servers

Any OpenAI-compatible server works: LM Studio, `llama-server` from llama.cpp, `mlx_lm.server`.

```bash
python3 run.py --backend openai --base-url http://localhost:1234 --models <model-name>
```

With `--backend openai`, speeds are measured from the stream (time to first token and token counts from the server's usage report), and model memory is not reported.


## Runs for the rest of the series (`missing_benches.sh`)

One script prepares and runs the measurements the next articles need. It is resumable: re-run the same section and it continues where it stopped.

```bash
./missing_benches.sh preflight            # what is installed, memory in use, free disk
./missing_benches.sh all                  # quant, speed, runtimes, cloud, agents, api
./missing_benches.sh quant speed          # or pick sections
```

| Section | What it measures | Tool |
|---|---|---|
| `quant` | One model (Qwen3 14B GGUF from Hugging Face) in Q3_K_M, Q4_K_M, Q5_K_M, Q6_K, Q8_0 through FS-Bench | `run.py` |
| `speed` | Prompt and generation speed and model memory at 8K, 32K and 128K context | `speed.py` |
| `runtimes` | The same Q4_K_M model in Ollama, llama.cpp server, LM Studio and MLX: FS-Bench subset plus 1, 4 and 16 parallel clients | `run.py`, `load.py` |
| `cloud` | FS-Bench on Ollama Cloud models, then local-only, cloud-only, cascade and by-category routing computed from the runs | `run.py`, `router_sim.py` |
| `agents` | The 12 tasks through Claude Code, Codex and Cursor in headless mode; the checker grades `solution.py` | `agents.py` |
| `api` | Tool calling on the OpenAI and Anthropic APIs behind one provider layer: 8 single calls and 3 multi-step incidents | `toolcall_api.py` |

Memory numbers are only meaningful on an otherwise idle machine; the script warns when more than 20 GB is in use before a run. API keys are read from the environment and never written to disk.

## Method notes and limits

- Temperature 0 and a fixed seed per run. Runs still differ because of the runtime, so we report pass rates over several runs.
- Context window for code tasks: 16K (`--num-ctx`). Speeds therefore reflect short prompts; long-context speed is what `speed.py` is for.
- Single-shot tasks. The model writes one solution without running it. This measures what the model knows about the domain and how reliably it follows a spec. It does not measure an agent that can run tests and retry. That is a separate part of the benchmark, planned for v0.2.
- Answers are cut to the Python code block that defines the requested function. Reasoning text (`<think>` blocks) is ignored.
- The tasks are small on purpose so that a checker can decide pass or fail without judgment. They are not a full picture of a model's quality.
- Model names in published results are examples as of the run date. New models appear every few weeks.

## Adding a task

1. Create `tasks/tNN_name/task.json` with `id`, `category`, `title`, `entrypoint`, `prompt`.
2. Write `tasks/tNN_name/check.py` using `_common.main(entrypoint, cases)`.
3. Add `reference/tNN_name.py` and at least one plausible wrong solution in `tests/wrong/tNN_name/`.
4. Run `python3 selftest.py`: the reference must pass and the wrong solutions must fail.

## License

MIT, like the rest of this repository.
