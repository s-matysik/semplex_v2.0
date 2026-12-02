"""Agreement of SEMplex 2.0 with lavaan 0.7.2 on the version 2 features (mean structures, FIML, MLR, multigroup invariance).

Reads tests/fixtures/lavaan_v2.json (written by lavaan_reference_v2.R), refits every case with the SEMplex engine and writes
validation/v2/results/agreement_v2.json. The normalized difference is d = |x_S - x_R| / max(1, |x_R|), as in the version 1 article
(absolute difference for |x_R| <= 1, relative difference otherwise).

    python validation/v2/semplex_vs_lavaan_v2.py
"""
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "public", "engine"))
from semplex import lik as L  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures")
REF = json.load(open(os.path.join(FIX, "lavaan_v2.json"), encoding="utf-8"))
M3, MS = REF["M3"], REF["MS"]
OBS9 = [f"x{i}" for i in range(1, 10)]
EQ = {"configural": (), "metric": ("loadings",), "scalar": ("loadings", "intercepts"), "strict": ("loadings", "intercepts", "residuals"),
      "regressions": ("loadings", "intercepts", "residuals", "regressions")}
FITMAP = {"chi2": "chisq", "pvalue": "pvalue", "cfi": "cfi", "tli": "tli", "rmsea": "rmsea", "rmsea_lo": "rmsea.ci.lower", "rmsea_hi": "rmsea.ci.upper",
          "srmr": "srmr", "aic": "aic", "bic": "bic", "loglik": "logl", "chi2_base": "baseline.chisq", "chi2_scaled": "chisq.scaled",
          "scaling": "chisq.scaling.factor", "pvalue_scaled": "pvalue.scaled", "cfi_scaled": "cfi.scaled", "tli_scaled": "tli.scaled",
          "rmsea_scaled": "rmsea.scaled"}
INTEGER = {"df": "df", "npar": "npar"}
REC = []   # (category, design, d)


def d_norm(x, r):
    return abs(x - r) / max(1.0, abs(r))


def rec(cat, design, x, r):
    if isinstance(r, (int, float)) and r == r and x == x:
        REC.append((cat, design, d_norm(float(x), float(r))))


def compare_fit(lf, ref, design):
    for k, v in FITMAP.items():
        if k in lf.fit and v in ref:
            rec("Fit statistics and indices", design, lf.fit[k], ref[v])
    for k, v in INTEGER.items():
        rec("Degrees of freedom and parameter counts", design, lf.fit[k], ref[v])


def compare_params(lf, ref_params, design):
    ref = {(int(r["group"]), r["lhs"], r["op"], r["rhs"] if r["rhs"] != "" else "1"): r for r in ref_params}
    for r in L.param_rows(lf):
        x = ref.get((r["group"] + 1, r["lhs"], r["op"], r["rhs"]))
        if x is None or not r["free"]:
            continue
        rec("Unstandardized estimates (incl. intercepts, latent means)", design, r["est"], x["est"])
        if isinstance(x.get("se"), (int, float)):
            rec("Standard errors", design, r["se"], x["se"])
        if isinstance(x.get("std.all"), (int, float)) and r["op"] != "~1":
            rec("Standardized estimates", design, r["std"], x["std.all"])


