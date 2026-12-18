"""Shared helpers for FS-Bench task checkers. Standard library only."""
import importlib.util
import sys


def fail(msg):
    print("FAIL: " + msg)
    sys.exit(1)


def load(path, name):
    spec = importlib.util.spec_from_file_location("solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, name):
        fail("function %s is not defined" % name)
    return getattr(module, name)


def main(entry, cases):
    """Load the solution file given as argv[1] and run cases(fn)."""
    try:
        fn = load(sys.argv[1], entry)
        cases(fn)
    except SystemExit:
        raise
    except AssertionError as e:
        fail(str(e) or "assertion failed")
    except Exception as e:  # noqa: BLE001 - any crash is a failed task
        fail("%s: %s" % (type(e).__name__, str(e)[:300]))
    print("PASS")
    sys.exit(0)


def eq(got, want, label):
    assert got == want, "%s: expected %r, got %r" % (label, want, got)


def close(got, want, tol, label):
    assert isinstance(got, (int, float)), "%s: expected a number, got %r" % (label, got)
    assert abs(got - want) <= tol, "%s: expected %r (±%s), got %r" % (label, want, tol, got)
