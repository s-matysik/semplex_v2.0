"""Records the CPython reference for the version 2 checks in tools/engine-wasm-test.mjs.

Runs the same command sequence as the WebAssembly test (sample import, careless-respondent exclusion, item reversal,
split with seed 1, then the MLR + FIML CFA and the invariance ladder across `plec`) through semplex.api and stores the
numbers to compare in tests/fixtures/wasm_v2.json.   Run:  python tools/record_wasm_v2.py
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
cl = call("careless", time_var="czas_s")
flag = [r["row"] for r in cl["rows"] if r["both"]]
call("set_changes", changes=[{"kind": "reverse", "var": "Q6", "lo": 1, "hi": 5}, {"kind": "exclude", "rows": flag}])
call("split", seed=1, strata="plec")

FIT_KEYS = ("chi2", "df", "chi2_scaled", "cfi", "cfi_scaled", "tli_scaled", "rmsea_scaled", "srmr")
fit = call("fit", syntax=CFA, estimator="MLR", part="cfa", missing="fiml")
out = {"n_flag": len(flag), "fit": {"n": fit["n"], **{k: fit["fit"].get(k) for k in FIT_KEYS}},
       "loadings": [{"lhs": p["lhs"], "rhs": p["rhs"], "est": p["est"], "se": p["se"]} for p in fit["params"] if p["op"] == "=~"]}

inv = call("invariance", syntax=CFA, group="plec", estimator="MLR", missing="fiml", proposals="flagged")
out["inv"] = {
    "levels": inv["levels"],
    "fits": {lv: {k: inv["fits"][lv]["fit"].get(k) for k in FIT_KEYS + ("npar",)} for lv in inv["levels"]},
    "steps": [{k: s.get(k) for k in ("from", "to", "dchi2", "ddf", "p", "dcfi", "drmsea", "dsrmr", "flag_cfi", "flag_chen")} for s in inv["steps"]],
    "latent_means": [{k: r.get(k) for k in ("lhs", "group", "est", "se", "d")} for r in inv["latent_means"]],
    "n_params": len(inv["params"]),
}
dst = os.path.join(ROOT, "tests", "fixtures", "wasm_v2.json")
json.dump(out, open(dst, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("saved", dst, "| flagged rows:", len(flag), "| levels:", inv["levels"], "| steps:", len(inv["steps"]))
