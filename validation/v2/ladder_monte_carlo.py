"""Monte Carlo study of the SEMplex 2.0 invariance ladder (complete data, MLR).

Two-factor population (F1 =~ y1..y4, F2 =~ z1..z4, factor correlation .40), two groups. Group 2 has a different latent
mean and a larger F1 variance, which measurement invariance allows. Scenarios:

  A  full invariance, n = 200 + 200            (Type I error of the scaled difference tests and of the delta-CFI rule)
  B  full invariance, n = 300 + 100            (unbalanced groups)
  C  full invariance, n = 100 + 100            (small groups)
  D  one loading differs (y2: .70 vs .50)       (power at the metric step; recovery of the loading by the score test)
  E  one intercept differs (z3: +0.30)          (power at the scalar step; recovery of the intercept by the score test)
  F  as E with n = 400 + 400
  G  as D with n = 400 + 400

Usage:  python validation/v2/ladder_monte_carlo.py run 500 <shard> <n_shards>   (one process per shard), then
        python validation/v2/ladder_monte_carlo.py merge 500   ->  validation/v2/results/mc_ladder.json
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "public", "engine"))
from semplex import lik  # noqa: E402

MODEL = "F1 =~ y1 + y2 + y3 + y4\nF2 =~ z1 + z2 + z3 + z4"
LAM1 = np.array([.80, .70, .75, .65])
LAM2 = np.array([.80, .70, .75, .65])
PHI = 0.40
SCEN = {
    "A": dict(n=(200, 200), what="null"),
    "B": dict(n=(300, 100), what="null"),
    "C": dict(n=(100, 100), what="null"),
    "D": dict(n=(200, 200), what="loading", target=("F1", "=~", "y2"), delta=-0.20),
    "E": dict(n=(200, 200), what="intercept", target=("z3", "~1", "1"), delta=0.30),
    "F": dict(n=(400, 400), what="intercept", target=("z3", "~1", "1"), delta=0.30),
    "G": dict(n=(400, 400), what="loading", target=("F1", "=~", "y2"), delta=-0.20),
}


def simulate(sc, rng):
    rows = []
    for g, n in enumerate(sc["n"]):
        v1 = 1.0 if g == 0 else 1.2
        mu = np.array([0.0, 0.0]) if g == 0 else np.array([0.3, 0.2])
        cov = np.array([[v1, PHI * np.sqrt(v1)], [PHI * np.sqrt(v1), 1.0]])
        F = rng.multivariate_normal(mu, cov, size=n)
        l1, l2 = LAM1.copy(), LAM2.copy()
        tau1, tau2 = np.zeros(4), np.zeros(4)
        if g == 1 and sc["what"] == "loading":
            l1[1] += sc["delta"]
        if g == 1 and sc["what"] == "intercept":
            tau2[2] += sc["delta"]
        Y = tau1 + F[:, [0]] * l1 + rng.standard_normal((n, 4)) * np.sqrt(1 - LAM1 ** 2)
        Z = tau2 + F[:, [1]] * l2 + rng.standard_normal((n, 4)) * np.sqrt(1 - LAM2 ** 2)
        d = pd.DataFrame(np.column_stack([Y, Z]), columns=["y1", "y2", "y3", "y4", "z1", "z2", "z3", "z4"])
        d["g"] = "g%d" % (g + 1)
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def one(task):
    name, rep, seed = task
    sc = SCEN[name]
    rng = np.random.default_rng(seed)
    df = simulate(sc, rng)
    t0 = time.time()
    out = {"scen": name, "rep": rep, "ok": False}
    try:
        res = lik.invariance(MODEL, df, "g", estimator="MLR", missing="listwise", proposals=True)
        steps = {s["to"]: s for s in res["steps"]}
        out.update(ok=True, sec=time.time() - t0)
        for lv in ("metric", "scalar", "strict"):
            s = steps.get(lv)
            if s is None:
                continue
            out[lv] = {"p": s["p"], "dchi2": s["dchi2"], "ddf": s["ddf"], "dcfi": s["dcfi"], "drmsea": s["drmsea"],
                       "flag_cfi": bool(s["flag_cfi"]), "flag_chen": bool(s["flag_chen"])}
        # the flag lives one level above the fit measures: res["fits"][level]["converged"]; a missing flag counts as not converged
        out["conv"] = all(bool(res["fits"][lv].get("converged", False)) for lv in res["fits"])
        out["heywood"] = any(len(h) > 0 for lv in res["fits"] for h in res["fits"][lv].get("heywood", []))
        out["n_levels"] = len(res["fits"])
        tgt = sc.get("target")
        if tgt:
            lv = "metric" if sc["what"] == "loading" else "scalar"
            props = res["proposals"].get(lv, [])
            props = sorted(props, key=lambda r: -r["lm"])
            rank = next((i + 1 for i, r in enumerate(props) if (r["lhs"], r["op"], r["rhs"]) == tgt), None)
            out["rank"] = rank
            out["n_cand"] = len(props)
            planted = next((r for r in props if (r["lhs"], r["op"], r["rhs"]) == tgt), None)
            out["target_p"] = planted["p"] if planted else None
    except Exception as e:  # keep the study running; non-convergence is counted
        out["err"] = str(e)[:160]
    return out


def summarize(rs):
    out = {}
    for name in SCEN:
        R = [r for r in rs if r["scen"] == name]
        ok = [r for r in R if r["ok"]]
        d = {"reps": len(R), "ok": len(ok), "all_levels_converged": sum(1 for r in ok if r.get("conv")),
             "any_heywood_case": sum(1 for r in ok if r.get("heywood")), "errors": len(R) - len(ok)}
        for lv in ("metric", "scalar", "strict"):
            v = [r[lv] for r in ok if lv in r]
            if v:
                d[lv] = {"reject_05": float(np.mean([x["p"] < .05 for x in v])), "flag_cfi": float(np.mean([x["flag_cfi"] for x in v])),
                         "flag_chen": float(np.mean([x["flag_chen"] for x in v])), "median_dcfi": float(np.median([x["dcfi"] for x in v])),
                         "n": len(v)}
        rk = [r["rank"] for r in ok if r.get("rank") is not None]
        if SCEN[name].get("target"):
            d["top1"] = float(np.mean([x == 1 for x in rk])) if rk else None
            d["top3"] = float(np.mean([x <= 3 for x in rk])) if rk else None
            d["target_p_lt_05"] = float(np.mean([(r.get("target_p") is not None and r["target_p"] < .05) for r in ok]))
            # the application shows release proposals only for steps that are flagged (delta CFI rule) or significant (p < .05)
            lv = "metric" if SCEN[name]["what"] == "loading" else "scalar"
            shown = [r for r in ok if r[lv]["flag_cfi"] or r[lv]["p"] < .05]
            d["proposals_shown"] = len(shown)
            d["proposals_shown_and_top1"] = sum(1 for r in shown if r.get("rank") == 1)
        d["median_sec"] = float(np.median([r["sec"] for r in ok])) if ok else None
        out[name] = d
    return out


def build_tasks(reps, only):
    return [(name, r, 20261201 + 1000 * i + r) for i, name in enumerate(SCEN) if name in only for r in range(reps)]


def merge(outdir, reps):
    rs = []
    for f in sorted(os.listdir(outdir)):
        if f.startswith("mc_ladder_shard") and f.endswith(".json"):
            rs += json.load(open(os.path.join(outdir, f)))["raw"]
    summ = summarize(rs)
    json.dump({"reps": reps, "estimator": "MLR", "summary": summ, "raw": sorted(rs, key=lambda r: (r["scen"], r["rep"]))},
              open(os.path.join(outdir, "mc_ladder.json"), "w"), separators=(",", ":"))
    return summ


if __name__ == "__main__":
    # python ladder_monte_carlo.py run <reps> <shard> <n_shards>   (one process per shard: no multiprocessing needed)
    # python ladder_monte_carlo.py merge <reps>
    outdir = os.path.join(HERE, "results")
    os.makedirs(outdir, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "merge"
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    if cmd == "run":
        shard, nsh = int(sys.argv[3]), int(sys.argv[4])
        tasks = build_tasks(reps, list(SCEN))[shard::nsh]
        t0 = time.time()
        rs = []
        for k, task in enumerate(tasks):
            rs.append(one(task))
            if (k + 1) % 100 == 0:
                print("shard", shard, k + 1, "/", len(tasks), round(time.time() - t0), "s", flush=True)
        json.dump({"shard": shard, "raw": rs, "seconds": time.time() - t0}, open(os.path.join(outdir, "mc_ladder_shard%d.json" % shard), "w"), separators=(",", ":"))
    else:
        print(json.dumps(merge(outdir, reps), indent=1))
