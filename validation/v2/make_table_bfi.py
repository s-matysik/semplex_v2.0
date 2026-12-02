"""Table 1 of the SEMplex 2.0 update article (psych::bfi, gender invariance), written from validation/v2/results/bfi_semplex.json.
    python validation/v2/make_table_bfi.py <repository root>   ->  validation/v2/results/table1_bfi.tex and table1_bfi.md
Delta chi-square is the Satorra-Bentler scaled difference; delta CFI is computed from scaled CFI (more constrained minus preceding model)."""
import json
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
R = os.path.join(ROOT, "validation", "v2", "results")
b = json.load(open(os.path.join(R, "bfi_semplex.json"), encoding="utf-8"))
NAMES = {"metric": "Configural to metric", "scalar": "Metric to scalar", "strict": "Scalar to strict"}


def p_txt(p):
    return "<.001" if p < 0.001 else f"{p:.3f}".lstrip("0")


def cell(s):
    sign = "+" if s["dcfi"] >= 0 else "-"
    return f"{s['dchi2']:.1f} ({s['ddf']})", p_txt(s["p"]), f"{sign}{abs(s['dcfi']):.4f}"


rows = []
for sf, sl in zip(b["fiml"]["steps"], b["listwise"]["steps"]):
    rows.append((NAMES[sf["to"]], cell(sf), cell(sl), sf["flag_cfi"], sf["p"] < 0.05))
md = ["| Step | FIML: delta chi-square (df) | p | delta CFI | Listwise: delta chi-square (df) | p | delta CFI |", "|---|---|---|---|---|---|---|"]
tex = []
for name, a, c, fl, rej in rows:
    md.append(f"| {name} | {a[0]} | {a[1]} | {a[2]} | {c[0]} | {c[1]} | {c[2]} |")
    f = lambda t: t.replace("<", "$<$").replace("-", "$-$")
    tex.append(f"{name} & {a[0]} & {f(a[1])} & {f(a[2])} & {c[0]} & {f(c[1])} & {f(c[2])} \\\\\n\\hline")
open(os.path.join(R, "table1_bfi.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
open(os.path.join(R, "table1_bfi.tex"), "w", encoding="utf-8").write("\n".join(tex) + "\n")
print("\n".join(md))
for key in ("fiml", "listwise"):
    sc = b[key]["proposals"].get("scalar", [])
    if sc:
        print(f"{key}: first release candidate at the scalar step: {sc[0]['lhs']} {sc[0]['op']}, LM = {sc[0]['lm']:.2f}")
