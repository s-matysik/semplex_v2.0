"""Records the CPython reference for the browser test tools/e2e-browser.mjs.

The browser test imports the bundled sample without any data change (no exclusions, no reversal, no split), runs the
invariance ladder with the default four-factor model, grouping variable `plec`, MLR and FIML on all rows, and compares the
result with the numbers stored here.   Run:  python tools/record_e2e_groups.py
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "public", "engine"))
from semplex import api  # noqa: E402

CFA = "SAT =~ Q1 + Q2 + Q3\nLOY =~ Q4 + Q5 + Q6\nTRU =~ Q7 + Q8 + Q9\nVAL =~ Q10 + Q11 + Q12"


def call(fn, **args):
    r = json.loads(api.call(fn, json.dumps(args)))
    if not r["ok"]:
        raise RuntimeError(fn + ": " + r.get("message", ""))
    return r["result"]


sn = call("sniff", filename="lojalnosc_2026.csv", path=os.path.join(ROOT, "public", "samples", "lojalnosc_2026.csv"))
meta = json.load(open(os.path.join(ROOT, "public", "samples", "lojalnosc_2026.meta.json"), encoding="utf-8"))
call("import_data", columns=sn["columns"], missing_codes=sn["missing_codes"], sample_meta=meta)
inv = call("invariance", syntax=CFA, group="plec", estimator="MLR", missing="fiml", partial=[], part="all")
FIT_KEYS = ("chi2", "df", "chi2_scaled", "cfi_scaled", "rmsea_scaled", "srmr", "npar")
out = {
    "syntax": CFA,
    "levels": inv["levels"],
    "n": inv["n"] if "n" in inv else None,
    "fits": {lv: {k: inv["fits"][lv]["fit"].get(k) for k in FIT_KEYS} for lv in inv["levels"]},
    "steps": [{k: s.get(k) for k in ("from", "to", "dchi2", "ddf", "p", "dcfi")} for s in inv["steps"]],
    "latent_means": [{k: r.get(k) for k in ("lhs", "group", "est", "se")} for r in inv["latent_means"]],
}
dst = os.path.join(ROOT, "tests", "fixtures", "e2e_groups_v2.json")
json.dump(out, open(dst, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("saved", dst, "| steps:", [(s["to"], round(s["dchi2"], 4)) for s in out["steps"]])
