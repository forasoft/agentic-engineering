#!/usr/bin/env bash
# FS-Bench: the benchmark runs still missing for the AI-Native series, in one script.
#
#   cd fs-bench
#   ./missing_benches.sh preflight        # 1 minute: what is installed, memory, disk, what will run
#   ./missing_benches.sh all              # everything below, in order; safe to re-run (resumes)
#   ./missing_benches.sh quant speed      # or pick sections
#
# Sections (article it unblocks):
#   quant     #2  one model in 5 quantizations (Q3_K_M ... Q8_0) through FS-Bench            ~55 GB download
#   speed     #3  speed and memory at 8K / 32K / 128K context for 4 models
#   runtimes  #4  one model in Ollama, llama.cpp, LM Studio and MLX: FS-Bench subset + 1/4/16 parallel clients
#   cloud     #11 FS-Bench on Ollama Cloud models + router simulation (local / cloud / cascade / by category)
#   agents    #42 the 12 tasks through Claude Code, Codex and Cursor in headless mode (uses your subscriptions)
#   api       #10 tool calling on the OpenAI and Anthropic APIs (needs API keys in the environment)
#
# Close other heavy apps first (ComfyUI, other models, browsers with many tabs): memory numbers are only
# usable when the machine is otherwise idle. The script keeps the Mac awake while it runs.
# Settings you can override:  QUANT_REPO, RUNTIME_MODEL_MLX, SPEED_MODELS, CLOUD_MODELS, LOCAL_FOR_ROUTER,
#                             OPENAI_MODEL, ANTHROPIC_MODEL, PRICE_OPENAI, PRICE_ANTHROPIC, RUNS
set -uo pipefail
cd "$(dirname "$0")"
PY=python3
RUNS="${RUNS:-3}"
DAY="$(date +%Y%m%d)"
LOG="results/missing-benches-$DAY.log"
mkdir -p results

QUANT_REPO="${QUANT_REPO:-hf.co/unsloth/Qwen3-14B-GGUF}"
QUANTS="${QUANTS:-Q3_K_M Q4_K_M Q5_K_M Q6_K Q8_0}"
RUNTIME_QUANT="${RUNTIME_QUANT:-Q4_K_M}"
RUNTIME_MODEL_MLX="${RUNTIME_MODEL_MLX:-mlx-community/Qwen3-14B-4bit}"
SPEED_MODELS="${SPEED_MODELS:-qwen3.5:9b,huihui_ai/qwen3.6-abliterated:35b,qwen4:35b-a3b-nvfp4,qwen-flash-abliterated:iq3_s}"
LOCAL_FOR_ROUTER="${LOCAL_FOR_ROUTER:-huihui_ai/qwen3.6-abliterated:35b}"
RUNTIME_TASKS="t02_webrtc_interval_quality,t04_hls_master_playlist,t06_ffmpeg_hls_gop,t07_rtsp_reconnect_backoff,t09_archive_rotation,t12_fix_segment_lookup"

