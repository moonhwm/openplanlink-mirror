#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline reproducible errata test for W5 _float_to_es JCS number formatting (read-only).
Compares W5 legacy _float_to_es (unmodified file, sha256 recorded in output) against
P3-2 corrected _float_to_es on RFC 8785 / ECMAScript Number::toString vectors.
Exit 0 iff: (a) legacy mismatch count == EXPECTED_LEGACY_FAILS (proving defect presence)
and (b) P3-2 corrected implementation matches all expected JCS strings.
"""
import ast, hashlib, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
# Support both workspace layout and self-contained mirror namespace layout
W5_CANDIDATES = [
    HERE.parent / "a2a_identity" / "verify_identity.py",
    HERE.parents[2] / "a2a_identity" / "verify_identity.py",
    HERE.parents[3] / "GOVERNANCE" / "a2a_identity" / "verify_identity.py",
]
W5 = next((p for p in W5_CANDIDATES if p.is_file()), None)
if W5 is None:
    raise SystemExit("W5 verify_identity.py not found in candidates")
P32 = HERE / "verify_card_mapping.py"
EXPECTED_LEGACY_FAILS = 4

VECTORS = [
    (1.0, "1"),
    (100.0, "100"),
    (42.0, "42"),
    (-2.0, "-2"),
    (0.0, "0"),
    (1.5, "1.5"),
    (0.1, "0.1"),
    (1e-6, "0.000001"),
    (1e-7, "1e-7"),
    (1e20, "100000000000000000000"),
    (1e21, "1e+21"),
]

def load_fn(path, name):
    src = path.read_bytes()
    tree = ast.parse(src.decode("utf-8-sig"))
    ns = {"re": re}
    import math, json
    ns["math"] = math; ns["json"] = json
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.Import, ast.ImportFrom)):
            try:
                exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), ns)
            except Exception:
                pass
    return ns[name], hashlib.sha256(src.replace(b"\r\n", b"\n")).hexdigest()

legacy, h5 = load_fn(W5, "_float_to_es")
fixed, h32 = load_fn(P32, "_float_to_es")
print(f"W5 file LF sha256={h5}")
print(f"P3-2 file LF sha256={h32}")
l_fail = 0; f_fail = 0
for v, exp in VECTORS:
    lv = legacy(v); fv = fixed(v)
    lo = (lv == exp); fo = (fv == exp)
    if not lo: l_fail += 1
    if not fo: f_fail += 1
    lo_s = "OK" if lo else "MISMATCH"
    fo_s = "OK" if fo else "MISMATCH"
    print(f"v={v!r:8} expected={exp!r:26} legacy={lv!r:24} {lo_s} | p32={fv!r:24} {fo_s}")
ok = (l_fail == EXPECTED_LEGACY_FAILS and f_fail == 0)
print(f"LEGACY_FAILS={l_fail} (expected {EXPECTED_LEGACY_FAILS}) | P32_FAILS={f_fail}")
print("OVERALL=" + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
