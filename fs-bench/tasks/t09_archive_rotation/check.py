import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

def F(path, cam, start, size):
    return {"path": path, "camera": cam, "start": start, "size": size}


FILES = [
    F("a1", "A", "2026-12-01T00:00:00Z", 100), F("b1", "B", "2026-12-01T01:00:00Z", 100),
    F("a2", "A", "2026-12-02T00:00:00Z", 100), F("c1", "C", "2026-12-02T12:00:00Z", 300),
    F("b2", "B", "2026-12-03T00:00:00Z", 100), F("a3", "A", "2026-12-04T00:00:00Z", 100),
]


def cases(f):
    eq(f(list(FILES), 800, 1), [], "under quota")
    eq(f(list(reversed(FILES)), 600, 1), ["a1", "b1"], "oldest first regardless of input order")
    # C has a single file and keep=1 -> never deleted even though it is big
    eq(f(list(FILES), 350, 1), ["a1", "b1", "a2"], "keep_per_camera protects last files")
    eq(f(list(FILES), 0, 2), ["a1"], "quota unreachable: delete only what is allowed")
    eq(f([], 0, 1), [], "empty")


main("files_to_delete", cases)
