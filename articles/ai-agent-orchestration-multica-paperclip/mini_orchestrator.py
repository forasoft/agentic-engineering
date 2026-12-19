"""Minimal coding-agent orchestrator: queue + dependencies + priorities +
atomic checkout + atomic budget reservation + audit log.

Experiment (Fora Soft, 2026-12-19): the same 200-task workload is run by
8 concurrent workers in two modes.

  naive   - read a free task, then mark it taken (two statements);
            check the remaining budget, run, then charge it.
  atomic  - claim the task with one conditional UPDATE inside an
            IMMEDIATE transaction; reserve the estimated cost before the
            run and settle the actual cost after it.

Agents are deterministic stubs (sleep + a seeded cost), so the result
measures the orchestrator, not a model. Run: python3 mini_orchestrator.py
"""
import json, random, sqlite3, sys, threading, time

WORKERS, TASKS, BUDGET = 8, 200, 150.0   # budget in dollars
SEEDS = [1, 2, 3, 4, 5]

SCHEMA = """
CREATE TABLE task(id INTEGER PRIMARY KEY, prio INT, dep INT, status TEXT,
                  owner TEXT, est REAL, cost REAL);
CREATE TABLE budget(id INT PRIMARY KEY, cap REAL, spent REAL, reserved REAL);
CREATE TABLE audit(ts REAL, worker TEXT, task INT, event TEXT, amount REAL);
"""

def setup(path, seed):
    rnd = random.Random(seed)
    db = sqlite3.connect(path, isolation_level=None, timeout=30)
    db.executescript(SCHEMA)
    for i in range(1, TASKS + 1):
        dep = rnd.randint(1, i - 1) if i > 10 and rnd.random() < 0.3 else None
        est = round(rnd.uniform(0.5, 1.5), 2)
        db.execute("INSERT INTO task VALUES(?,?,?,?,?,?,?)",
                   (i, rnd.randint(1, 3), dep, "todo", None, est, None))
    db.execute("INSERT INTO budget VALUES(1,?,0,0)", (BUDGET,))
    db.close()

READY = """SELECT t.id, t.est FROM task t LEFT JOIN task d ON d.id = t.dep
           WHERE t.status='todo' AND (t.dep IS NULL OR d.status='done')
           ORDER BY t.prio, t.id LIMIT 1"""

def run_stub(rnd, est):
    time.sleep(rnd.uniform(0.002, 0.006))           # "agent run"
    return round(est * rnd.uniform(0.8, 1.6), 2)    # actual cost drifts up

def worker_naive(path, name, seed, stats):
    db = sqlite3.connect(path, isolation_level=None, timeout=30)
    rnd = random.Random(f"{seed}-{name}")
    while True:
        row = db.execute(READY).fetchone()
        if not row:
            if db.execute("SELECT count(*) FROM task WHERE status!='done'").fetchone()[0] == 0:
                return
            time.sleep(0.001); continue
        tid, est = row
        time.sleep(0.001)                             # gap between read and write
        db.execute("UPDATE task SET status='doing', owner=? WHERE id=?", (name, tid))
        cap, spent = db.execute("SELECT cap, spent FROM budget").fetchone()
        if spent >= cap:                               # check-then-spend
            db.execute("UPDATE task SET status='done' WHERE id=?", (tid,))
            db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (time.time(), name, tid, "skipped_budget", 0))
            continue
        cost = run_stub(rnd, est)
        db.execute("UPDATE budget SET spent = spent + ?", (cost,))
        db.execute("UPDATE task SET status='done', cost=coalesce(cost,0)+? WHERE id=?", (cost, tid))
        db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (time.time(), name, tid, "run", cost))

def worker_atomic(path, name, seed, stats):
    db = sqlite3.connect(path, isolation_level=None, timeout=30)
    rnd = random.Random(f"{seed}-{name}")
    while True:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(READY).fetchone()
        if not row:
            left = db.execute("SELECT count(*) FROM task WHERE status!='done'").fetchone()[0]
            db.execute("COMMIT")
            if left == 0: return
            time.sleep(0.001); continue
        tid, est = row
        cap, spent, res = db.execute("SELECT cap, spent, reserved FROM budget").fetchone()
        hold = est * 1.6                               # reserve worst case
        if spent + res + hold > cap:
            db.execute("UPDATE task SET status='done' WHERE id=?", (tid,))
            db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (time.time(), name, tid, "skipped_budget", 0))
            db.execute("COMMIT"); continue
        db.execute("UPDATE task SET status='doing', owner=? WHERE id=? AND status='todo'", (name, tid))
        db.execute("UPDATE budget SET reserved = reserved + ?", (hold,))
        db.execute("COMMIT")
        cost = run_stub(rnd, est)
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE budget SET reserved = reserved - ?, spent = spent + ?", (hold, cost))
        db.execute("UPDATE task SET status='done', cost=coalesce(cost,0)+? WHERE id=?", (cost, tid))
        db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (time.time(), name, tid, "run", cost))
        db.execute("COMMIT")

def trial(mode, seed):
    path = f"/tmp/orch_{mode}_{seed}.db"
    import os
    if os.path.exists(path): os.remove(path)
    setup(path, seed)
    fn = worker_naive if mode == "naive" else worker_atomic
    t0 = time.time()
    ths = [threading.Thread(target=fn, args=(path, f"w{i}", seed, None)) for i in range(WORKERS)]
    [t.start() for t in ths]; [t.join() for t in ths]
    db = sqlite3.connect(path)
    runs = db.execute("SELECT count(*) FROM audit WHERE event='run'").fetchone()[0]
    uniq = db.execute("SELECT count(DISTINCT task) FROM audit WHERE event='run'").fetchone()[0]
    spent = db.execute("SELECT spent FROM budget").fetchone()[0]
    skipped = db.execute("SELECT count(*) FROM audit WHERE event='skipped_budget'").fetchone()[0]
    return dict(mode=mode, seed=seed, runs=runs, unique_tasks_run=uniq,
                duplicate_runs=runs - uniq, spent=round(spent, 2), cap=BUDGET,
                overrun=round(max(0, spent - BUDGET), 2), skipped_for_budget=skipped,
                seconds=round(time.time() - t0, 2))

if __name__ == "__main__":
    out = [trial(m, s) for m in ("naive", "atomic") for s in SEEDS]
    for r in out: print(json.dumps(r))
    json.dump(out, open("results.json", "w"), indent=1)
