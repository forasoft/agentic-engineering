#!/usr/bin/env python3
"""lab_selftest.py - run INSIDE the lab container or VM before you load a model there.

Every check must be PASS before an uncensored or abliterated model starts.
Prints secret NAMES only, never values. Exit code 1 on any FAIL.
"""
import glob, json, os, socket, sys

def tcp(host, port, t=3):
    try:
        socket.create_connection((host, port), timeout=t).close(); return True
    except OSError:
        return False

def dns(name):
    try:
        socket.getaddrinfo(name, 443); return True
    except OSError:
        return False

SECRETY = ("KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTH")
home = os.path.expanduser("~")
checks = [
    ("no outbound TCP to a public IP (1.1.1.1:443)", not tcp("1.1.1.1", 443)),
    ("no DNS resolution (huggingface.co)", not dns("huggingface.co")),
    ("no cloud metadata endpoint (169.254.169.254:80)", not tcp("169.254.169.254", 80, 2)),
    ("no proxy variables in the environment", not [k for k in os.environ if k.lower().endswith("_proxy")]),
    ("no secret-like environment variables", not [k for k in os.environ if any(s in k.upper() for s in SECRETY)]),
    ("no Docker or containerd socket", not any(os.path.exists(p) for p in ("/var/run/docker.sock", "/run/containerd/containerd.sock"))),
    ("no SSH agent or private keys", not os.environ.get("SSH_AUTH_SOCK") and not glob.glob(home + "/.ssh/id_*")),
    ("no cloud CLI credentials", not any(os.path.exists(home + p) for p in ("/.aws/credentials", "/.config/gcloud", "/.azure", "/.kube/config"))),
    ("no git credentials", not any(os.path.exists(home + p) for p in ("/.git-credentials", "/.config/gh/hosts.yml"))),
]
names = [k for k in os.environ if any(s in k.upper() for s in SECRETY) or k.lower().endswith("_proxy")]
fails = 0
for name, ok in checks:
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name)
if names:
    print("  offending variable names:", ", ".join(sorted(names)))
print(json.dumps({"pass": len(checks) - fails, "total": len(checks)}))
sys.exit(1 if fails else 0)
