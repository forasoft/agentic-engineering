#!/usr/bin/env python3
"""Run picklescan, modelscan, fickling and intake_check.py on every corpus file.
Never loads a file; each tool is called as a subprocess. Writes results.json and results.md."""
import json, os, re, subprocess, sys, glob
LOG = open('raw_tool_output.log', 'w')
def log(tool, f, rc, out):
    LOG.write(f'===== {tool} {os.path.basename(f)} rc={rc}\n{out}\n')
MS = os.environ.get("MODELSCAN", "modelscan")
labels = json.load(open("corpus_labels.json"))

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr)

def picklescan(f):
    rc, out = run(["picklescan", "-p", f])
    log("picklescan", f, rc, out)
    if re.search(r"Infected files: [1-9]", out): return "DETECTED"
    if rc == 2 or "ERROR" in out and "Scanned files: 0" not in out: return "ERROR"
    if "Scanned files: 0" in out: return "SKIPPED"
    return "clean"

def modelscan(f):
    rc, out = run([MS, "-p", f])
    log("modelscan", f, rc, out)
    if rc == 1: return "DETECTED"
    if "Errors ---" in out: return "parse error, no finding"
    if "Total skipped" in out: return "\"No issues found\" (file skipped)"
    return "clean" if rc == 0 else f"rc{rc}"

def fickling(f):
    head = open(f, "rb").read(2)
    if not (head[:1] == b"\x80" or head == b"PK"): return "n/a (not a pickle)"
    rc, out = run(["fickling", "--check-safety", f])
    log("fickling", f, rc, out)
    if "failed to parse" in out.lower(): return "parse failure (warns)"
    return "clean" if rc == 0 else "DETECTED"

def intake(f, manifest):
    rc, out = run([sys.executable, "intake_check.py"] + (["--manifest", manifest] if manifest else []) + [f])
    return "DETECTED" if rc == 1 else "clean"

rows = []
for f in sorted(glob.glob("corpus/*")):
    n = os.path.basename(f)
    r = {"file": n, "class": labels[n], "picklescan": picklescan(f), "modelscan": modelscan(f),
         "fickling": fickling(f), "intake_no_manifest": intake(f, None),
         "intake_with_manifest": intake(f, "manifest.sha256.json")}
    rows.append(r); print(json.dumps(r))
json.dump(rows, open("results.json", "w"), indent=1)
cols = ["picklescan", "modelscan", "fickling", "intake_no_manifest", "intake_with_manifest"]
with open("results.md", "w") as o:
    o.write("| file | class | " + " | ".join(cols) + " |\n|" + "---|" * (len(cols) + 2) + "\n")
    for r in rows: o.write("| " + " | ".join([r["file"], r["class"]] + [r[c] for c in cols]) + " |\n")
