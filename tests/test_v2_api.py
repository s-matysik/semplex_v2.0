"""Version 2 commands through the JSON layer used by the browser interface (bundled sample data, N = 524)."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "public", "engine"))

from semplex import api  # noqa: E402

MODEL = "SAT =~ Q1 + Q2 + Q3\nLOY =~ Q4 + Q5 + Q6"


def call(fn, **kw):
    r = json.loads(api.call(fn, json.dumps(kw)))
    assert r["ok"], r.get("message")
    return r["result"]


@pytest.fixture(scope="module")
def sample():
    root = os.path.join(HERE, "..", "public", "samples")
    meta = json.load(open(os.path.join(root, "lojalnosc_2026.meta.json"), encoding="utf-8"))
    sn = call("sniff", filename="lojalnosc_2026.csv", path=os.path.join(root, "lojalnosc_2026.csv"))
    call("import_data", columns=sn["columns"], missing_codes=sn["missing_codes"], sample_meta=meta)
    return True


def test_version_is_2():
    assert call("version")["semplex"] == "2.0.2"


def test_mlr_and_fiml_through_api(sample):
    ml = call("fit", syntax=MODEL, estimator="ML", part="all")
    mlr = call("fit", syntax=MODEL, estimator="MLR", part="all")
    fiml = call("fit", syntax=MODEL, estimator="MLR", part="all", missing="fiml")
    assert ml["df"] == mlr["df"] == fiml["df"] == 8
    assert ml["fit"]["chi2"] == pytest.approx(mlr["fit"]["chi2"], abs=1e-6)       # same point estimates and test, different SE and scaling
    assert mlr["estimator"] == "MLR" and "chi2_scaled" in mlr["fit"] and mlr["fit"]["scaling"] > 0
    assert fiml["n"] > mlr["n"] and fiml["missing_mode"] == "fiml" and fiml["n_complete"] == mlr["n"]
    assert all(p["op"] != "~1" for p in fiml["params"]) and fiml["means"]
    assert fiml["converged"] and fiml["warnings"] is not None


def test_invariance_by_gender(sample):
    res = call("invariance", syntax=MODEL, group="plec", estimator="MLR", missing="fiml")
    assert res["levels"] == ["configural", "metric", "scalar", "strict"] and res["finished"]
    assert len(res["steps"]) == 3 and all(s["scaled"] for s in res["steps"])
    labels = res["fits"]["configural"]["group_labels"]
    assert set(labels) == {"kobieta", "mężczyzna"} and sum(res["fits"]["configural"]["group_n"]) == 524
    assert res["fits"]["metric"]["df"] == res["fits"]["configural"]["df"] + 4
    assert res["latent_means"] and res["latent_means_level"] == "scalar"
    assert set(res["proposals"]) == {"metric", "scalar", "strict"}
    assert "_runfits" not in res


def test_mlm_with_fiml_is_reported_as_mlr(sample):
    """MLM needs complete data: with FIML the engine fits MLR, and the result (used for code, log and report) must say so."""
    res = call("invariance", syntax=MODEL, group="plec", estimator="MLM", missing="fiml", proposals=False)
    assert res["estimator"] == "MLR" and res["requested_estimator"] == "MLM"
    assert all(f["estimator"] == "MLR" for f in res["fits"].values())


def test_invariance_job_steps_one_level_at_a_time(sample):
    j = call("job_start", kind="invariance", params={"syntax": MODEL, "group": "plec", "estimator": "ML", "missing": "listwise"})
    assert j["total"] == 4
    seen = []
    while True:
        st = call("job_step", id=j["id"], chunk=1)
        seen.append(st["done"])
        if st["finished"]:
            break
    assert seen == [1, 2, 3, 4]
    res = call("job_result", id=j["id"])
    call("job_drop", id=j["id"])
    assert res["finished"] and len(res["steps"]) == 3


def test_invariance_rejects_bad_group_variable(sample):
    r = json.loads(api.call("invariance", json.dumps({"syntax": MODEL, "group": "nie_ma"})))
    assert not r["ok"] and r["kind"] == "model"


def test_compare_models_with_fiml_uses_the_scaled_difference(sample):
    m2 = MODEL + "\nSAT ~~ 0*LOY"
    res = call("compare_models", models=[{"id": "free", "syntax": MODEL}, {"id": "orth", "syntax": m2}], part="all", estimator="MLR", missing="fiml")
    t = res["tests"][0]
    assert t["scaled"] and t["ddf"] == 1 and t["nesting"] == "verified"


def test_model_comparison_screen_passes_the_missing_mode():
    """Version 2.0.1 left the missing-data mode out of the call, so the CFA screen compared models on complete cases even with FIML selected."""
    src = open(os.path.join(HERE, "..", "src", "screens", "Cfa.jsx"), encoding="utf-8").read()
    call_line = [l for l in src.splitlines() if "engine.call('compare_models'" in l]
    assert len(call_line) == 1 and "missing:" in call_line[0] and "r.missing_mode" in call_line[0]


def test_analysis_csv_exports_incomplete_data_and_group(sample):
    out = call("analysis_csv", syntax=MODEL, part="all", missing="fiml", group="plec")
    assert out["n"] > 480 and "plec" in out["csv"].split("\n")[0]
