import json, os, sys, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import score
d = json.load(open("results/scores_all.json"))
out = []
for s in d["suites"]:
    if not s["fail_on_ref"]:
        continue
    run, mod = s["run"], s["module"]
    tf = f"runs/{run}/tests/test_{mod}.py"
    dd = score.stage(tf, f"ref/{mod}.py", mod); ref = score.run_pytest(dd); shutil.rmtree(dd)
    other = f"buggy/{mod}.py" if s["mode"] != "E" else f"runs/{run}/{mod}.py"
    dd = score.stage(tf, other, mod); oth = score.run_pytest(dd); shutil.rmtree(dd)
    for k, v in ref.items():
        if v == "fail":
            out.append({"run": run, "module": mod, "test": k, "on_ref": "fail",
                        ("on_shipped" if s["mode"] != "E" else "on_own_impl"): oth.get(k)})
json.dump(out, open("results/ref_failures.json", "w"), indent=1)
for o in out: print(o)
