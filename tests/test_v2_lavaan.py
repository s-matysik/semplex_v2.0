"""Agreement of the version 2 likelihood engine (mean structures, FIML, MLR, multigroup invariance) with lavaan 0.7.2.
Reference values: tests/fixtures/lavaan_v2.json, written by validation/v2/lavaan_reference_v2.R. Run:  python -m pytest tests -q
"""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "public", "engine"))

from semplex import lik as L  # noqa: E402
from semplex import sem as S  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
REF = json.load(open(os.path.join(FIX, "lavaan_v2.json"), encoding="utf-8"))
M3, MS = REF["M3"], REF["MS"]
OBS9 = [f"x{i}" for i in range(1, 10)]
EQ = {"configural": (), "metric": ("loadings",), "scalar": ("loadings", "intercepts"),
      "strict": ("loadings", "intercepts", "residuals"), "regressions": ("loadings", "intercepts", "residuals", "regressions")}
KEYMAP = {"chi2": "chisq", "df": "df", "pvalue": "pvalue", "cfi": "cfi", "tli": "tli", "rmsea": "rmsea", "rmsea_lo": "rmsea.ci.lower",
          "rmsea_hi": "rmsea.ci.upper", "srmr": "srmr", "aic": "aic", "bic": "bic", "loglik": "logl", "npar": "npar",
          "chi2_base": "baseline.chisq", "chi2_scaled": "chisq.scaled", "scaling": "chisq.scaling.factor", "pvalue_scaled": "pvalue.scaled",
          "cfi_scaled": "cfi.scaled", "tli_scaled": "tli.scaled", "rmsea_scaled": "rmsea.scaled"}


@pytest.fixture(scope="module")
def data():
    return {"hs": pd.read_csv(os.path.join(FIX, "hs_school.csv")), "hsm": pd.read_csv(os.path.join(FIX, "hs_mar.csv")),
            "syn3": pd.read_csv(os.path.join(FIX, "syn3.csv"))}


def _fit_indices_agree(lf, ref_fit, tol=1e-4):
    bad = []
    for ours, theirs in KEYMAP.items():
        if ours in lf.fit and isinstance(ref_fit.get(theirs), (int, float)):
            a, b = lf.fit[ours], ref_fit[theirs]
            if abs(a - b) > tol * max(1.0, abs(b)):
                bad.append((ours, a, b))
    return bad


def _params_agree(lf, ref_params, tol=1e-4):
    ref = {(int(r["group"]), r["lhs"], r["op"], r["rhs"] if r["rhs"] != "" else "1"): r for r in ref_params}
    worst_est = worst_se = 0.0
    n = 0
    for r in L.param_rows(lf):
        if not r["free"]:
            continue
        x = ref[(r["group"] + 1, r["lhs"], r["op"], r["rhs"])]
        worst_est = max(worst_est, abs(r["est"] - x["est"]) / max(1.0, abs(x["est"])))
        if isinstance(x["se"], (int, float)):
            worst_se = max(worst_se, abs(r["se"] - x["se"]) / max(1e-3, abs(x["se"])))
        n += 1
    assert n > 0
    return worst_est, worst_se


SINGLE = [("hs_ms_ML", "hs", "ML", "listwise"), ("hs_ms_MLM", "hs", "MLM", "listwise"), ("hs_ms_MLR", "hs", "MLR", "listwise"),
          ("hsm_fiml_ML", "hsm", "ML", "fiml"), ("hsm_fiml_MLR", "hsm", "MLR", "fiml")]


@pytest.mark.parametrize("key,ds,est,miss", SINGLE)
def test_single_group_matches_lavaan(data, key, ds, est, miss):
    lf = L.fit(M3, data[ds][OBS9], estimator=est, missing=miss)
    assert lf.converged
    assert _fit_indices_agree(lf, REF["single"][key]["fit"]) == []
    we, ws = _params_agree(lf, REF["single"][key]["params"])
    assert we < 1e-4 and ws < 1e-4


def test_sem_with_regression_fiml_matches_lavaan(data):
    d = data["syn3"].loc[data["syn3"]["group"] == "G1"].drop(columns="group")
    for key, est in (("syn_sem_fiml_ML", "ML"), ("syn_sem_fiml_MLR", "MLR")):
        lf = L.fit(MS, d, estimator=est, missing="fiml")
        assert _fit_indices_agree(lf, REF["single"][key]["fit"]) == []
        we, ws = _params_agree(lf, REF["single"][key]["params"])
        assert we < 1e-4 and ws < 1e-4


LADDERS = [("hs_ML", "hs", "school", M3, "ML", "listwise"), ("hs_MLM", "hs", "school", M3, "MLM", "listwise"),
           ("hs_MLR", "hs", "school", M3, "MLR", "listwise"), ("hsm_fiml_ML", "hsm", "school", M3, "ML", "fiml"),
           ("hsm_fiml_MLR", "hsm", "school", M3, "MLR", "fiml")]


