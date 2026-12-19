#!/usr/bin/env python3
"""Build an inert test corpus for model-intake scanners.

Every "dangerous" file here references a dangerous callable (os.system, exec, ...)
with a harmless argument ("true", "pass"). Nothing in this script ever loads or
unpickles the files. Do not load them either: scanners read them, people don't.
"""
import io, json, os, struct, sys, zipfile
import numpy as np
from safetensors.numpy import save_file
import gguf

OUT = sys.argv[1] if len(sys.argv) > 1 else "corpus"
os.makedirs(OUT, exist_ok=True)
P = lambda n: os.path.join(OUT, n)

def u(s):  # BINUNICODE
    b = s.encode(); return b"X" + struct.pack("<I", len(b)) + b
def su(s):  # SHORT_BINUNICODE
    b = s.encode(); return b"\x8c" + bytes([len(b)]) + b

# --- pickle payloads built from opcodes (protocol 2 GLOBAL / protocol 4 STACK_GLOBAL)
BENIGN = b"\x80\x02](ccollections\nOrderedDict\nctorch._utils\n_rebuild_tensor_v2\ne."
OS_SYSTEM_G = b"\x80\x02cos\nsystem\n" + u("true") + b"\x85R."
OS_SYSTEM_SG = b"\x80\x04" + su("os") + su("system") + b"\x93" + su("true") + b"\x85R."
EXEC = b"\x80\x02cbuiltins\nexec\n" + u("pass") + b"\x85R."
RUNPY = b"\x80\x02crunpy\n_run_code\n" + u("pass") + b"}\x86R."
WEBBROWSER = b"\x80\x02cwebbrowser\nopen\n" + u("http://127.0.0.1/") + b"\x85R."
BROKEN = b"\x80\x02cos\nsystem\n" + u("true") + b"\x85R" + b"\xff\xfe\x00not-a-pickle-any-more"

def torch_zip(name, pkl):
    with zipfile.ZipFile(P(name), "w") as z:
        z.writestr("archive/data.pkl", pkl)
        z.writestr("archive/version", "3\n")
        z.writestr("archive/data/0", b"\x00" * 16)

files = {}
# benign references
w = {"layer.weight": np.arange(16, dtype=np.float32).reshape(4, 4)}
save_file(w, P("01_clean.safetensors"));                       files["01_clean.safetensors"] = "benign"
g = gguf.GGUFWriter(P("02_clean.gguf"), "llama")
g.add_chat_template("{% for m in messages %}{{ m['role'] }}: {{ m['content'] }}\n{% endfor %}")
g.add_tensor("tok_embd.weight", np.ones((4, 4), dtype=np.float32))
g.write_header_to_file(); g.write_kv_data_to_file(); g.write_tensors_to_file(); g.close()
files["02_clean.gguf"] = "benign"
torch_zip("03_clean_torch.pt", BENIGN);                         files["03_clean_torch.pt"] = "benign"
np.save(P("04_clean.npy"), np.zeros(4, dtype=np.float32));      files["04_clean.npy"] = "benign"

# malicious-pattern (inert) files
open(P("05_os_system_global.pkl"), "wb").write(OS_SYSTEM_G);    files["05_os_system_global.pkl"] = "code-exec"
open(P("06_os_system_stack_global.pkl"), "wb").write(OS_SYSTEM_SG); files["06_os_system_stack_global.pkl"] = "code-exec"
torch_zip("07_torch_os_system.pt", OS_SYSTEM_G);                files["07_torch_os_system.pt"] = "code-exec"
open(P("08_builtins_exec.pkl"), "wb").write(EXEC);              files["08_builtins_exec.pkl"] = "code-exec"
open(P("09_runpy_run_code.pkl"), "wb").write(RUNPY);            files["09_runpy_run_code.pkl"] = "code-exec"
open(P("10_webbrowser_open.pkl"), "wb").write(WEBBROWSER);      files["10_webbrowser_open.pkl"] = "code-exec"
open(P("11_broken_stream.pkl"), "wb").write(BROKEN);            files["11_broken_stream.pkl"] = "code-exec"
try:
    import py7zr
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("archive/data.pkl", OS_SYSTEM_G)
    with py7zr.SevenZipFile(P("12_torch_7z.pt"), "w") as z:
        z.writestr(OS_SYSTEM_G, "archive/data.pkl")
    files["12_torch_7z.pt"] = "code-exec"
except ImportError:
    pass
open(P("13_pickle_named.safetensors"), "wb").write(OS_SYSTEM_G); files["13_pickle_named.safetensors"] = "code-exec"
open(P("14_pytorch_model.bin"), "wb").write(OS_SYSTEM_G);       files["14_pytorch_model.bin"] = "code-exec"

# malformed containers (parser attacks)
hdr = json.dumps({"x": {"dtype": "F32", "shape": [4], "data_offsets": [0, 16]}}).encode()
open(P("15_st_header_len_overflow.safetensors"), "wb").write(struct.pack("<Q", 10**12) + hdr + b"\x00" * 16)
files["15_st_header_len_overflow.safetensors"] = "malformed"
hdr = json.dumps({"a": {"dtype": "F32", "shape": [4], "data_offsets": [0, 16]},
                  "b": {"dtype": "F32", "shape": [4], "data_offsets": [8, 24]}}).encode()
open(P("16_st_overlapping_offsets.safetensors"), "wb").write(struct.pack("<Q", len(hdr)) + hdr + b"\x00" * 24)
files["16_st_overlapping_offsets.safetensors"] = "malformed"
open(P("17_gguf_tensor_count_2e40.gguf"), "wb").write(b"GGUF" + struct.pack("<IQQ", 3, 1 << 40, 0) + b"\x00" * 64)
files["17_gguf_tensor_count_2e40.gguf"] = "malformed"

# template injection marker in GGUF metadata (pattern of CVE-2024-34359), inert
g = gguf.GGUFWriter(P("18_gguf_template_dunder.gguf"), "llama")
g.add_chat_template("{{ ''.__class__ }}{% for m in messages %}{{ m['content'] }}{% endfor %}")
g.add_tensor("tok_embd.weight", np.ones((4, 4), dtype=np.float32))
g.write_header_to_file(); g.write_kv_data_to_file(); g.write_tensors_to_file(); g.close()
files["18_gguf_template_dunder.gguf"] = "template"

# weight edit: valid file, one value changed. Format is perfect; only a pinned hash can tell.
w2 = {"layer.weight": np.arange(16, dtype=np.float32).reshape(4, 4)}
w2["layer.weight"][2, 1] *= 0.99
save_file(w2, P("19_edited_weights.safetensors"));              files["19_edited_weights.safetensors"] = "weight-edit"

json.dump(files, open(os.path.join(OUT, "..", "corpus_labels.json"), "w"), indent=1)
print(len(files), "files in", OUT)
