"""Properties and robustness of the version 2 likelihood engine that do not need lavaan: invariance of the results to row order,
group labels, units of measurement and duplication of the data; equivalence of FIML and ML on complete data; clear errors for
unusable input; the command line.  Run:  python -m pytest tests -q
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "public", "engine"))

from semplex import lik as L  # noqa: E402
from semplex import sem as S  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
M3 = open(os.path.join(FIX, "hs_model.lav"), encoding="utf-8").read()
OBS = [f"x{i}" for i in range(1, 10)]


@pytest.fixture(scope="module")
def hs():
    return pd.read_csv(os.path.join(FIX, "hs_school.csv"))


@pytest.fixture(scope="module")
def hsm():
    return pd.read_csv(os.path.join(FIX, "hs_mar.csv"))


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(b))


def test_fiml_equals_ml_on_complete_data(hs):
    a = L.fit(M3, hs[OBS], estimator="ML", missing="listwise")
    b = L.fit(M3, hs[OBS], estimator="ML", missing="fiml")
    assert a.fit["df"] == b.fit["df"] == 24
    for k in ("chi2", "cfi", "rmsea", "srmr", "loglik"):
        assert close(a.fit[k], b.fit[k], 1e-7), k
    assert np.allclose(a.se, b.se, rtol=1e-4)


def test_row_order_does_not_matter(hsm):
    shuffled = hsm.sample(frac=1, random_state=3).reset_index(drop=True)
    a = L.fit(M3, hsm[OBS], estimator="MLR", missing="fiml")
    b = L.fit(M3, shuffled[OBS], estimator="MLR", missing="fiml")
    for k in ("chi2", "chi2_scaled", "cfi_scaled", "rmsea_scaled", "srmr"):
        assert close(a.fit[k], b.fit[k], 1e-7), k
    assert np.allclose(a.se, b.se, rtol=1e-5)


def test_doubling_the_data_doubles_chi2_and_shrinks_se(hs):
    a = L.fit(M3, hs[OBS], estimator="ML")
    b = L.fit(M3, pd.concat([hs[OBS], hs[OBS]], ignore_index=True), estimator="ML")
    assert close(b.fit["chi2"], 2 * a.fit["chi2"], 1e-8)
    assert np.allclose(b.theta, a.theta, atol=1e-5)
    assert np.allclose(b.se, a.se / np.sqrt(2), rtol=1e-4)


def test_changing_the_unit_of_measurement_changes_nothing_standardized(hs):
    t = hs[OBS].copy()
    t["x1"] = t["x1"] * 10 + 5
    a = L.fit(M3, hs[OBS], estimator="MLR")
    b = L.fit(M3, t, estimator="MLR")
    for k in ("chi2_scaled", "cfi_scaled", "rmsea_scaled", "srmr"):
        assert close(a.fit[k], b.fit[k], 1e-7), k
    sa = {(r["lhs"], r["op"], r["rhs"]): r["std"] for r in L.param_rows(a) if r["op"] == "=~"}
    sb = {(r["lhs"], r["op"], r["rhs"]): r["std"] for r in L.param_rows(b) if r["op"] == "=~"}
    assert all(close(sa[k], sb[k], 1e-6) for k in sa)


def test_ladder_does_not_depend_on_group_labels_or_order(hs):
    a = L.invariance(M3, hs, "school", estimator="MLR", proposals=False)
    t = hs.copy()
    t["school"] = t["school"].map({"Pasteur": "Z", "Grant-White": "A"})
    b = L.invariance(M3, t, "school", estimator="MLR", proposals=False, group_levels=["Z", "A"])
    for s, u in zip(a["steps"], b["steps"]):
        assert close(s["dchi2"], u["dchi2"], 1e-6) and s["ddf"] == u["ddf"] and close(s["dcfi"], u["dcfi"], 1e-6)


def test_four_groups_have_the_expected_degrees_of_freedom(hs):
    t = hs[OBS].copy()
    t["g"] = (np.arange(len(t)) % 4).astype(str)
    r = L.invariance(M3, t, "g", estimator="MLR", proposals=False)
    # 9 indicators, 3 factors: loadings 6 free per group -> (4 - 1) * 6 = 18; intercepts 9 -> 27 minus 9 = 18 (+ factor means free); residuals 27
    assert [s["ddf"] for s in r["steps"]] == [18, 18, 27]


def test_rows_with_missing_group_are_skipped_with_a_warning(hs):
    t = hs.copy()
    t.loc[:5, "school"] = np.nan
    lf = L.fit(M3, t, group="school")
    assert lf.N == len(hs) - 6
    assert any("grupującej" in w or "grouping variable" in w for w in lf.warnings)


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d.assign(school="a"), "dwie wartości"),
    (lambda d: d.assign(x9=np.where(d["school"] == "Pasteur", 3.0, d["x9"])), "x9 jest stała"),
    (lambda d: d.assign(x4=np.where(d["school"] == "Pasteur", np.nan, d["x4"])), "x4 ma mniej niż dwie"),
])
def test_unusable_input_gives_a_model_error_not_a_traceback(hs, mutate, msg):
    with pytest.raises(S.ModelError) as e:
        L.invariance(M3, mutate(hs), "school", estimator="MLR", missing="fiml", proposals=False)
    assert msg in str(e.value)


def test_unknown_grouping_column(hs):
    with pytest.raises(S.ModelError):
        L.invariance(M3, hs, "nope", estimator="MLR")
    with pytest.raises(S.ModelError):
        L.fit(M3, hs, group="nope")


def test_very_small_group_does_not_crash(hs):
    t = pd.concat([hs[hs.school == "Pasteur"], hs[hs.school == "Grant-White"].head(12)], ignore_index=True)
    r = L.invariance(M3, t, "school", estimator="MLR", proposals=False)
    assert r["levels"] == ["configural", "metric", "scalar", "strict"]
    assert all(r["fits"][lv]["converged"] for lv in r["levels"])


def _cli(*args):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "public", "engine"), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, "-m", "semplex.cli", *args], capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT)


def test_cli_version_and_errors(tmp_path):
    r = _cli("--version")
    assert r.returncode == 0 and "semplex 2." in r.stdout
    r = _cli("fit", os.path.join(FIX, "hs_school.csv"), "--model", os.path.join(FIX, "hs_model.lav"), "--group", "nope")
    assert r.returncode == 2 and "model error" in r.stderr and "grouping variable" in r.stderr and "nope" in r.stderr


def test_cli_fit_and_invariance_json(tmp_path):
    csv, mod = os.path.join(FIX, "hs_school.csv"), os.path.join(FIX, "hs_model.lav")
    out = tmp_path / "fit.json"
    r = _cli("fit", csv, "--model", mod, "--estimator", "MLR", "--missing", "fiml", "--json", str(out))
    assert r.returncode == 0, r.stderr
    j = json.load(open(out, encoding="utf-8"))
    assert j["fit"]["df"] == 24 and abs(j["fit"]["chi2"] - 85.3055) < 1e-3
    out2 = tmp_path / "inv.json"
    r = _cli("invariance", csv, "--model", mod, "--group", "school", "--estimator", "ML", "--levels", "configural", "metric", "--json", str(out2))
    assert r.returncode == 0, r.stderr
    j = json.load(open(out2, encoding="utf-8"))
    ref = json.load(open(os.path.join(FIX, "lavaan_v2.json"), encoding="utf-8"))["multi"]["hs_ML"]["lrt_standard"]
    ref = [x for x in ref if x["_row"] == "metric"][0]
    assert [s["to"] for s in j["steps"]] == ["metric"]
    assert abs(j["steps"][0]["dchi2"] - ref["Chisq diff"]) < 2e-3 * max(1, ref["Chisq diff"])
