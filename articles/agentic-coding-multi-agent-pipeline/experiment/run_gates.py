#!/usr/bin/env python3
"""Re-run the code-checked part of the experiment: QA-agent tests and the FS-Bench
acceptance checkers against developer outputs, seeded bugs and reference solutions.
Run from this folder inside a clone of forasoft/agentic-engineering. Standard library only."""
import glob, importlib.util, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "..", "..", "..", "fs-bench")
TASKS = {"t04": "t04_hls_master_playlist", "t10": "t10_rtp_sequence_loss", "t12": "t12_fix_segment_lookup"}


def load(path, name):
    spec = importlib.util.spec_from_file_location("m%d" % abs(hash(path)), path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return getattr(mod, name)


def cases():
    for f in sorted(glob.glob(os.path.join(HERE, "developer_outputs", "*.py"))):
        yield TASKS[os.path.basename(f)[:3]], f, "developer_output"
    for f in sorted(glob.glob(os.path.join(BENCH, "tests", "wrong", "*", "*.py"))):
        yield f.split(os.sep)[-2], f, "seeded_bug"
    for t in sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, "qa_tests", "*.py"))):
        yield t, os.path.join(BENCH, "reference", t + ".py"), "reference"


rows = []
for task, path, kind in cases():
    entry = json.load(open(os.path.join(BENCH, "tasks", task, "task.json")))["entrypoint"]
    qa_file = os.path.join(HERE, "qa_tests", task + ".py")
    try:
        load(qa_file, "run")(load(path, entry)); qa = "PASS"
    except AssertionError:
        qa = "FAIL"
    except Exception:
        qa = "CRASH"
    acc = subprocess.run([sys.executable, os.path.join(BENCH, "tasks", task, "check.py"), path],
                         capture_output=True, text=True).stdout.strip().splitlines()[-1].split(":")[0]
    rows.append((task, os.path.basename(path), kind, qa, acc))
    print("%-28s %-34s %-17s qa=%-5s acceptance=%s" % rows[-1])