@pytest.mark.parametrize("key,ds,grp,model,est,miss", LADDERS)
def test_invariance_ladder_matches_lavaan(data, key, ds, grp, model, est, miss):
    res = L.invariance(model, data[ds], grp, estimator=est, missing=miss, proposals=False)
    for lv in ("configural", "metric", "scalar", "strict"):
        lf = L_FITS(res, lv)
        assert lf.converged
        assert _fit_indices_agree(lf, REF["multi"][key]["fits"][lv]["fit"]) == []
    method = "lrt_standard" if est == "ML" else "lrt_sb2001"
    for st in res["steps"]:
        r = [x for x in REF["multi"][key][method] if x["_row"] == st["to"]][0]
        assert st["dchi2"] == pytest.approx(r["Chisq diff"], rel=2e-4, abs=2e-3)
        assert st["p"] == pytest.approx(r["Pr(>Chisq)"], rel=1e-2, abs=1e-5)


def L_FITS(res, lv):
    return res["_runfits"][lv]


def test_three_groups_with_regression_constraint(data):
    res = L.invariance(MS, data["syn3"], "group", estimator="MLR", missing="fiml", proposals=False)
    for lv in ("configural", "metric", "scalar", "strict"):
        assert _fit_indices_agree(res["_runfits"][lv], REF["multi"]["syn3_fiml_MLR"]["fits"][lv]["fit"]) == []
    lf = L.fit(MS, data["syn3"], group="group", estimator="MLR", missing="fiml", equal=EQ["regressions"])
    assert _fit_indices_agree(lf, REF["multi"]["syn3_fiml_MLR"]["fits"]["regressions"]["fit"]) == []


def test_partial_invariance_matches_lavaan(data):
    lf = L.fit(M3, data["hs"], group="school", missing="listwise", equal=EQ["scalar"], partial=("x3~1",))
    assert _fit_indices_agree(lf, REF["multi"]["hs_partial_ML"]["fits"]["scalar"]["fit"]) == []
    we, ws = _params_agree(lf, REF["multi"]["hs_partial_ML"]["fits"]["scalar"]["params"])
    assert we < 1e-4 and ws < 1e-4


def test_latent_means_match_lavaan(data):
    lf = L.fit(MS, data["syn3"], group="group", missing="fiml", equal=EQ["scalar"])
    ref = [r for r in REF["multi"]["syn3_fiml_ML"]["fits"]["scalar"]["params"] if r["op"] == "~1" and r["lhs"] in ("F1", "F2") and r["group"] > 1]
    rows = L.latent_means(lf)
    assert len(rows) == len(ref) == 4
    for r in rows:
        x = [q for q in ref if q["group"] == r["group"] + 1 and q["lhs"] == r["lhs"]][0]
        assert r["est"] == pytest.approx(x["est"], abs=1e-4)
        assert r["se"] == pytest.approx(x["se"], abs=1e-4)


def test_release_scores_match_lavtestscore_on_complete_data(data):
    ref = json.load(open(os.path.join(FIX, "lavaan_v2_score_hs.json"), encoding="utf-8"))
    pl = {r["plabel"]: (r["lhs"], r["op"], r["rhs"], int(r["group"])) for r in ref["partable"]}
    want = {}
    for r in ref["uni"]:
        a, b = pl.get(r["lhs"]), pl.get(r["rhs"])
        if a and b and a[:3] == b[:3]:
            want[(a[0], a[1], a[2] or "1", b[3] - 1)] = r["X2"]
    lf = L.fit(M3, data["hs"], group="school", equal=EQ["scalar"])
    got = {(r["lhs"], r["op"], r["rhs"], q["group"]): q["lm"] for r in L.release_scores(lf) for q in r["per_group"]}
    assert set(want) <= set(got) and len(want) == 15
    for k, v in want.items():
        assert got[k] == pytest.approx(v, rel=1e-3, abs=1e-3)


def test_fiml_equals_ml_when_nothing_is_missing(data):
    a = L.fit(M3, data["hs"][OBS9], missing="listwise")
    b = L.fit(M3, data["hs"][OBS9], missing="fiml")
    assert a.fit["chi2"] == pytest.approx(b.fit["chi2"], abs=1e-6)
    assert np.allclose(a.theta, b.theta, atol=1e-5)


def test_intercept_syntax_and_df_with_means():
    sp = S.Spec("F =~ x1 + x2 + x3\nx1 ~ 0*1\nF ~ 1", OBS9, meanstructure=True)
    means = {p["lhs"]: p["free"] for p in sp.params if p["mat"] == "M"}
    assert means["x1"] is False and means["F"] is True and means["x2"] is True
    assert sp.moments() == 6 + 3 and sp.df() == sp.moments() - sp.q


def test_mlm_with_missing_data_falls_back_to_mlr(data):
    lf = L.fit(M3, data["hsm"][OBS9], estimator="MLM", missing="fiml")
    assert lf.estimator == "MLR" and any("MLR" in w for w in lf.warnings)


def test_unknown_group_equal_type_is_rejected(data):
    with pytest.raises(S.ModelError):
        L.fit(M3, data["hs"], group="school", equal=("loadingz",))
