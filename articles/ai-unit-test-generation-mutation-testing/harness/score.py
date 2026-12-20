#!/usr/bin/env python3
"""Score every agent-written test suite.

For each suite (run dir x module):
  - run it against the correct reference, the shipped buggy module and 12 single-defect variants
  - tests failing on the reference are "spec-wrong" tests (they encode a misreading or a bug)
  - the "clean" suite = tests passing on the reference; coverage and mutation score use it
  - a defect is "caught" when the clean suite fails on that variant
For mode E (agent wrote code, then tests) the agent's own module is also checked by the
FS-Bench hidden checker.
"""
import json, os, re, shutil, subprocess, sys, tempfile, glob
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # article folder
FSB = os.environ.get("FSB", os.path.join(EXP, "..", "..", "fs-bench"))  # fs-bench folder (hidden checkers)
MODS = {"sdp_codecs": "t01_sdp_codecs", "hls_validate": "t05_hls_media_validate",
        "onvif_event": "t08_onvif_motion_event", "rtp_loss": "t10_rtp_sequence_loss",
        "segment_lookup": "t12_fix_segment_lookup"}
DEFECTS = json.load(open(f"{EXP}/defects/index.json"))
CONF = "import os, sys\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\n"


def stage(test_file, impl_file, mod):
    d = tempfile.mkdtemp(prefix="sc_", dir="/tmp/scoring")
    shutil.copy(impl_file, f"{d}/{mod}.py")
    os.makedirs(f"{d}/tests")
    shutil.copy(test_file, f"{d}/tests/test_{mod}.py")
    open(f"{d}/tests/conftest.py", "w").write(CONF.replace("os.path.abspath(__file__)", "os.path.dirname(os.path.abspath(__file__))"))
    return d


def run_pytest(d, extra=()):
    xml = f"{d}/junit.xml"
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x" if False else "-q",
                        f"--junitxml={xml}", "tests", *extra], cwd=d, capture_output=True, text=True, timeout=900)
    res = {}
    if os.path.exists(xml):
        for tc in ET.parse(xml).getroot().iter("testcase"):
            nid = f"{tc.get('classname')}::{tc.get('name')}"
            bad = any(c.tag in ("failure", "error") for c in tc)
            skip = any(c.tag == "skipped" for c in tc)
            res[nid] = "skip" if skip else ("fail" if bad else "pass")
    if not res:
        res["__collection__"] = "fail"
    return res


def nodeids(d, names):
    # junit classname is tests.test_mod[.Class]; turn back into pytest node ids
    out = []
    for n in names:
        cls, name = n.split("::", 1)
        parts = cls.split(".")
        path = "/".join(parts[:2]) + ".py"
        out.append("::".join([path] + parts[2:] + [name]))
    return out


