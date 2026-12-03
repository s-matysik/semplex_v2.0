# Changelog

## 2.0.2 - 2026-12-03

### Fixed
- CFA screen: the comparison of nested models now uses the missing-data mode of the displayed fit. The engine already supported FIML in `compare_models`, but version 2.0.1 did not pass the mode from the interface, so with FIML selected the models were compared on complete cases. A test guards the call.
- Group comparison screen: the panel with latent means showed only the group labels, because the row property `group` is reserved by the table component for group headers; the property is renamed. The engine results were correct. The browser test now checks that the panel shows estimates.

### Added
- `tools/screenshots.mjs`: English screenshots of the group comparison in Chromium (the synthetic three-group data set `tests/fixtures/syn3.csv` with MLR and FIML, release of the first score-test proposal, decision log); the CI job `browser` uploads them as an artifact.

### Changed
- Version 2.0.2 (engine, Python package, application, citation file). Results of the engine are unchanged.

## 2.0.1 - 2026-12-02

Corrections after an independent audit of the version 2.0.0 release and its article. The engine results of 2.0.0 are unchanged (agreement with lavaan: 8,214 quantities, largest normalized difference 2.8e-5).

### Fixed
- Group comparison: when MLM is requested together with FIML the engine fits MLR (MLM needs complete data); the result header, the exported Python and lavaan code, the decision log and the Methods paragraph now say MLR instead of MLM, the screen shows a hint, and a test covers the case.
- Invariance simulation (`validation/v2/ladder_monte_carlo.py`): the convergence check read the flag from the wrong dictionary and could not fail. It now reads `fits[level]["converged"]` and records Heywood cases. The study was run again with the same seeds: all 3,500 ladders (14,000 fits) converged, no Heywood case, and every proportion is identical to the 2.0.0 run.
- FIML simulation: the exclusion of fits is now reported by reason (not converged, Heywood case, exception) and the per-replication records are published (`mc_fiml_raw.json`); the table reproduces the 2.0.0 numbers (16 of 500 listwise fits excluded at MCAR 40%: 1 not converged, 15 Heywood cases; 7 of 500 at MAR 40%: Heywood cases).
- README: the Type I error range quoted for the invariance simulation, the maximum score-test rank-first rate (99.8%, not 100%), the interpretation of the `psych::bfi` example (a ten-item model that fits poorly, not a property of the questionnaire; the strict step is rejected by the scaled test), the role of semTools (no reference value comes from it), and the status of `SEMplex_instruction.pdf` (manual of version 1.3, archival).

### Added
- `LICENSE.txt` (the MIT license, replacing `LICENSE`), `package-lock.json` (CI uses `npm ci`), `docs/guide-v2.md` (quick guide to FIML and the group comparison).
- CI runs on every push; a new job runs the application in Chromium (Playwright): Pyodide starts in the browser, the sample is imported, the MLR + FIML ladder runs and is compared with the CPython reference recorded for the same data and model (`tools/e2e-browser.mjs`, `tests/fixtures/e2e_groups_v2.json`).
- Validation: `validation/v2/lavaan_reference_score_hs.R` (generator of the Holzinger-Swineford score-test reference, reproduces the stored file exactly), `make_figure.py` and `make_table_bfi.py` (Figure 1 and Table 1 of the article from the result files), `run_all.py`, `ENVIRONMENT.md` (software versions, machine, how timings were taken) and `requirements-validation.txt`.

### Changed
- Version 2.0.1 (engine, Python package, application, citation file); `CITATION.cff` date.

## 2.0.0 - 2026-12-01

Headline capability: **incomplete data and group comparison** - full-information maximum likelihood, the robust MLR estimator and a measurement-invariance ladder, in the browser application, as a Python package and on the command line.

### Added
- `lik.py`: likelihood engine with mean structure (`~ 1`), FIML for CFA and SEM, MLR (Huber-White standard errors, Yuan-Bentler scaled test), multigroup models with equality constraints (loadings, intercepts, residuals, regressions) and partial invariance.
- Measurement-invariance ladder (configural, metric, scalar, strict): Satorra-Bentler (2001) scaled difference tests, ΔCFI, ΔRMSEA and ΔSRMR signals (Cheung and Rensvold, 2002; Chen, 2007), score (Lagrange multiplier) tests that rank the constraints that could be released, latent means.
- Interface: the Group comparison screen (preview in v1) is functional; MLR estimator and FIML option in the CFA and SEM modules; releases of constraints are written to the decision log and the Methods paragraph; Python and lavaan code with the analysis data.
- Python package (`pyproject.toml`) and command line: `semplex fit`, `semplex invariance`.
- Validation (`validation/v2/`): agreement with lavaan 0.7.2 and semTools 0.5.9 on 8,214 quantities (largest normalized difference 2.8e-5), FIML Monte Carlo, invariance-ladder Monte Carlo, `psych::bfi` example; WebAssembly checks against CPython (`tools/record_wasm_v2.py`, `npm run test:wasm`).
- Tests: 56 (40 new): agreement with lavaan, properties (row order, group labels, units, duplicated data, FIML = ML on complete data), input errors, command line.
- Continuous integration (`.github/workflows/ci.yml`): Python 3.10-3.13 on Linux, Python 3.12 on Windows and macOS, wheel build with a command-line smoke test, interface build and tests in Polish and English.

### Changed
- Unusable input now gives a clear message: a grouping variable with fewer than two values, an indicator that is constant or nearly empty in a group, rows with a missing group value (skipped, with a warning).
- Documentation (README in English and Polish) describes version 2.0 and its limits.

### Not changed
- The v1 ML and MLM estimators, listwise handling and all v1 results are unchanged; the 16 original engine tests pass without modification.

## 1.4.1 - 2026-11-11
Release described in the SoftwareX article (doi 10.1016/j.softx.2026.103280): self-hosting overrides, localisation assertions, documentation corrections.
