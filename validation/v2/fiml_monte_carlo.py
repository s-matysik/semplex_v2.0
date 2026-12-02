"""Monte Carlo study: FIML versus listwise deletion in a two-factor model with a structural path (SEMplex 2.0).

Population: F1 =~ y1..y4 (loadings .80 .70 .75 .65), F2 =~ z1..z4 (.80 .70 .75 .65), F2 ~ F1 with standardized beta = .40,
unit-variance indicators, N = 300. Items y2, y4, z2, z4 are incomplete. MCAR: each is missing with probability m.
MAR: the probability depends on the fully observed marker of the same factor (logit slope 1.5, intercept calibrated so that the
mean probability equals m). Same complete data for both estimators in every replication.

Run (shards run in parallel as separate processes; ProcessPoolExecutor is not used because it fails on Windows):
    python validation/v2/fiml_monte_carlo.py --reps 500 --shard 0/6 --out validation/v2/results/mc_fiml_shard0.json
    python validation/v2/fiml_monte_carlo.py --merge validation/v2/results/mc_fiml_shard*.json --out validation/v2/results/mc_fiml.json
"""
import argparse
import glob
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from scipy import optimize, special

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "public", "engine"))
from semplex import lik as L  # noqa: E402
from semplex import sem as S  # noqa: E402

MODEL = "F1 =~ y1 + y2 + y3 + y4\nF2 =~ z1 + z2 + z3 + z4\nF2 ~ F1"
LAM = np.array([0.80, 0.70, 0.75, 0.65])
BETA = 0.40
N = 300
SEED0 = 20261201
CONDITIONS = [(mech, m) for mech in ("MCAR", "MAR") for m in (0.15, 0.40)]
INCOMPLETE = ["y2", "y4", "z2", "z4"]
MARKER = {"y2": "y1", "y4": "y1", "z2": "z1", "z4": "z1"}


def calibrate(m, slope=1.5):
    z = np.linspace(-6, 6, 4001)
    w = np.exp(-z ** 2 / 2) / np.sqrt(2 * np.pi)
    f = lambda a: np.sum(special.expit(a + slope * z) * w) * (z[1] - z[0]) - m
    return optimize.brentq(f, -12, 12)


A_MAR = {m: calibrate(m) for _, m in CONDITIONS}


def simulate(rng):
    f1 = rng.standard_normal(N)
    f2 = BETA * f1 + np.sqrt(1 - BETA ** 2) * rng.standard_normal(N)
    d = {}
    for j in range(4):
        d[f"y{j + 1}"] = LAM[j] * f1 + np.sqrt(1 - LAM[j] ** 2) * rng.standard_normal(N)
    for j in range(4):
        d[f"z{j + 1}"] = LAM[j] * f2 + np.sqrt(1 - LAM[j] ** 2) * rng.standard_normal(N)
    return pd.DataFrame(d)


def make_missing(df, mech, m, rng):
    out = df.copy()
    for v in INCOMPLETE:
        if mech == "MCAR":
            p = np.full(N, m)
        else:
            z = (df[MARKER[v]] - df[MARKER[v]].mean()) / df[MARKER[v]].std(ddof=0)
            p = special.expit(A_MAR[m] + 1.5 * z.to_numpy())
        out.loc[rng.random(N) < p, v] = np.nan
    return out


def summarise(rows, est_idx, loads_idx):
    return rows


def one_fit(df, method):
    try:
        if method == "listwise":
            d = df.dropna()
            f = S.fit_model(MODEL, data=d, estimator="ML", se=True)
            pt = S.param_table(f)
            conv, hey = bool(f.converged), bool(f.heywood)
            n = len(d)
        else:
            lf = L.fit(MODEL, df, estimator="ML", missing="fiml")
            pt = [r for r in L.param_rows(lf) if r["op"] != "~1"]
            conv, hey = bool(lf.converged), bool(lf.groups[0].heywood)
            n = lf.N
        b = [r for r in pt if r["op"] == "~" and r["lhs"] == "F2" and r["rhs"] == "F1"][0]
        lo = [r["std"] for r in pt if r["op"] == "=~"]
        return {"ok": bool(conv and not hey), "converged": conv, "heywood": hey, "beta": b["std"], "se": b["std_se"], "load": float(np.mean(lo)), "n": int(n)}
    except Exception as e:  # an exception is a failed fit; it is excluded from bias, SD and coverage and counted below
        return {"ok": False, "converged": False, "heywood": False, "error": type(e).__name__, "n": 0}


