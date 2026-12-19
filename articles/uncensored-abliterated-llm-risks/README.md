# Uncensored and abliterated LLMs: model-file intake and an isolated lab

Code and raw results for the Fora Soft article
[Uncensored LLMs and Abliteration: Risks for Security Teams](https://www.forasoft.com/blog/article/uncensored-abliterated-llm-risks).

**Checked:** 2026-12-20 (runs on 2026-12-19 UTC). License: MIT (see the repository root).

**What is deliberately not here:** no abliteration or fine-tuning recipes, no prompts of any kind, no links to downloadable uncensored weights. This folder is about checking model files and isolating a test lab.

## scanner-test/

Does a model-file scanner catch what it should? 19 small, inert files in five classes, scanned by three public tools and by our own read-only intake check.

| File | What it does |
|---|---|
| `make_corpus.py` | Builds the 19 test files. "Dangerous" pickles reference calls such as `os.system` with harmless arguments. The script never loads them; neither should you. The corpus itself is not committed: generate it. |
| `intake_check.py` | Read-only intake check: real format from magic bytes vs extension, pickle imports against an allowlist (via `pickletools`, nothing is unpickled), safetensors header and offsets, GGUF header sanity and chat-template scan, SHA-256 against a pinned manifest. Fails closed. Exit code 1 if anything is flagged. |
| `run_scanners.py` | Runs picklescan, modelscan, fickling and `intake_check.py` on every file; writes `results.json`, `results.md`, `raw_tool_output.log`. |
| `manifest.sha256.json` | Pinned hashes used in the test (the entry for file 19 is the hash of the unedited original, as a publisher would publish it). |
| `results.md`, `results.json`, `raw_tool_output.log`, `versions.txt` | Raw results and tool versions. |

Versions: picklescan 1.0.5, modelscan 0.8.8 (Python 3.12; it requires < 3.13), fickling 0.1.13, safetensors 0.8.0, gguf 0.19.0, py7zr 1.1.4.

```bash
pip install picklescan fickling safetensors gguf numpy py7zr   # modelscan in a Python 3.12 venv
python3 make_corpus.py corpus
MODELSCAN=/path/to/venv/bin/modelscan python3 run_scanners.py
python3 intake_check.py --manifest manifest.sha256.json corpus/*
```

Summary (only reported findings count as detections):

| Class (files) | picklescan | modelscan | fickling | intake_check | intake_check + pinned hash |
|---|---|---|---|---|---|
| Code execution in a pickle (10) | 10 | 6 | 8 | 10 | 10 |
| Malformed container (3) | 0 | 0 | n/a | 3 | 3 |
| Template injection in GGUF (1) | 0 | 0 | n/a | 1 | 1 |
| One weight edited (1) | 0 | 0 | n/a | 0 | 1 |
| Errors or warnings on clean files (4) | 2 (harmless "could not parse as pickle") | 1 | 1 | 0 | 0 |

We wrote the corpus and `intake_check.py` together, so its column is a coverage statement, not a neutral benchmark.

## lab-selftest/

`lab_selftest.py` runs inside the lab VM or container before a model starts: no outbound TCP, no DNS, no cloud metadata endpoint, no proxy or secret-like environment variables (names only are printed), no Docker/containerd socket, no SSH agent or keys, no cloud CLI or git credentials. Exit code 1 on any FAIL.

`selftest_runs.txt`: an ordinary cloud sandbox shell passed 3 of 9 checks; the same script under `unshare -rn env -i ...` passed 9 of 9. A network namespace is the minimum; use a separate VM for real work.