def main():
    hs = pd.read_csv(os.path.join(FIX, "hs_school.csv"))
    hsm = pd.read_csv(os.path.join(FIX, "hs_mar.csv"))
    syn = pd.read_csv(os.path.join(FIX, "syn3.csv"))
    data = {"hs": hs, "hsm": hsm, "syn3": syn}
    t0 = time.time()
    for key, ds, est, miss in [("hs_ms_ML", "hs", "ML", "listwise"), ("hs_ms_MLM", "hs", "MLM", "listwise"), ("hs_ms_MLR", "hs", "MLR", "listwise"),
                               ("hsm_fiml_ML", "hsm", "ML", "fiml"), ("hsm_fiml_MLR", "hsm", "MLR", "fiml")]:
        lf = L.fit(M3, data[ds][OBS9], estimator=est, missing=miss)
        design = f"single group, {est}, {'FIML' if miss == 'fiml' else 'complete data'}"
        compare_fit(lf, REF["single"][key]["fit"], design)
        compare_params(lf, REF["single"][key]["params"], design)
    g1 = syn[syn["group"] == "G1"].drop(columns="group")
    for key, est in (("syn_sem_fiml_ML", "ML"), ("syn_sem_fiml_MLR", "MLR")):
        lf = L.fit(MS, g1, estimator=est, missing="fiml")
        design = f"single group SEM with a path, {est}, FIML"
        compare_fit(lf, REF["single"][key]["fit"], design)
        compare_params(lf, REF["single"][key]["params"], design)
    cases = [("hs_ML", "hs", "school", M3, "ML", "listwise", ()), ("hs_MLM", "hs", "school", M3, "MLM", "listwise", ()),
             ("hs_MLR", "hs", "school", M3, "MLR", "listwise", ()), ("hs_partial_ML", "hs", "school", M3, "ML", "listwise", ("x3~1",)),
             ("hsm_fiml_ML", "hsm", "school", M3, "ML", "fiml", ()), ("hsm_fiml_MLR", "hsm", "school", M3, "MLR", "fiml", ()),
             ("syn3_fiml_ML", "syn3", "group", MS, "ML", "fiml", ()), ("syn3_fiml_MLR", "syn3", "group", MS, "MLR", "fiml", ()),
             ("syn3_partial_fiml_ML", "syn3", "group", MS, "ML", "fiml", ("F1=~y3", "z2~1"))]
    for key, ds, grp, model, est, miss, partial in cases:
        levels = ["configural", "metric", "scalar", "strict"] + (["regressions"] if key in ("syn3_fiml_ML", "syn3_fiml_MLR") else [])
        fits = {}
        for lv in levels:
            lf = L.fit(model, data[ds], group=grp, estimator=est, missing=miss, equal=EQ[lv], partial=partial if lv in ("scalar", "strict", "regressions") else ())
            fits[lv] = lf
            design = f"{len(lf.groups)} groups, {est}, {'FIML' if miss == 'fiml' else 'complete data'}"
            compare_fit(lf, REF["multi"][key]["fits"][lv]["fit"], design)
            compare_params(lf, REF["multi"][key]["fits"][lv]["params"], design)
        method = "lrt_standard" if est == "ML" else "lrt_sb2001"
        if REF["multi"][key].get(method):
            names = list(fits)
            for i in range(1, len(names)):
                c = L.compare(fits[names[i]], fits[names[i - 1]])
                r = [x for x in REF["multi"][key][method] if x["_row"] == names[i]][0]
                design = f"{len(fits[names[i]].groups)} groups, {est}, {'FIML' if miss == 'fiml' else 'complete data'}"
                if isinstance(r["Chisq diff"], (int, float)):
                    rec("Chi-square difference tests (scaled for MLM and MLR)", design, c["dchi2"], r["Chisq diff"])
                    rec("Chi-square difference tests (scaled for MLM and MLR)", design, c["p"], r["Pr(>Chisq)"])
    # latent means (scalar models)
    lf = L.fit(MS, syn, group="group", missing="fiml", equal=EQ["scalar"])
    ref = [r for r in REF["multi"]["syn3_fiml_ML"]["fits"]["scalar"]["params"] if r["op"] == "~1" and r["lhs"] in ("F1", "F2") and r["group"] > 1]
    for r in L.latent_means(lf):
        x = [q for q in ref if q["group"] == r["group"] + 1 and q["lhs"] == r["lhs"]][0]
        rec("Latent means of groups 2 and 3", "3 groups, ML, FIML", r["est"], x["est"])
        rec("Latent means of groups 2 and 3", "3 groups, ML, FIML", r["se"], x["se"])
    # score tests (complete data only: lavTestScore uses expected information)
    sj = json.load(open(os.path.join(FIX, "lavaan_v2_score_hs.json"), encoding="utf-8"))
    pl = {r["plabel"]: (r["lhs"], r["op"], r["rhs"], int(r["group"])) for r in sj["partable"]}
    lfh = L.fit(M3, hs, group="school", equal=EQ["scalar"])
    got = {(r["lhs"], r["op"], r["rhs"], q["group"]): q["lm"] for r in L.release_scores(lfh) for q in r["per_group"]}
    for r in sj["uni"]:
        a, b = pl.get(r["lhs"]), pl.get(r["rhs"])
        if a and b and a[:3] == b[:3]:
            rec("Score tests for releasing constraints (lavTestScore)", "2 groups, ML, complete data", got[(a[0], a[1], a[2] or "1", b[3] - 1)], r["X2"])
    df = pd.DataFrame(REC, columns=["category", "design", "d"])
    summ = []
    for cat, g in df.groupby("category", sort=False):
        summ.append({"category": cat, "n": int(len(g)), "max_d": float(g["d"].max()), "median_d": float(g["d"].median())})
    by_design = [{"design": k, "n": int(len(g)), "max_d": float(g["d"].max())} for k, g in df.groupby("design", sort=False)]
    out = {"lavaan": REF["versions"]["lavaan"], "semTools": REF["versions"]["semTools"], "total_quantities": int(len(df)),
           "max_d": float(df["d"].max()), "median_d": float(df["d"].median()), "by_category": summ, "by_design": by_design,
           "seconds": round(time.time() - t0, 1),
           "note": "d = |x_SEMplex - x_lavaan| / max(1, |x_lavaan|); the 1e-4 acceptance threshold of the version 1 article applies."}
    path = os.path.join(HERE, "results", "agreement_v2.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, "w", encoding="utf-8"), indent=1)
    print(f"{out['total_quantities']} quantities compared, max d = {out['max_d']:.2e}, median d = {out['median_d']:.2e}")
    for s in summ:
        print(f"  {s['category']:<62}{s['n']:>6}  max d = {s['max_d']:.2e}")
    return 0 if out["max_d"] < 1e-4 else 1


if __name__ == "__main__":
    sys.exit(main())
