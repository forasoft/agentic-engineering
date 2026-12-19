"""Probe Paperclip's orchestration guarantees through its REST API (no LLM).
1) 8 agents race to check out the same issue, 25 issues -> how many winners?
2) agent budget hard stop: budget $1.00, report $1.20 of cost, try new work.
Run against a local Paperclip in local_trusted mode: python3 paperclip_probe.py
"""
import json, sys, time, urllib.request, concurrent.futures as cf
B = "http://127.0.0.1:3100/api"
def call(m, p, body=None):
    req = urllib.request.Request(B + p, method=m, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            t = r.read(); return r.status, (json.loads(t) if t else {})
    except urllib.error.HTTPError as e:
        t = e.read(); 
        try: return e.code, json.loads(t)
        except Exception: return e.code, {"raw": t[:300].decode(errors="replace")}
out = {}
s, co = call("POST", "/companies", {"name": f"probe-{int(time.time())}", "budgetMonthlyCents": 100000})
cid = co["id"]; out["company_status"] = s
agents = []
for i in range(8):
    s, a = call("POST", f"/companies/{cid}/agents", {"name": f"dev-{i}", "role": "engineer", "adapterType": "process",
               "adapterConfig": {"command": "true"}})
    if s >= 300: print("agent create", s, a); sys.exit(1)
    agents.append(a["id"])
out["agents"] = len(agents)
issues = []
for i in range(25):
    s, it = call("POST", f"/companies/{cid}/issues", {"title": f"FS-Bench stub task {i}", "description": "probe", "status": "todo"})
    if s >= 300: print("issue create", s, it); sys.exit(1)
    issues.append(it["id"])
wins, codes = [], {}
def race(iid):
    with cf.ThreadPoolExecutor(8) as ex:
        rs = list(ex.map(lambda ag: call("POST", f"/issues/{iid}/checkout", {"agentId": ag, "expectedStatuses": ["todo", "backlog"]}), agents))
    ok = [r for r in rs if r[0] < 300]
    for r in rs: codes[r[0]] = codes.get(r[0], 0) + 1
    return len(ok)
for iid in issues: wins.append(race(iid))
out["checkout_attempts"] = 8 * len(issues); out["winners_per_issue"] = wins; out["status_codes"] = codes
# budget hard stop
ag = agents[0]
out["budget_set"] = call("PATCH", f"/agents/{ag}/budgets", {"budgetMonthlyCents": 100})[0]
now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
s, ce = call("POST", f"/companies/{cid}/cost-events", {"agentId": ag, "provider": "anthropic", "biller": "anthropic",
             "model": "stub", "costCents": 120, "occurredAt": now, "billingType": "metered_api", "inputTokens": 1000, "outputTokens": 100})
out["cost_event"] = [s, str(ce)[:200]]
time.sleep(2)
s, a = call("GET", f"/agents/{ag}"); out["agent_after_overspend"] = {k: a.get(k) for k in ("status", "pauseReason", "spentMonthlyCents", "budgetMonthlyCents")}
s, it = call("POST", f"/companies/{cid}/issues", {"title": "work after budget", "description": "probe", "status": "todo"})
s2, r = call("POST", f"/issues/{it['id']}/checkout", {"agentId": ag, "expectedStatuses": ["todo"]})
out["checkout_after_overspend"] = [s2, str(r)[:300]]
s, ov = call("GET", f"/companies/{cid}/budgets/overview"); out["budget_overview"] = str(ov)[:600]
print(json.dumps(out, indent=1))
json.dump(out, open("paperclip_probe_result.json", "w"), indent=1)
