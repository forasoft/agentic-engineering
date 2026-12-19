#!/usr/bin/env python3
"""A minimal multi-agent coding pipeline: roles, strict artifacts, code-checked gates,
return loops with an iteration cap, and two human gates.

This is a reference skeleton, not a product. It shows the control flow that makes a
pipeline of agents safe to run unattended. The agents themselves are pluggable: give
each role a command that reads a JSON request on stdin and prints a JSON reply.

    python3 pipeline.py --demo                       # scripted fake agents, no API keys
    python3 pipeline.py --roles roles.json --task task.json

Standard library only. Python 3.9+.
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

MAX_REVIEW_LOOPS = 3      # review -> fix cycles before a human is called
MAX_TEST_LOOPS = 3        # test -> fix cycles before a human is called


class Escalate(Exception):
    """Stop the task and hand it to the responsible human."""


def call(role, runner, request, log):
    t0 = time.time()
    reply = runner(role, request)
    log.append({"role": role, "seconds": round(time.time() - t0, 2),
                "request_keys": sorted(request), "reply": reply})
    return reply


def require(artifact, keys, who):
    """Artifacts are contracts: a reply missing a field is a failed step, not a guess."""
    missing = [k for k in keys if k not in artifact]
    if missing:
        raise Escalate(f"{who} returned an artifact without {missing}")
    return artifact


def human_gate(name, artifact, auto_approve):
    if auto_approve:
        return True
    print(f"\n=== HUMAN GATE: {name} ===\n{json.dumps(artifact, indent=2)[:3000]}")
    return input("approve? [y/N] ").strip().lower() == "y"


def run_task(task, runner, auto_approve=False):
    log, stats = [], {"review_returns": 0, "test_returns": 0}

    # 1. Analyst: requirement -> spec with acceptance criteria and edge cases
    spec = require(call("analyst", runner, {"task": task}, log),
                   ["summary", "acceptance_criteria", "edge_cases", "open_questions"], "analyst")
    # 2. Requirements tester: a different agent attacks the spec
    check = require(call("requirements_tester", runner, {"task": task, "spec": spec}, log),
                    ["verdict", "gaps"], "requirements_tester")
    if check["verdict"] != "ok" or spec["open_questions"]:
        raise Escalate(f"spec needs a human: {check['gaps'] or spec['open_questions']}")
    # Human gate 1: requirements are approved before any code is written
    if not human_gate("requirements", spec, auto_approve):
        raise Escalate("requirements rejected")

    # 3. QA writes tests from the spec, without seeing any code
    tests = require(call("qa_author", runner, {"spec": spec}, log), ["test_code"], "qa_author")

    # 4. Developer -> reviewer loop, then the test gate. A fix made after a failed
    #    test goes back through review, so the accepted code is always reviewed code.
    feedback, code = None, None
    for test_round in range(1, MAX_TEST_LOOPS + 2):
        review_loops = 0
        while True:
            code = require(call("developer", runner, {"spec": spec, "feedback": feedback}, log),
                           ["code"], "developer")["code"]
            review = require(call("reviewer", runner, {"spec": spec, "code": code}, log),
                             ["verdict", "issues"], "reviewer")
            if review["verdict"] == "APPROVE":
                break
            stats["review_returns"] += 1
            review_loops += 1
            feedback = {"from": "reviewer", "issues": review["issues"]}
            if review_loops > MAX_REVIEW_LOOPS:
                raise Escalate(f"review loop hit the cap: {review['issues']}")

        # 5. Test gate: code decides, not a model
        result = run_tests(code, tests["test_code"], task["entrypoint"])
        if result["passed"]:
            break
        stats["test_returns"] += 1
        if test_round > MAX_TEST_LOOPS:
            raise Escalate(f"test loop hit the cap: {result['output'][-500:]}")
        feedback = {"from": "tests", "output": result["output"][-2000:]}

    # Human gate 2: a person accepts the tested result
    package = {"code": code, "tests": tests["test_code"], "stats": stats}
    if not human_gate("acceptance", package, auto_approve):
        raise Escalate("acceptance rejected")
    return {"status": "accepted", "code": code, "stats": stats, "log": log}


def run_tests(code, test_code, entry):
    """Run QA's tests against the code in a separate process with a timeout."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        Path(d, "solution.py").write_text(code)
        Path(d, "test_qa.py").write_text(test_code)
        Path(d, "run.py").write_text(
            "import sys; sys.path.insert(0, %r)\nimport solution, test_qa\n" % d +
            f"test_qa.run(getattr(solution, {entry!r}))\nprint('PASS')\n")
        try:
            p = subprocess.run([sys.executable, "-I", "run.py"], cwd=d, capture_output=True,
                               text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return {"passed": False, "output": "timeout after 60 s"}
    out = p.stdout + p.stderr
    return {"passed": p.returncode == 0 and "PASS" in p.stdout, "output": out}


def command_runner(roles):
    """Each role is a shell command: JSON request on stdin, JSON reply on stdout."""
    def run(role, request):
        p = subprocess.run(roles[role]["command"], shell=True, input=json.dumps(request),
                           capture_output=True, text=True, timeout=roles[role].get("timeout", 1800))
        try:
            return json.loads(p.stdout)
        except json.JSONDecodeError:
            raise Escalate(f"{role} did not return JSON: {p.stdout[:200]!r} {p.stderr[:200]!r}")
    return run


def demo_runner():
    """Scripted agents: the developer forgets an edge case, review and tests send it back."""
    state = {"dev_calls": 0}
    good = "def lost(a, b):\n    return max(0, b - a)\n"
    buggy = "def lost(a, b):\n    return b - a\n"
    tests = ("def run(f):\n    assert f(10, 13) == 3, 'simple'\n"
             "    assert f(5, 3) == 0, 'counter went down: clamp to 0'\n")

    def run(role, req):
        if role == "analyst":
            return {"summary": "lost packets between two counters",
                    "acceptance_criteria": ["returns b - a", "never negative"],
                    "edge_cases": ["counter goes down"], "open_questions": []}
        if role == "requirements_tester":
            return {"verdict": "ok", "gaps": []}
        if role == "qa_author":
            return {"test_code": tests}
        if role == "developer":
            state["dev_calls"] += 1
            return {"code": buggy if state["dev_calls"] == 1 else good}
        if role == "reviewer":
            if "max(0" in req["code"]:
                return {"verdict": "APPROVE", "issues": []}
            return {"verdict": "RETURN", "issues": ["negative result when the counter goes down"]}
        raise KeyError(role)
    return run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--roles")
    ap.add_argument("--task")
    ap.add_argument("--yes", action="store_true", help="auto-approve human gates (testing only)")
    a = ap.parse_args()
    if a.demo:
        task, runner, auto = {"entrypoint": "lost", "prompt": "count lost packets"}, demo_runner(), True
    else:
        task = json.loads(Path(a.task).read_text())
        runner, auto = command_runner(json.loads(Path(a.roles).read_text())), a.yes
    try:
        res = run_task(task, runner, auto_approve=auto)
        print(json.dumps({"status": res["status"], "stats": res["stats"],
                          "steps": [s["role"] for s in res["log"]]}, indent=2))
    except Escalate as e:
        print(json.dumps({"status": "escalated_to_human", "reason": str(e)}, indent=2))
        sys.exit(2)


if __name__ == "__main__":
    main()
