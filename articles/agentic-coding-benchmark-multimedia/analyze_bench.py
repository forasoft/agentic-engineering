#!/usr/bin/env python3
"""FS-Bench v0.1: methodology analysis of the 2026-12-18 run (Fora Soft, MIT).

What it does, standard library only:
  1. Failure taxonomy: splits every failed code attempt into
     no-answer (the model spent its token budget and never produced code),
     timeout (the 1,200 s request limit), crash (the code raised), wrong (an assertion failed).
  2. Pass rate with a 95% bootstrap interval, resampling tasks (the task is the unit, not the attempt).
  3. Run-to-run agreement at temperature 0: share of model x task cells with 0/3 or 3/3.
  4. Task statistics: difficulty (mean pass rate) and discrimination
     (corrected item-total correlation across models).
  5. Checker strength: mutation testing of every checker. Each reference solution is mutated
     (one AST change per mutant); a mutant is "killed" when the checker rejects it.

Usage:
  python3 analyze_bench.py --raw ../../fs-bench/results/20261218-1548-clean/raw.jsonl \
                           --bench ../../fs-bench --out results
"""
import argparse
import ast
import copy
import csv
import json
import os
import random
import statistics
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict

NUM_CTX = 16384


def classify(r):
    if r["pass"]:
        return "pass"
    err = str(r.get("error") or "")
    reason = str(r.get("reason") or "")
    if "Timeout" in err or "timed out" in err:
        return "timeout"
    if r.get("code_chars") == 0 or "is not defined" in reason:
        return "no_answer"
    if any(x in reason for x in ("Error:", "Exception")) and "expected" not in reason.split(":")[0]:
        return "crash"
    return "wrong"


def boot_ci(task_rates, n=10000, seed=7):
    rnd = random.Random(seed)
    k = len(task_rates)
    means = []
    for _ in range(n):
        s = [task_rates[rnd.randrange(k)] for _ in range(k)]
        means.append(sum(s) / k)
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n)]


def pearson(x, y):
    mx, my = statistics.mean(x), statistics.mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


# ---------------------------------------------------------------- mutation testing

class Mutator(ast.NodeTransformer):
    """Produces one mutant per call: the node with index `target` is changed."""
    SWAP_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.Div: ast.Mult,
                ast.FloorDiv: ast.Mult, ast.Mod: ast.FloorDiv}
    SWAP_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
                ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In}

    def __init__(self, target):
        self.target, self.i, self.desc = target, -1, None

    def _hit(self):
        self.i += 1
        return self.i == self.target

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if type(node.op) in self.SWAP_BIN and self._hit():
            new = self.SWAP_BIN[type(node.op)]
            self.desc = "binop %s->%s line %d" % (type(node.op).__name__, new.__name__, node.lineno)
            node.op = new()
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        if type(node.ops[0]) in self.SWAP_CMP and self._hit():
            new = self.SWAP_CMP[type(node.ops[0])]
            self.desc = "cmp %s->%s line %d" % (type(node.ops[0]).__name__, new.__name__, node.lineno)
            node.ops[0] = new()
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        if self._hit():
            self.desc = "boolop line %d" % node.lineno
            node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, bool):
            if self._hit():
                self.desc = "bool const line %d" % node.lineno
                return ast.copy_location(ast.Constant(not node.value), node)
        elif isinstance(node.value, int) and not isinstance(node.value, bool):
            if self._hit():
                self.desc = "int %d->%d line %d" % (node.value, node.value + 1, node.lineno)
                return ast.copy_location(ast.Constant(node.value + 1), node)
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and self._hit():
            self.desc = "drop not line %d" % node.lineno
            return node.operand
        return node


def mutants(src):
    tree = ast.parse(src)
    t = 0
    while True:
        m = Mutator(t)
        new = m.visit(copy.deepcopy(tree))
        if m.desc is None:
            break
        try:
            yield m.desc, ast.unparse(ast.fix_missing_locations(new))
        except Exception:  # noqa: BLE001
            pass
        t += 1


