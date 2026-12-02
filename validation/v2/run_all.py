"""Reproduces the version 2 validation end to end (about 1 hour on 8 logical processors).

    python validation/v2/run_all.py            # everything, including the R reference runs
    python validation/v2/run_all.py --skip-r   # reuse tests/fixtures/*.json and validation/v2/results/bfi_lavaan.json

Steps: (1) R references (lavaan) -> tests/fixtures; (2) agreement with lavaan; (3) FIML Monte Carlo (6 shard processes) and merge;
(4) invariance-ladder Monte Carlo (6 shard processes) and merge; (5) psych::bfi example; (6) Figure 1 and Table 1.
Shards run as separate processes (multiprocessing pools fail in some Windows sandboxes). Run from the repository root.
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
V2 = os.path.join(ROOT, "validation", "v2")
RES = os.path.join(V2, "results")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")


def run(cmd, **kw):
    print("$", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=ROOT, env=ENV, **kw)
    if r.returncode:
        sys.exit(f"step failed: {' '.join(cmd)}")


def shards(script_args, n=6):
    ps = [subprocess.Popen([sys.executable, *[a.format(k=k, n=n) for a in script_args]], cwd=ROOT, env=ENV) for k in range(n)]
    for p in ps:
        if p.wait():
            sys.exit("a shard failed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-r", action="store_true")
    ap.add_argument("--reps", type=int, default=500)
    a = ap.parse_args()
    py = sys.executable
    if not a.skip_r:
        run(["Rscript", os.path.join(V2, "lavaan_reference_v2.R")])
        run(["Rscript", os.path.join(V2, "lavaan_reference_score_hs.R")])
        run(["Rscript", os.path.join(V2, "bfi_example.R")])
    run([py, os.path.join(V2, "semplex_vs_lavaan_v2.py")])
    shards([os.path.join(V2, "fiml_monte_carlo.py"), "--reps", str(a.reps), "--shard", "{k}/{n}", "--out", os.path.join(RES, "mc_fiml_shard{k}.json")])
    run([py, os.path.join(V2, "fiml_monte_carlo.py"), "--merge", os.path.join(RES, "mc_fiml_shard*.json"), "--out", os.path.join(RES, "mc_fiml.json")])
    shards([os.path.join(V2, "ladder_monte_carlo.py"), "run", str(a.reps), "{k}", "{n}"])
    run([py, os.path.join(V2, "ladder_monte_carlo.py"), "merge", str(a.reps)])
    run([py, os.path.join(V2, "bfi_example.py")])
    run([py, os.path.join(V2, "make_figure.py"), ROOT])
    run([py, os.path.join(V2, "make_table_bfi.py"), ROOT])
    print("done")


if __name__ == "__main__":
    main()
