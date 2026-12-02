# Environment of the stored version 2 results

The result files in `validation/v2/results` and the fixtures in `tests/fixtures` were produced with these versions, on one machine.

| Component | Version |
|---|---|
| Operating system | Windows 10 (10.0.19041), x86-64 |
| CPU | Intel Core i7-4770, 3.40 GHz, 4 cores / 8 logical processors; 16 GB RAM |
| Python (CPython) | 3.12.15; NumPy 2.5.4, SciPy 1.18.1, pandas 3.0.6, pytest 9.2.0, matplotlib 3.11.1 (figure) |
| R | 4.5.3; lavaan 0.7.2 (all reference values), semTools 0.5.9 (loaded in `lavaan_reference_v2.R`, no reference value comes from it), psych 2.6.9 (`bfi` data), jsonlite 2.0.0 |
| Node.js | 20.20.2 (application build, interface tests, WebAssembly test) |
| Pyodide (browser engine) | 0.29.5 with NumPy 2.2.5, SciPy 1.14.1, pandas 2.3.3 (versions fixed by the Pyodide release) |

`requirements-validation.txt` pins the Python packages. The R packages are installed from CRAN at the versions above.

## How the timings were taken

* One process, no other load, `OMP_NUM_THREADS` not set, timings include no environment start-up.
* Ladder on the bundled sample (512 respondents after excluding 12 flagged ones, 12 indicators, 2 groups, MLR with FIML, release proposals for flagged steps): CPython 14.4, 13.5, 13.5 s (three consecutive runs); WebAssembly in Node.js 20 with Pyodide 0.29.5 and local files, 21.8 and 21.5 s (two runs). The WebAssembly engine start-up (about 20 s) is not included. The CFA in the WebAssembly check uses the 256 respondents of the CFA half of the sample; the ladder uses all 512.
* `psych::bfi` ladder: one run each, 15.6 s with FIML and 3.2 s with listwise deletion (CPython).
* Simulations ran as 6 single-thread processes in parallel (`OMP_NUM_THREADS=1`).
