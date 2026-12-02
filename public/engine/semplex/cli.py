"""Command line for the SEMplex engine (version 2): `semplex fit` and `semplex invariance`.

    semplex fit data.csv --model model.lav --estimator MLR --missing fiml
    semplex invariance data.csv --model model.lav --group school --estimator MLR --missing fiml --json out.json

The model file uses lavaan syntax (=~, ~, ~~, :=, ~ 1). The same engine runs in the browser application.
MIT license.
"""
import argparse
import json
import math
import sys

import numpy as np
import pandas as pd

from . import __version__
from . import i18n as I18N
from . import lik as L
from . import sem as S


def _num(x, d=3):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "-"
    return f"{x:.{d}f}"


def _read(path, na):
    df = pd.read_csv(path, sep=None, engine="python", na_values=na or None)
    return df


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def _fit_line(f):
    keys = [("chi2", "chi2"), ("df", "df"), ("pvalue", "p"), ("cfi", "CFI"), ("tli", "TLI"), ("rmsea", "RMSEA"), ("srmr", "SRMR")]
    sk = {"chi2": "chi2_scaled", "pvalue": "pvalue_scaled", "cfi": "cfi_scaled", "tli": "tli_scaled", "rmsea": "rmsea_scaled"}
    parts = []
    for k, lab in keys:
        v = f.get(sk.get(k, k), f[k]) if "chi2_scaled" in f else f[k]
        parts.append(f"{lab} = {_num(v, 0 if k == 'df' else 3)}")
    return "  ".join(parts)


def cmd_fit(a):
    df = _read(a.data, a.na)
    model = open(a.model, encoding="utf-8").read()
    lf = L.fit(model, df, group=a.group, estimator=a.estimator, missing=a.missing, equal=tuple(a.equal or ()), partial=tuple(a.partial or ()))
    rows = L.param_rows(lf)
    if a.json:
        json.dump(_clean({"version": __version__, "estimator": lf.estimator, "missing": a.missing, "n": lf.N, "fit": lf.fit, "params": rows,
                          "warnings": lf.warnings, "converged": lf.converged}), open(a.json, "w", encoding="utf-8"), indent=1)
    print(f"SEMplex {__version__}  estimator {lf.estimator}  missing {a.missing}  N = {lf.N}  groups = {lf.G}  converged = {lf.converged}")
    print(_fit_line(lf.fit))
    for w in lf.warnings:
        print("warning:", w)
    print(f"{'group':<8}{'lhs':<12}{'op':<5}{'rhs':<12}{'est':>10}{'se':>9}{'z':>8}{'p':>8}{'std':>8}")
    for r in rows:
        if r["free"] and (a.means or r["op"] != "~1"):
            print(f"{str(r['group_label'] or r['group'] + 1):<8}{r['lhs']:<12}{r['op']:<5}{r['rhs']:<12}{_num(r['est']):>10}{_num(r['se']):>9}{_num(r['z'], 2):>8}{_num(r['p'], 3):>8}{_num(r['std']):>8}")
    return 0


def cmd_invariance(a):
    df = _read(a.data, a.na)
    model = open(a.model, encoding="utf-8").read()
    res = L.invariance(model, df, a.group, levels=tuple(a.levels), estimator=a.estimator, missing=a.missing, partial=tuple(a.partial or ()))
    if a.json:
        json.dump(_clean(res), open(a.json, "w", encoding="utf-8"), indent=1)
    print(f"SEMplex {__version__}  invariance ladder across '{a.group}'  estimator {a.estimator}  missing {a.missing}")
    print(f"{'level':<12}{'chi2':>9}{'df':>5}{'CFI':>8}{'TLI':>8}{'RMSEA':>8}{'SRMR':>8}")
    for lv in res["levels"]:
        f = res["fits"][lv]["fit"]
        sc = "_scaled" if "chi2_scaled" in f else ""
        print(f"{lv:<12}{_num(f['chi2' + sc], 2):>9}{f['df']:>5}{_num(f['cfi' + sc]):>8}{_num(f['tli' + sc]):>8}{_num(f['rmsea' + sc]):>8}{_num(f['srmr']):>8}")
    print()
    print(f"{'step':<22}{'d chi2':>9}{'ddf':>5}{'p':>9}{'dCFI':>9}{'dRMSEA':>9}{'dSRMR':>9}  flag")
    for s in res["steps"]:
        flag = "ChenFlag" if s["flag_chen"] else ("dCFI<=-.010" if s["flag_cfi"] else "")
        print(f"{s['from'] + ' -> ' + s['to']:<22}{_num(s['dchi2'], 2):>9}{s['ddf']:>5}{_num(s['p'], 4):>9}{_num(s['dcfi'], 4):>9}{_num(s['drmsea'], 4):>9}{_num(s['dsrmr'], 4):>9}  {flag}")
    for lv, rs in res.get("proposals", {}).items():
        print(f"\nRelease candidates at the {lv} level (score tests; the engine releases nothing by itself):")
        for r in rs[:6]:
            print(f"  {r['lhs']} {r['op']} {r['rhs']}  LM = {_num(r['lm'], 2)}  df = {r['df']}  p = {_num(r['p'], 4)}")
    if res.get("latent_means"):
        print(f"\nLatent means at the {res['latent_means_level']} level (reference group = first group, fixed at 0):")
        for r in res["latent_means"]:
            print(f"  {str(r['group_label']):<16}{r['lhs']:<12}est = {_num(r['est'])}  se = {_num(r['se'])}  d = {_num(r['d'], 2)}")
    return 0


def main(argv=None):
    I18N.set_lang("en")  # messages of the engine in English (the browser application chooses its own language)
    for stream in (sys.stdout, sys.stderr):  # the same output on every platform, whatever the console code page
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="semplex", description="SEMplex engine: CFA/SEM with FIML, MLR and measurement invariance.")
    ap.add_argument("--version", action="version", version=f"semplex {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("data", help="CSV file (separator detected)")
    common.add_argument("--model", required=True, help="file with the model in lavaan syntax")
    common.add_argument("--estimator", default="ML", choices=["ML", "MLM", "MLR"])
    common.add_argument("--missing", default="listwise", choices=["listwise", "fiml"])
    common.add_argument("--na", nargs="*", help="extra strings to read as missing")
    common.add_argument("--partial", nargs="*", help="parameters freed across groups, lavaan group.partial strings, e.g. x3~1 F=~y3")
    common.add_argument("--json", help="write the full result to this JSON file")
    p1 = sub.add_parser("fit", parents=[common], help="fit one model (optionally with groups and equality constraints)")
    p1.add_argument("--group", help="grouping column")
    p1.add_argument("--equal", nargs="*", help="lavaan group.equal types: loadings intercepts residuals regressions ...")
    p1.add_argument("--means", action="store_true", help="also print intercepts and means")
    p1.set_defaults(fn=cmd_fit)
    p2 = sub.add_parser("invariance", parents=[common], help="measurement-invariance ladder across the levels of a grouping column")
    p2.add_argument("--group", required=True, help="grouping column")
    p2.add_argument("--levels", nargs="*", default=["configural", "metric", "scalar", "strict"], choices=list(L.LADDER))
    p2.set_defaults(fn=cmd_invariance)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except S.ModelError as e:
        print("model error:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
