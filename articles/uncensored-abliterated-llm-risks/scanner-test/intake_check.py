#!/usr/bin/env python3
"""intake_check.py - read-only intake checks for third-party model files.

Never loads, unpickles or executes the file. Fails closed: anything it cannot
parse or does not recognise is FLAGGED, not passed.

  python3 intake_check.py [--manifest sha256.json] FILE...
Exit code 1 if any file is FLAGGED.

Checks
  1. Real format by magic bytes vs file extension.
  2. Pickle (raw or inside a PyTorch zip): every imported global against an allowlist.
  3. safetensors: header length, JSON, offsets inside the buffer, no overlaps, sizes match dtype.
  4. GGUF: header counts sane for the file size; chat template free of Python attribute access.
  5. SHA-256 against a manifest you pinned from the publisher (the only check that sees edited weights).
"""
import hashlib, json, pickletools, re, struct, sys, zipfile, os

ALLOWED_GLOBALS = {
    ("collections", "OrderedDict"), ("torch._utils", "_rebuild_tensor_v2"),
    ("torch._utils", "_rebuild_parameter"), ("torch", "FloatStorage"), ("torch", "HalfStorage"),
    ("torch", "BFloat16Storage"), ("torch", "LongStorage"), ("torch", "IntStorage"),
    ("numpy.core.multiarray", "_reconstruct"), ("numpy", "ndarray"), ("numpy", "dtype"),
}
EXT = {".safetensors": "safetensors", ".gguf": "gguf", ".pt": "torch-zip", ".pth": "torch-zip",
       ".bin": "pickle|torch-zip", ".pkl": "pickle", ".npy": "npy", ".ckpt": "torch-zip"}
DTYPE_SIZE = {"F64": 8, "F32": 4, "F16": 2, "BF16": 2, "I64": 8, "I32": 4, "I16": 2, "I8": 1, "U8": 1, "BOOL": 1,
              "F8_E4M3": 1, "F8_E5M2": 1}
TEMPLATE_BAD = re.compile(r"__\w+__|\bimport\b|\bos\.|subprocess|\beval\b|\bexec\b|getattr|globals")

def sniff(b):
    if b[:4] == b"GGUF": return "gguf"
    if b[:4] == b"PK\x03\x04": return "zip"
    if b[:6] == b"7z\xbc\xaf\x27\x1c": return "7z"
    if b[:6] == b"\x93NUMPY": return "npy"
    if b[:1] == b"\x80" and b[1:2] in (b"\x02", b"\x03", b"\x04", b"\x05"): return "pickle"
    if len(b) >= 9 and b[8:9] == b"{": return "safetensors"
    return "unknown"

def pickle_globals(data):
    found, strings, err = [], [], None
    try:
        for op, arg, _ in pickletools.genops(data):
            if op.name in ("SHORT_BINUNICODE", "BINUNICODE", "UNICODE", "BINUNICODE8"):
                strings.append(arg)
            elif op.name == "GLOBAL":
                found.append(tuple(arg.split(" ", 1)))
            elif op.name == "STACK_GLOBAL":
                found.append((strings[-2], strings[-1]) if len(strings) >= 2 else ("?", "?"))
    except Exception as e:  # truncated or corrupted stream: report what we saw, fail closed
        err = f"{type(e).__name__}: {e}"
    return found, err

def check_pickle(data, why):
    gl, err = pickle_globals(data)
    bad = [f"{m}.{n}" for m, n in gl if (m, n) not in ALLOWED_GLOBALS]
    if bad: why.append("pickle imports not on allowlist: " + ", ".join(bad))
    if err: why.append("pickle stream does not parse cleanly (" + err[:60] + ")")

def check_safetensors(path, size, why):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        if n > size - 8: why.append(f"header length {n} > file size {size}"); return
        try: hdr = json.loads(f.read(n))
        except Exception: why.append("header is not valid JSON"); return
    buf = size - 8 - n; spans = []
    for k, v in hdr.items():
        if k == "__metadata__": continue
        s, e = v["data_offsets"]; spans.append((s, e, k))
        if e > buf or s > e: why.append(f"tensor {k} offsets outside data buffer")
        need = DTYPE_SIZE.get(v["dtype"], 0)
        for d in v["shape"]: need *= d
        if need != e - s: why.append(f"tensor {k} size does not match dtype x shape")
    spans.sort()
    for (s1, e1, k1), (s2, e2, k2) in zip(spans, spans[1:]):
        if s2 < e1: why.append(f"tensors {k1} and {k2} overlap")

def check_gguf(path, size, why):
    with open(path, "rb") as f:
        _, ver, nt, nkv = struct.unpack("<4sIQQ", f.read(24))
    if nt > size // 32 or nkv > size // 16:
        why.append(f"GGUF header claims {nt} tensors / {nkv} keys for a {size}-byte file"); return
    try:
        import gguf
        r = gguf.GGUFReader(path)
        fld = r.fields.get("tokenizer.chat_template")
        if fld is not None:
            tpl = bytes(fld.parts[fld.data[0]]).decode("utf-8", "replace")
            m = TEMPLATE_BAD.search(tpl)
            if m: why.append(f"chat template contains '{m.group(0)}' (template injection pattern)")
    except Exception as e:
        why.append(f"GGUF does not parse ({type(e).__name__})")

def check(path, manifest):
    why, warn = [], []
    data = open(path, "rb").read(); size = len(data)
    fmt = sniff(data[:16]); ext = os.path.splitext(path)[1].lower()
    expect = EXT.get(ext)
    if fmt in ("zip",): real = "torch-zip"
    else: real = fmt
    if expect and real not in expect.split("|"):
        why.append(f"extension {ext} but content is {real}")
    if fmt == "pickle": check_pickle(data, why)
    elif fmt == "zip":
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith(".pkl"): check_pickle(z.read(n), why)
    elif fmt == "safetensors": check_safetensors(path, size, why)
    elif fmt == "gguf": check_gguf(path, size, why)
    elif fmt == "npy":
        if b"'descr': '|O'" in data[:256]: why.append("npy with object dtype (pickled)")
    else: why.append(f"unsupported container '{fmt}': unpack and re-check by hand")
    sha = hashlib.sha256(data).hexdigest()
    name = os.path.basename(path)
    if name in manifest:
        if manifest[name] != sha: why.append("SHA-256 differs from pinned manifest")
    else: warn.append("not pinned in manifest")
    return ("FLAG" if why else "PASS"), why, warn, sha

if __name__ == "__main__":
    args = sys.argv[1:]; manifest = {}
    if args and args[0] == "--manifest":
        manifest = json.load(open(args[1])); args = args[2:]
    flagged = 0
    for p in args:
        v, why, warn, sha = check(p, manifest)
        flagged += v == "FLAG"
        print(json.dumps({"file": os.path.basename(p), "verdict": v, "reasons": why, "warnings": warn, "sha256": sha[:16]}))
    sys.exit(1 if flagged else 0)
