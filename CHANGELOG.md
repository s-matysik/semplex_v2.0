# Changelog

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
