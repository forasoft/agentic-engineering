"""Re-run FS-Bench's checkers on every saved solution. Usage, from the repo root:
    python3 articles/agentic-ai-vs-ai-agents-vs-assistants/experiment/regrade.py
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.normpath(os.path.join(HERE, "..", "..", "..", "fs-bench"))
sys.path.insert(0, BENCH)
import fsbench_lib as L  # noqa: E402

TASKS = {"t05": "t05_hls_media_validate", "t09": "t09_archive_rotation",
         "t10": "t10_rtp_sequence_loss", "t12": "t12_fix_segment_lookup"}
usage = json.load(open(os.path.join(HERE, "usage.json")))
rows = []
for k, task in TASKS.items():
    for r in (1, 2):
        for mode, path in (("assistant", f"assistant/{k}_r{r}.py"),
                           ("agent", f"agent/{task}_r{r}/solution.py")):
            ok, why = L.run_checker(os.path.join(BENCH, "tasks", task), open(os.path.join(HERE, path)).read())
            tok, tools, ms = usage[mode][f"{k}_r{r}"]
            rows.append({"task": task, "run": r, "mode": mode, "passed": ok, "checker": why,
                         "tokens": tok, "tool_calls": tools, "seconds": round(ms / 1000, 1)})
for row in rows:
    print(f'{row["task"]:<26} r{row["run"]} {row["mode"]:<9} {"PASS" if row["passed"] else "FAIL"}'
          f'  {row["tokens"]:>6} tok  {row["tool_calls"]} tools  {row["seconds"]:>5} s')
json.dump(rows, open(os.path.join(HERE, "results.json"), "w"), indent=1)
