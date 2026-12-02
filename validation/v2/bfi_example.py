"""SEMplex 2.0 on psych::bfi (run bfi_example.R first, it writes validation/v2/data/bfi_NA.csv): invariance of Neuroticism and
Agreeableness across gender with FIML + MLR and with listwise deletion + MLR; agreement with lavaan on the same data.

    python validation/v2/bfi_example.py
"""
import json
import os
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "public", "engine"))
from semplex import lik as L  # noqa: E402

MODEL = "N =~ N1 + N2 + N3 + N4 + N5\nA =~ A1 + A2 + A3 + A4 + A5"
d = pd.read_csv(os.path.join(HERE, "data", "bfi_NA.csv"))
ref = json.load(open(os.path.join(HERE, "results", "bfi_lavaan.json")))
out = {"n_total": len(d), "n_complete_rows": int(d.dropna().shape[0]), "group_n": d["gender"].value_counts().to_dict(), "timing_s": {}}
worst = 0.0
for miss, key in (("fiml", "fiml"), ("listwise", "listwise")):
    t0 = time.time()
    res = L.invariance(MODEL, d, "gender", estimator="MLR", missing=miss, proposals=True)
    out["timing_s"][miss] = round(time.time() - t0, 1)
    out[key] = {"fits": {lv: {k: res["fits"][lv]["fit"][k] for k in ("chi2", "df", "chi2_scaled", "scaling", "cfi_scaled", "tli_scaled", "rmsea_scaled", "srmr", "n")} for lv in res["levels"]},
                "steps": [{k: s[k] for k in ("from", "to", "dchi2", "ddf", "p", "dcfi", "drmsea", "dsrmr", "flag_cfi", "flag_chen")} for s in res["steps"]],
                "proposals": {lv: [{k: r[k] for k in ("lhs", "op", "rhs", "lm", "p")} for r in rs[:4]] for lv, rs in res["proposals"].items()},
                "latent_means": [{k: r[k] for k in ("group_label", "lhs", "est", "se", "z", "p", "d")} for r in res["latent_means"]]}
    for lv in res["levels"]:
        rf = ref[key]["fits"][lv]
        mine = res["fits"][lv]["fit"]
        for a, b in (("chi2", "chisq"), ("chi2_scaled", "chisq.scaled"), ("cfi_scaled", "cfi.scaled"), ("rmsea_scaled", "rmsea.scaled"), ("srmr", "srmr"), ("loglik", "logl")):
            if a in mine and isinstance(rf.get(b), (int, float)):
                worst = max(worst, abs(mine[a] - rf[b]) / max(1.0, abs(rf[b])))
out["max_d_vs_lavaan_fit"] = worst
json.dump(out, open(os.path.join(HERE, "results", "bfi_semplex.json"), "w"), indent=1)
for key in ("fiml", "listwise"):
    print("==", key, "N used per level:", {lv: v["n"] for lv, v in out[key]["fits"].items()})
    for lv, v in out[key]["fits"].items():
        print(f"  {lv:<11} chi2s={v['chi2_scaled']:.2f} df={v['df']} CFIs={v['cfi_scaled']:.3f} RMSEAs={v['rmsea_scaled']:.3f} SRMR={v['srmr']:.3f}")
    for s in out[key]["steps"]:
        print(f"  {s['from']}->{s['to']}: dchi2={s['dchi2']:.2f} (df {s['ddf']}) p={s['p']:.4f} dCFI={s['dcfi']:.4f} dRMSEA={s['drmsea']:.4f} chen={s['flag_chen']}")
print("rows:", out["n_total"], "complete:", out["n_complete_rows"], "| max d vs lavaan (fit measures):", f"{worst:.2e}", "| timing", out["timing_s"])