say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
have() { command -v "$1" >/dev/null 2>&1; }
ollama_up() { curl -s -m 5 http://localhost:11434/api/version >/dev/null; }
mem_used() { $PY -c "import fsbench_lib as L; v=L._vm_used_bytes(); print(round((v or 0)/2**30,1))"; }

preflight() {
  say "== preflight"
  ollama_up && say "Ollama: $(curl -s http://localhost:11434/api/version)" || say "Ollama: NOT RUNNING (start the Ollama app)"
  say "chip: $(sysctl -n machdep.cpu.brand_string) | RAM: $(( $(sysctl -n hw.memsize) / 1073741824 )) GB | macOS $(sw_vers -productVersion)"
  say "memory in use now: $(mem_used) GB (want < 20 GB before memory measurements)"
  say "free disk in home: $(df -g ~ | awk 'NR==2{print $4}') GB (quant needs ~55 GB, MLX model ~8 GB)"
  for b in llama-server lms claude codex cursor-agent brew; do
    if have "$b"; then say "found: $b"; else say "missing: $b"; fi
  done
  [ -x "$HOME/.lmstudio/bin/lms" ] && say "found: LM Studio CLI at ~/.lmstudio/bin/lms"
  $PY -c "import mlx_lm" 2>/dev/null && say "found: mlx-lm" || say "missing: mlx-lm (runtimes will install it with pip --user)"
  [ -n "${OPENAI_API_KEY:-}" ] && say "OPENAI_API_KEY set" || say "OPENAI_API_KEY not set (api section will skip OpenAI)"
  [ -n "${ANTHROPIC_API_KEY:-}" ] && say "ANTHROPIC_API_KEY set" || say "ANTHROPIC_API_KEY not set (api section will skip Anthropic)"
  say "cloud models in Ollama: $(ollama list 2>/dev/null | awk 'NR>1{print $1}' | grep -i cloud | tr '\n' ' ')"
}

need_idle() {
  local u; u=$(mem_used)
  if $PY -c "import sys; sys.exit(0 if float('$u') < 20 else 1)"; then return 0; fi
  say "WARNING: $u GB of memory in use before '$1'. Close other apps for clean memory numbers."
  if [ -t 0 ]; then read -r -p "Press Enter to continue anyway, Ctrl-C to stop: " _; fi
}

quant() {
  say "== quant (#2): $QUANT_REPO x [$QUANTS]"
  ollama_up || { say "skip quant: Ollama not running"; return; }
  local models=""
  for q in $QUANTS; do
    m="$QUANT_REPO:$q"
    if ollama pull "$m" >>"$LOG" 2>&1; then models="$models,$m"; say "pulled $m"; else say "could not pull $m"; fi
  done
  models="${models#,}"
  [ -z "$models" ] && { say "skip quant: nothing pulled"; return; }
  need_idle quant
  $PY run.py --models "$models" --runs "$RUNS" --out-dir "results/quant-$DAY" 2>&1 | tee -a "$LOG"
  $PY report.py "results/quant-$DAY" | tail -1
}

speed() {
  say "== speed (#3): $SPEED_MODELS"
  ollama_up || { say "skip speed: Ollama not running"; return; }
  need_idle speed
  $PY speed.py --models "$SPEED_MODELS" --contexts 8192,32768,131072 2>&1 | tee -a "$LOG"
}

wait_http() { for _ in $(seq 1 180); do curl -s -m 2 "$1" >/dev/null && return 0; sleep 2; done; return 1; }

runtimes() {
  say "== runtimes (#4)"
  local om="$QUANT_REPO:$RUNTIME_QUANT" out="results/runtimes-$DAY"
  mkdir -p "$out"
  need_idle runtimes
  # 1) Ollama
  if ollama_up && ollama pull "$om" >>"$LOG" 2>&1; then
    say "ollama: launchctl OLLAMA_NUM_PARALLEL=$(launchctl getenv OLLAMA_NUM_PARALLEL)"
    $PY run.py --models "$om" --tasks "$RUNTIME_TASKS" --runs "$RUNS" --out-dir "$out/ollama" 2>&1 | tee -a "$LOG"
    $PY load.py --base-url http://localhost:11434 --model "$om" --label ollama 2>&1 | tee -a "$LOG"
    curl -s http://localhost:11434/api/generate -d "{\"model\":\"$om\",\"keep_alive\":0}" >/dev/null
  else say "skip ollama runtime"; fi
  # the same GGUF file Ollama downloaded, for llama.cpp and LM Studio
  local gguf; gguf=$(ollama show --modelfile "$om" 2>/dev/null | awk '/^FROM /{print $2; exit}')
  say "gguf: $gguf"
  # 2) llama.cpp
  if ! have llama-server && have brew; then say "installing llama.cpp with brew"; brew install llama.cpp >>"$LOG" 2>&1; fi
  if have llama-server && [ -f "$gguf" ]; then
    llama-server -m "$gguf" --port 8081 -c 65536 -np 16 --jinja >>"$LOG" 2>&1 & local pid=$!
    if wait_http http://localhost:8081/health; then
      $PY run.py --backend openai --base-url http://localhost:8081 --models qwen3-14b-q4km --tasks "$RUNTIME_TASKS" \
          --runs "$RUNS" --out-dir "$out/llamacpp" 2>&1 | tee -a "$LOG"
      $PY load.py --base-url http://localhost:8081 --model qwen3-14b-q4km --label llamacpp 2>&1 | tee -a "$LOG"
    else say "llama-server did not start"; fi
    kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
  else say "skip llama.cpp (no llama-server or no gguf)"; fi
  # 3) LM Studio (needs the app installed once; the CLI lives in ~/.lmstudio/bin)
  local LMS; LMS=$(command -v lms || echo "$HOME/.lmstudio/bin/lms")
  if [ -x "$LMS" ] && [ -f "$gguf" ]; then
    "$LMS" server start >>"$LOG" 2>&1
    local key; key=$("$LMS" ls 2>/dev/null | grep -io 'qwen3-14b[^ ]*' | head -1)
    if [ -z "$key" ]; then
      say "LM Studio: importing the same GGUF"; "$LMS" import -y "$gguf" >>"$LOG" 2>&1 || true
      key=$("$LMS" ls 2>/dev/null | grep -io 'qwen3-14b[^ ]*' | head -1)
    fi
    if [ -n "$key" ] && "$LMS" load "$key" -y --context-length 65536 >>"$LOG" 2>&1; then
      $PY run.py --backend openai --base-url http://localhost:1234 --models "$key" --tasks "$RUNTIME_TASKS" \
          --runs "$RUNS" --out-dir "$out/lmstudio" 2>&1 | tee -a "$LOG"
      $PY load.py --base-url http://localhost:1234 --model "$key" --label lmstudio 2>&1 | tee -a "$LOG"
      "$LMS" unload --all >>"$LOG" 2>&1
    else say "LM Studio: could not load Qwen3 14B Q4_K_M; in the app search 'Qwen3-14B-GGUF' (unsloth, Q4_K_M), download it and re-run: ./missing_benches.sh runtimes"; fi
  else say "skip LM Studio (install the app from lmstudio.ai and open it once)"; fi
  # 4) MLX
  $PY -c "import mlx_lm" 2>/dev/null || { say "installing mlx-lm"; $PY -m pip install --user -q mlx-lm >>"$LOG" 2>&1; }
  if $PY -c "import mlx_lm" 2>/dev/null; then
    $PY -m mlx_lm.server --model "$RUNTIME_MODEL_MLX" --port 8082 >>"$LOG" 2>&1 & local mpid=$!
    if wait_http http://localhost:8082/v1/models; then
      $PY run.py --backend openai --base-url http://localhost:8082 --models "$RUNTIME_MODEL_MLX" --tasks "$RUNTIME_TASKS" \
          --runs "$RUNS" --out-dir "$out/mlx" 2>&1 | tee -a "$LOG"
      $PY load.py --base-url http://localhost:8082 --model "$RUNTIME_MODEL_MLX" --label mlx 2>&1 | tee -a "$LOG"
    else say "mlx_lm.server did not start (first start downloads ~8 GB; re-run the section)"; fi
    kill "$mpid" 2>/dev/null; wait "$mpid" 2>/dev/null
  else say "skip MLX: mlx-lm not installed"; fi
  for d in "$out"/*/; do [ -f "$d/raw.jsonl" ] && $PY report.py "$d" >/dev/null; done
  say "runtimes done: $out and results/load-*.jsonl"
}

cloud() {
  say "== cloud (#11)"
  ollama_up || { say "skip cloud: Ollama not running"; return; }
  local models="${CLOUD_MODELS:-$(ollama list 2>/dev/null | awk 'NR>1{print $1}' | grep -i cloud | head -2 | paste -sd, -)}"
  if [ -z "$models" ]; then
    say "skip cloud: no cloud models in Ollama. Run 'ollama signin', pull the cloud model you use (e.g. the DeepSeek one) and re-run, or set CLOUD_MODELS=name1,name2"
    return
  fi
  $PY run.py --models "$models" --runs "$RUNS" --out-dir "results/cloud-$DAY" 2>&1 | tee -a "$LOG"
  $PY report.py "results/cloud-$DAY" | tail -1
  local first="${models%%,*}" base="results/20261218-1548-clean"
  [ -f "$base/raw.jsonl" ] && $PY router_sim.py --local "$base" --local-model "$LOCAL_FOR_ROUTER" \
      --cloud "results/cloud-$DAY" --cloud-model "$first" 2>&1 | tee -a "$LOG"
}

agents() {
  say "== agents (#42): Claude Code, Codex, Cursor, $RUNS runs (this uses your subscriptions; ~2-4 hours)"
  $PY agents.py --agents claude,codex,cursor --runs "$RUNS" --out-dir "results/agents-$DAY" 2>&1 | tee -a "$LOG"
}

api() {
  say "== api (#10)"
  local a=()
  [ -n "${OPENAI_API_KEY:-}" ] && [ -n "${OPENAI_MODEL:-}" ] && a+=(--openai-model "$OPENAI_MODEL")
  [ -n "${ANTHROPIC_API_KEY:-}" ] && [ -n "${ANTHROPIC_MODEL:-}" ] && a+=(--anthropic-model "$ANTHROPIC_MODEL")
  [ -n "${PRICE_OPENAI:-}" ] && a+=(--price "openai=$PRICE_OPENAI")
  [ -n "${PRICE_ANTHROPIC:-}" ] && a+=(--price "anthropic=$PRICE_ANTHROPIC")
  if ! printf '%s\n' "${a[@]:-}" | grep -q -- '-model'; then
    say "skip api: set OPENAI_API_KEY + OPENAI_MODEL and/or ANTHROPIC_API_KEY + ANTHROPIC_MODEL (and PRICE_* as in,out USD per 1M tokens)"
    return
  fi
  $PY toolcall_api.py "${a[@]}" --runs "$RUNS" 2>&1 | tee -a "$LOG"
}

main() {
  local secs=("$@")
  [ ${#secs[@]} -eq 0 ] && { sed -n '2,22p' "$0"; exit 0; }
  [ "${secs[0]}" = "all" ] && secs=(preflight quant speed runtimes cloud agents api)
  $PY selftest.py >/dev/null 2>&1 || { echo "selftest failed: run python3 selftest.py"; exit 1; }
  for s in "${secs[@]}"; do
    case "$s" in
      preflight|quant|speed|runtimes|cloud|agents|api) "$s" ;;
      *) echo "unknown section: $s"; exit 1 ;;
    esac
  done
  say "finished: ${secs[*]}. Results are in results/; log: $LOG"
}

if [ -z "${FSB_CAFFEINATED:-}" ] && command -v caffeinate >/dev/null; then
  FSB_CAFFEINATED=1 exec caffeinate -dimsu bash "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")" "$@"
fi
main "$@"
