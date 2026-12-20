import json, glob, os
O = "results/raw"
runs = [("file", p) for p in ["clean","freeze","black","fps_drop","quality_drop","av_lead120","av_lag40","av_drift","audio_dropout"]] + \
       [("live", p) for p in ["clean_1","clean_2","clean_3","jitter20","delay300","delay_ramp","loss3"]]
expect = {"clean":None,"av_lag40":None,"clean_1":None,"clean_2":None,"clean_3":None,"jitter20":None,
  "freeze":"freeze","black":"black","fps_drop":"frame_rate","quality_drop":"quality","av_lead120":"av_sync","av_drift":"av_sync",
  "audio_dropout":"audio_gap","delay300":"latency","delay_ramp":"latency","loss3":"continuity"}
rows = []
for kind, p in runs:
    n = json.load(open(f"{O}/naive_{kind}_{p}.json"))
    r = {"run": p, "kind": kind, "expected": expect[p], "naive_pass": n["pass"]}
    for a in "AB":
        d = json.load(open(f"{O}/{a}_{kind}_{p}.json"))
        r[a+"_pass"] = d["pass"]
        r[a+"_failed"] = [k for k, v in d["checks"].items() if v.get("pass") is False]
        r[a+"_vals"] = {k: v.get("value") for k, v in d["checks"].items()}
        r[a+"_time"] = float(open(f"{O}/{a}_{kind}_{p}.time").read().strip().split()[-1])
    rows.append(r)
for r in rows:
    print(f'{r["run"]:14} exp={str(r["expected"]):11} naive={"PASS" if r["naive_pass"] else "FAIL"}  A={"PASS" if r["A_pass"] else "FAIL"} {r["A_failed"]}  B={"PASS" if r["B_pass"] else "FAIL"} {r["B_failed"]}  t={r["A_time"]:.0f}/{r["B_time"]:.0f}s')
json.dump(rows, open("results/summary_rows.json", "w"), indent=1)
