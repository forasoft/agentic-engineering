#!/usr/bin/env python3
"""memory_lint.py - check an agent memory file against the code it describes.

Usage: python3 memory_lint.py MEMORY.md REPO_DIR [--max-age-days 30] [--today YYYY-MM-DD]

Each entry is one Markdown list item. Expected shape (order of parts is free):
    - [MK-102, 2026-12-20] Decision text with `identifiers` in backticks. cites: mediakit/config.py::JITTER_ALARM_US

Checks, per entry:
  NO-SOURCE   no [ticket-or-PR, YYYY-MM-DD] tag, so nobody can trace or expire it
  STALE       older than --max-age-days and not re-verified
  CITE-MISSING  a cited path, or a path::symbol, does not exist in REPO_DIR
  GHOST-NAME  a backticked identifier that looks like code (CamelCase, snake_case, dotted, file.py)
              appears nowhere in REPO_DIR: the memory describes code that is not there
  DUPLICATE   the same text appears twice
Exit code 1 if any entry has a finding, so it can gate CI or a pre-run hook.
Standard library only. MIT licence. Fora Soft, 2026-12-20.
"""
import argparse, builtins, datetime as dt, pathlib, re, sys

TAG = re.compile(r"\[([A-Za-z][\w.-]*-?\d*[^,\]]*),\s*(\d{4}-\d{2}-\d{2})\]")
TAG_ALT = re.compile(r"\((?:[^)]*?)(\d{4}-\d{2}-\d{2})\)|\[(?:[^\]]*?)(\d{4}-\d{2}-\d{2})\]")
CITE = re.compile(r"cites?:\s*([^\s;]+(?:\s*,\s*[^\s;]+)*)")
TICK = re.compile(r"`([^`]+)`")
CODEISH = re.compile(r"^(?:[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+|[a-z_][a-z0-9]*(?:_[a-z0-9]+)+|[\w]+\.py|[A-Z][A-Z0-9]*_[A-Z0-9_]+)$")


def load_code(repo):
    text = {}
    for p in pathlib.Path(repo).rglob("*"):
        if p.is_file() and p.suffix in {".py", ".toml", ".md", ".cfg", ".ini", ".json", ".yaml", ".yml", ".ts", ".js", ".go", ".rs", ".c", ".h", ".cpp"} \
                and ".agent" not in p.parts and ".git" not in p.parts:
            try:
                text[str(p.relative_to(repo))] = p.read_text(errors="ignore")
            except OSError:
                pass
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("memory"); ap.add_argument("repo")
    ap.add_argument("--max-age-days", type=int, default=30)
    ap.add_argument("--today", default=dt.date.today().isoformat())
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.today)
    code = load_code(a.repo)
    blob = "\n".join(code.values())
    entries = [l.strip() for l in open(a.memory, encoding="utf-8") if l.strip().startswith("- ")]
    seen, bad = set(), 0
    for n, e in enumerate(entries, 1):
        f = []
        m = TAG.search(e) or TAG_ALT.search(e)
        date = None
        if m:
            date = next((g for g in m.groups() if g and re.fullmatch(r"\d{4}-\d{2}-\d{2}", g)), None)
        if not date:
            f.append("NO-SOURCE")
        elif (today - dt.date.fromisoformat(date)).days > a.max_age_days:
            f.append(f"STALE ({date})")
        for c in (CITE.search(e).group(1).split(",") if CITE.search(e) else []):
            path, _, sym = c.strip().partition("::")
            if path not in code:
                f.append(f"CITE-MISSING {path}")
            elif sym and sym not in code[path]:
                f.append(f"CITE-MISSING {path}::{sym}")
        for t in TICK.findall(e):
            t = t.strip().split("(")[0]
            if CODEISH.match(t) and t not in blob:
                f.append(f"GHOST-NAME {t}")
        for t in re.findall(r"\b[A-Z][a-zA-Z0-9]*(?:Error|Exception)\b", e):
            if t not in blob and not hasattr(builtins, t) and f"GHOST-NAME {t}" not in f:
                f.append(f"GHOST-NAME {t}")
        key = re.sub(r"\W+", " ", e.lower())
        if key in seen:
            f.append("DUPLICATE")
        seen.add(key)
        if f:
            bad += 1
            print(f"entry {n}: {'; '.join(f)}\n    {e[:160]}")
    print(f"{len(entries)} entries, {bad} with findings")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
