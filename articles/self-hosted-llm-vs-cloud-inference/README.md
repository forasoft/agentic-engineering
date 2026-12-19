# Self-hosted LLM vs cloud inference: cost model and OpenAI-compatibility test

Code and raw results for the Fora Soft article
[Self-Hosted LLM vs Cloud Inference: Cost, Privacy, Hybrid](https://www.forasoft.com/blog/article/self-hosted-llm-vs-cloud-inference).

Checked: 2026-12-19. Prices and models change every few weeks; everything here is an example on that date. MIT license.

## Files

| File | What it is |
|---|---|
| `cost_model.py` | Break-even model: per-token prices vs a GPU's fixed monthly cost. All prices and assumptions are constants at the top. `python3 cost_model.py` prints and writes `results.json`. |
| `results.json` | Output for our workload (1.52B tokens, DeepSeek v4.1 Flash agents, 16–18 Dec 2026) and an 8k-in / 1k-out chat mix. |
| `compat_test.py` | 14 checks of an OpenAI-compatible endpoint with the unchanged OpenAI Python SDK (chat, streaming, usage, tools, tool_choice, json_schema, json_object, logprobs, n=2, seed, models, embeddings, Responses API). |
| `repeat_test.py` | Repeats tool calling and strict JSON schema N times; counts well-formed vs correct answers. |
| `compat_llamacpp_embflag.json` | Result: llama.cpp server, 12 of 14 PASS. |
| `repeat_llamacpp.json` | Result: tools 20/20 correct; schema 20/20 valid, 0/20 correct value. |
| `llama_bench_cpu.md` | llama-bench on 2 vCPU (Intel Xeon 2.1 GHz): pp512 117.9 t/s, tg128 11.4 t/s. |

## Versions

- llama.cpp server and llama-bench built from source vendored in llama-cpp-python 0.3.38 (llama.cpp commit f5e6915), CPU build, GCC 13.3, `-DGGML_NATIVE=ON`.
- Model: Qwen2.5-1.5B-Instruct, `qwen2.5-1.5b-instruct-q4_k_m.gguf` (1.04 GiB) from Hugging Face.
- openai Python SDK (latest from PyPI on 2026-12-19), Python 3.13.
- Sandbox: 2 vCPU, 7 GB RAM, Linux.

## Run

```bash
llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 \
  -c 8192 -np 1 --jinja --embeddings -t 2
pip install openai
python3 compat_test.py --base-url http://127.0.0.1:8080/v1 --model qwen2.5-1.5b-instruct
python3 repeat_test.py --base-url http://127.0.0.1:8080/v1 --model qwen2.5-1.5b-instruct -n 20
# any other endpoint:
python3 compat_test.py --base-url https://ollama.com/v1 --model gpt-oss:120b --api-key "$OLLAMA_API_KEY"
python3 cost_model.py
```

## Prices used (per 1M tokens, read 2026-12-19)

- DeepSeek v4.1 Flash, peak: $0.30 input, $0.006 cached input, $1.20 output; off-peak half ([DeepSeek](https://api-docs.deepseek.com/quick_start/pricing), [Ollama](https://ollama.com/pricing)).
- gpt-oss:120b on Ollama Cloud: $0.15 / $0.014 / $0.60.
- Claude Opus 5.5 API: $4 / $0.20 / $20 (cache writes not counted).
- H100 on demand: $2.69/GPU-hour (low end, Oct 2026) and $4.39 (Runpod Secure, 2 Dec 2026). Electricity: 13.87 c/kWh, EIA US commercial 2026.
- Assumption: 0.1 FTE of an engineer at $12,000/month loaded cost to run a self-hosted server.

Token counts are from our local usage logs; they're list-price calculations, not invoices (we're on subscription plans).