def run(reps, shard, nshard):
    res = {f"{mech}_{m}": {"listwise": [], "fiml": []} for mech, m in CONDITIONS}
    res["COMPLETE_0.0"] = {"complete": []}   # reference: the same complete data without deletion
    t0 = time.time()
    for r in range(reps):
        if r % nshard != shard:
            continue
        rng = np.random.default_rng([SEED0, r])
        full = simulate(rng)
        res["COMPLETE_0.0"]["complete"].append({"rep": r, **one_fit(full, "fiml")})
        for mech, m in CONDITIONS:
            miss = make_missing(full, mech, m, np.random.default_rng([SEED0, r, 1, int(m * 100), mech == "MAR"]))
            for method in ("listwise", "fiml"):
                res[f"{mech}_{m}"][method].append({"rep": r, **one_fit(miss, method)})
    return res, time.time() - t0


def merge(paths):
    out = {}
    for p in paths:
        part = json.load(open(p))["cells"]
        for k, v in part.items():
            for meth, rows in v.items():
                out.setdefault(k, {}).setdefault(meth, []).extend(rows)
    return out


def table(cells):
    rows = []
    for k, v in cells.items():
        mech, m = k.split("_")
        for meth, lst in v.items():
            ok = [x for x in lst if x["ok"]]
            bad = [x for x in lst if not x["ok"]]
            b = np.array([x["beta"] for x in ok])
            se = np.array([x["se"] for x in ok])
            cover = np.mean(np.abs(b - BETA) <= 1.959964 * se)
            rows.append({"mechanism": mech, "missing_rate": float(m), "method": meth, "reps": len(lst), "converged_admissible": len(ok),
                         "excluded": len(bad), "excluded_exception": sum(1 for x in bad if x.get("error")),
                         "excluded_not_converged": sum(1 for x in bad if not x.get("error") and not x.get("converged")),
                         "excluded_heywood_case": sum(1 for x in bad if not x.get("error") and x.get("converged") and x.get("heywood")),
                         "mean_n_used": float(np.mean([x["n"] for x in lst])), "beta_mean": float(b.mean()),
                         "bias_pct": float(100 * (b.mean() - BETA) / BETA), "empirical_sd": float(b.std(ddof=1)),
                         "mean_se": float(se.mean()), "rmse": float(np.sqrt(np.mean((b - BETA) ** 2))), "coverage95": float(cover),
                         "load_bias": float(np.mean([x["load"] for x in ok]) - float(LAM.mean()))})
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=500)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--out", required=True)
    ap.add_argument("--merge", nargs="*")
    a = ap.parse_args()
    if a.merge:
        paths = sorted(p for pat in a.merge for p in glob.glob(pat))
        cells = merge(paths)
        out = {"design": {"N": N, "beta_std": BETA, "loadings": LAM.tolist(), "conditions": CONDITIONS, "seed": SEED0, "a_mar": {str(k): v for k, v in A_MAR.items()}},
               "table": table(cells)}
        json.dump(out, open(a.out, "w"), indent=1)
        # raw per-replication rows of every cell (all fits, including the excluded ones), so that the table can be recomputed
        json.dump({"design": out["design"], "cells": cells}, open(os.path.splitext(a.out)[0] + "_raw.json", "w"), separators=(",", ":"))
        print(pd.DataFrame(out["table"]).round(3).to_string())
    else:
        i, n = (int(x) for x in a.shard.split("/"))
        cells, el = run(a.reps, i, n)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump({"cells": cells, "seconds": el, "shard": a.shard}, open(a.out, "w"))
        print("shard", a.shard, "done in", round(el), "s")