def run_checker(task_dir, code, timeout=20):
    with tempfile.TemporaryDirectory() as d:
        sol = os.path.join(d, "solution.py")
        with open(sol, "w") as f:
            f.write(code)
        try:
            p = subprocess.run([sys.executable, os.path.join(task_dir, "check.py"), sol],
                               capture_output=True, text=True, timeout=timeout, cwd=d)
        except subprocess.TimeoutExpired:
            return False
        lines = (p.stdout or "").strip().splitlines()
        return p.returncode == 0 and lines and lines[-1] == "PASS"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--bench", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--skip-mutation", action="store_true")
    a = ap.parse_args()
    a.bench = os.path.abspath(a.bench)
    os.makedirs(a.out, exist_ok=True)
    rows = [json.loads(l) for l in open(a.raw)]
    code = [r for r in rows if r["kind"] == "code"]
    tool = [r for r in rows if r["kind"] == "tool"]
    models = list(dict.fromkeys(r["model"] for r in code))
    tasks = sorted({r["item"] for r in code})

    # 1. taxonomy
    tax = defaultdict(Counter)
    for r in code:
        tax[r["model"]][classify(r)] += 1
    with open(os.path.join(a.out, "failure_taxonomy.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "attempts", "pass", "wrong", "crash", "no_answer", "timeout",
                    "pass_pct", "answered_pct", "pass_given_answer_pct"])
        for m in models:
            c = tax[m]
            n = sum(c.values())
            answered = n - c["no_answer"] - c["timeout"]
            w.writerow([m, n, c["pass"], c["wrong"], c["crash"], c["no_answer"], c["timeout"],
                        round(100 * c["pass"] / n, 1), round(100 * answered / n, 1),
                        round(100 * c["pass"] / answered, 1) if answered else ""])

    # 2. bootstrap CI over tasks; 3. agreement
    cell = defaultdict(list)
    for r in code:
        cell[(r["model"], r["item"])].append(bool(r["pass"]))
    summ = []
    for m in models:
        rates = [sum(cell[(m, t)]) / len(cell[(m, t)]) for t in tasks]
        lo, hi = boot_ci(rates)
        agree = sum(1 for t in tasks if len(set(cell[(m, t)])) == 1)
        first = sum(1 for t in tasks if cell[(m, t)][0]) / len(tasks)
        summ.append([m, round(100 * sum(rates) / len(rates), 1), round(100 * lo, 1), round(100 * hi, 1),
                     agree, len(tasks), round(100 * first, 1)])
    with open(os.path.join(a.out, "pass_rate_ci.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "pass_pct", "ci95_low", "ci95_high", "tasks_all_runs_agree", "tasks", "first_run_pct"])
        w.writerows(summ)

    # 4. task statistics
    model_rate = {m: [sum(cell[(m, t)]) / 3 for t in tasks] for m in models}
    trows = []
    for j, t in enumerate(tasks):
        item = [model_rate[m][j] for m in models]
        rest = [(sum(model_rate[m]) - model_rate[m][j]) / (len(tasks) - 1) for m in models]
        passed_by = sum(1 for m in models if model_rate[m][j] > 0)
        trows.append([t, round(100 * statistics.mean(item), 1), round(pearson(item, rest), 2), passed_by])
    with open(os.path.join(a.out, "task_stats.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["task", "mean_pass_pct", "discrimination_r", "models_with_any_pass"])
        w.writerows(trows)


    # paired task-level differences between adjacent models in the ranking + tasks needed
    order = sorted(models, key=lambda m: -sum(model_rate[m]))
    rnd = random.Random(7)
    with open(os.path.join(a.out, "pairwise.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model_a", "model_b", "diff_pp", "ci95_low", "ci95_high"])
        for i in range(len(order)):
            for j in range(i + 1, min(i + 3, len(order))):
                d = [x - y for x, y in zip(model_rate[order[i]], model_rate[order[j]])]
                ms = sorted(sum(d[rnd.randrange(len(d))] for _ in d) / len(d) for _ in range(10000))
                w.writerow([order[i], order[j], round(100 * sum(d) / len(d), 1),
                            round(100 * ms[250], 1), round(100 * ms[9750], 1)])
    with open(os.path.join(a.out, "tasks_needed.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "task_sd", "tasks_for_ci_pm10pp", "tasks_for_ci_pm15pp"])
        for m in order:
            sd = statistics.pstdev(model_rate[m])
            w.writerow([m, round(sd, 3), round((1.96 * sd / 0.10) ** 2), round((1.96 * sd / 0.15) ** 2)])

    # tool calling
    tc = defaultdict(list)
    for r in tool:
        tc[r["model"]].append(bool(r["pass"]))
    with open(os.path.join(a.out, "toolcall.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "pass", "attempts", "pass_pct"])
        for m in models:
            w.writerow([m, sum(tc[m]), len(tc[m]), round(100 * sum(tc[m]) / len(tc[m]), 1)])

    # 5. mutation testing of checkers
    if not a.skip_mutation:
        mrows = []
        detail = []
        for t in tasks:
            ref = open(os.path.join(a.bench, "reference", t + ".py")).read()
            tdir = os.path.join(a.bench, "tasks", t)
            assert run_checker(tdir, ref), "reference must pass: " + t
            killed = total = 0
            for desc, src in mutants(ref):
                total += 1
                k = not run_checker(tdir, src)
                killed += k
                detail.append([t, desc, "killed" if k else "survived"])
            mrows.append([t, total, killed, round(100 * killed / total, 1) if total else ""])
            print("%-30s mutants %3d killed %3d" % (t, total, killed), flush=True)
        with open(os.path.join(a.out, "checker_mutation.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["task", "mutants", "killed", "kill_pct"])
            w.writerows(mrows)
        with open(os.path.join(a.out, "checker_mutation_detail.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["task", "mutation", "result"])
            w.writerows(detail)
    print("done ->", a.out)


if __name__ == "__main__":
    main()