def score_suite(run, mod):
    tf = f"{EXP}/runs/{run}/tests/test_{mod}.py"
    if not os.path.exists(tf):
        return None
    out = {"run": run, "mode": run[0], "module": mod}
    d = stage(tf, f"{EXP}/ref/{mod}.py", mod)
    ref = run_pytest(d)
    out["tests"] = len(ref)
    bad = sorted(k for k, v in ref.items() if v == "fail")
    out["fail_on_ref"] = len(bad)
    clean_ok = [k for k, v in ref.items() if v == "pass"]
    out["clean_tests"] = len(clean_ok)
    # rewrite test file keeping only passing tests via a deselect list in conftest
    desel = nodeids(d, bad) if "__collection__" not in ref else []
    shutil.rmtree(d)

    def run_on(impl):
        dd = stage(tf, impl, mod)
        args = []
        for n in desel:
            args += ["--deselect", n]
        r = run_pytest(dd, args)
        shutil.rmtree(dd)
        return r

    if "__collection__" in ref or not clean_ok:
        out.update({"shipped_caught": None, "defects": {}, "line_cov": None, "branch_cov": None, "mutation": None})
        return out
    if out["mode"] != "E":
        r = run_on(f"{EXP}/buggy/{mod}.py")
        out["shipped_caught"] = any(v == "fail" for v in r.values())
        # mode A/D ran their suites on the shipped module: tests that pass there but fail on reference
        rb = None
    out["defects"] = {}
    for name, m in DEFECTS.items():
        if m != mod:
            continue
        r = run_on(f"{EXP}/defects/{name}/{mod}.py")
        out["defects"][name] = any(v == "fail" for v in r.values())
    # coverage + mutation on reference with the clean suite
    dd = stage(tf, f"{EXP}/ref/{mod}.py", mod)
    args = []
    for n in desel:
        args += ["--deselect", n]
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--cov={mod}", "--cov-branch",
                    f"--cov-report=json:{dd}/cov.json", "tests", *args], cwd=dd, capture_output=True, text=True, timeout=900)
    try:
        cj = json.load(open(f"{dd}/cov.json"))["totals"]
        out["line_cov"] = round(100 * cj["covered_lines"] / max(1, cj["num_statements"]), 1)
        out["branch_cov"] = round(100 * cj["covered_branches"] / max(1, cj["num_branches"]), 1) if cj["num_branches"] else None
    except Exception:
        out["line_cov"] = out["branch_cov"] = None
    sel = " ".join(f'"--deselect", "{n}",' for n in desel)
    open(f"{dd}/pyproject.toml", "w").write(
        f'[tool.mutmut]\nsource_paths = ["{mod}.py"]\npytest_add_cli_args = [{sel} "-p", "no:cacheprovider"]\n'
        'pytest_add_cli_args_test_selection = ["tests/"]\n')
    p = subprocess.run(["mutmut", "run", "--max-children", "2"], cwd=dd, capture_output=True, text=True, timeout=1800)
    subprocess.run(["mutmut", "export-cicd-stats"], cwd=dd, capture_output=True, text=True)
    try:
        st = json.load(open(f"{dd}/mutants/mutmut-cicd-stats.json"))
        killed = st["killed"] + st["timeout"] + st["segfault"]
        out["mutation"] = {"killed": killed, "survived": st["survived"], "total": st["total"],
                           "no_tests": st["no_tests"], "suspicious": st["suspicious"]}
        # list survivors for later equivalence triage
        rs = subprocess.run(["mutmut", "results"], cwd=dd, capture_output=True, text=True).stdout
        out["survivors"] = re.findall(r"(\S+__mutmut_\d+): survived", rs)
    except Exception as e:
        out["mutation"] = None
        out["mutmut_err"] = (p.stdout + p.stderr)[-500:]
    shutil.rmtree(dd)
    return out


def check_own_impl(run, mod):
    impl = f"{EXP}/runs/{run}/{mod}.py"
    chk = f"{FSB}/tasks/{MODS[mod]}/check.py"
    p = subprocess.run([sys.executable, chk, impl], capture_output=True, text=True, timeout=120)
    return {"run": run, "module": mod, "checker": p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr[-200:]}


if __name__ == "__main__":
    os.makedirs("/tmp/scoring", exist_ok=True)
    runs = sys.argv[1:] or sorted(os.listdir(f"{EXP}/runs"))
    jobs = [(r, m) for r in runs for m in MODS]
    with ThreadPoolExecutor(4) as ex:
        res = [x for x in ex.map(lambda a: score_suite(*a), jobs) if x]
    own = [check_own_impl(r, m) for r in runs if r.startswith("E") for m in MODS]
    os.makedirs(f"{EXP}/results", exist_ok=True)
    tag = "_".join(runs) if len(runs) < 4 else "all"
    json.dump({"suites": res, "own_impl": own}, open(f"{EXP}/results/scores_{tag}.json", "w"), indent=1)
    for x in res:
        mu = x.get("mutation") or {}
        print(x["run"], x["module"], "tests", x["tests"], "refFail", x["fail_on_ref"], "shipped", x.get("shipped_caught"),
              "defects", sum(x["defects"].values()), "/", len(x["defects"]), "cov", x.get("line_cov"), x.get("branch_cov"),
              "mut", mu.get("killed"), "/", mu.get("total"))
    for o in own:
        print("OWN", o)
