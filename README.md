**English** | [Polski](README.pl.md)

# SEMplex - survey analysis in the browser

SEMplex guides the researcher from a raw survey file through reliability, EFA, and CFA to a structural model and a ready-made Results section. Everything is computed **in the browser**: the Python engine (numpy, scipy, pandas) runs in WebAssembly via Pyodide. The application has no server-side component, telemetry or analytics, and survey responses are not transmitted; this describes the data-flow design and is not an audited security guarantee. On first use the browser downloads the runtime and its packages from a public CDN (see Runtime dependencies below). The interface is built on the `semplex-ui` library (the SEMplex design system, version 18).

The interface is available in Polish and English: a **PL / EN** switch in the top bar (also available in the Ctrl K command palette). The default language follows the browser settings, and the choice is remembered. The report has a separate language selector (Polish or English in APA 7 style).

The application is fully static, so it runs on **GitHub Pages** or any file hosting (Netlify, Cloudflare Pages, university server).

## What is new in version 2.0

Version 2.0 targets two situations that questionnaire studies meet all the time: respondents who skipped some items, and groups that have to be compared.

| New in 2.0 | What it does |
|---|---|
| FIML | full-information maximum likelihood for CFA and SEM with incomplete data: every available answer of every respondent is used (assumption: missing at random given the model variables); the number of observations is the number of respondents with at least one observed model indicator (in a multigroup model also a known group; rows without a group value are skipped with a warning) |
| Mean structure | intercepts and latent means in lavaan syntax (`x1 ~ 1`, `F ~ 1`); models with a mean structure fit in all estimators |
| MLR | maximum likelihood with Huber-White robust standard errors and the Yuan-Bentler scaled test statistic (lavaan `estimator = "MLR"`), with or without missing data |
| Group comparison | the screen that was a preview in v1 now runs the measurement-invariance ladder across the values of a grouping variable: configural, metric, scalar and strict models fitted one after another; Satorra-Bentler (2001) scaled difference tests; ΔCFI, ΔRMSEA and ΔSRMR signals (Cheung and Rensvold, 2002; Chen, 2007); score tests that rank the equality constraints that could be released (partial invariance, logged in the decision log); latent means; code for Python and lavaan |
| Python package | the engine installs with `pip install .` and has a command line, `semplex fit` and `semplex invariance`; it is the same code that runs in the browser |

`SEMplex_instruction.pdf` is the manual of version 1.3 and is kept as an archival document (the Group comparison module is a preview there); version 2.0 is described in this README, in the [quick guide](docs/guide-v2.md) and in `CHANGELOG.md`.

The ladder reports; it does not select a level. The change thresholds are conventions that depend on the number of groups, group sizes and model (McNeish, 2026), so the screen shows the change statistics next to the signals and leaves the decision to the researcher. Numbers are in the Validation section.

## Modules

| Module | What it does |
|---|---|
| Data and cleaning | CSV/TXT/TSV/XLSX import with encoding detection (UTF-8, Windows-1250), separator and decimal mark detection; missing-value codes; skipping personal data (email, phone number, national ID, first and last name); Likert scales recorded as words; item-reversal suggestions; careless respondents (longstring, response time, Mahalanobis distance); missing-data patterns and Little's MCAR test; scale definitions |
| Descriptives and tests | M, SD, skewness, kurtosis, mini-distributions; Pearson/Spearman correlation matrix; Mardia's test with choice of estimator; Welch's t-test with Hedges' g, ANOVA |
| Reliability and validity | McDonald's ω (from a one-factor CFA) and Cronbach's α with Feldt or bootstrap CI; "item deleted" analysis; CR, AVE, MSV, Fornell-Larcker, HTMT |
| EFA | polychoric or Pearson correlations; KMO, Bartlett's test; minres, ML, PAF; oblimin, geomin, promax, varimax, quartimax rotations; 9-criterion consensus for number of factors (including parallel analysis, MAP, Hull, BIC); loading stability via bootstrap; EFA/CFA sample split with seed and stratification; one-click CFA model from the solution |
| CFA | lavaan syntax with identifiability checking and mean structures (`~ 1`); ML, MLM (Satorra-Bentler) and MLR (Huber-White standard errors, Yuan-Bentler scaled test) estimators; FIML for incomplete data (v2.0); χ², CFI, TLI, RMSEA with 90% CI, SRMR with thresholds and sources; loadings with CI (delta method or bootstrap); Heywood cases; modification indices with an "Add" suggestion; model comparison (scaled Δχ² only with confirmed nesting, same variables and rows; ΔCFI, AIC, BIC); path diagram (SVG); Python and lavaan code |
| SEM - model editor | model canvas synchronized bidirectionally with the syntax, drag-and-drop of variables from the data, undo/redo; paths, R², defined effects (`:=`) with bootstrap |
| Mediation and moderation | PROCESS templates 4 (on latent variables or on means), 7 and 14 (moderated mediation, path a or b) and 1 (moderation with Johnson-Neyman region); template 58 in release v1 |
| Group comparison (v2.0) | measurement-invariance ladder (configural, metric, scalar, strict) across the values of a grouping variable, for CFA and SEM models in lavaan syntax; ML, MLM or MLR with listwise deletion or FIML (MLM needs complete data: with FIML the engine fits MLR and the result, code and log say so); scaled χ² difference tests (Satorra-Bentler 2001); ΔCFI, ΔRMSEA, ΔSRMR signals with sources; score-test proposals for releasing constraints, applied one at a time and logged; latent means; fit and parameter tables; Python and lavaan code with the analysis data |
| Approach comparison | the same effect across 7 approaches: item means, factor scores, Croon's correction, single indicator with α correction, local SAM, ESEM approximation (target rotation), joint SEM; bootstrap intervals with the number of rejected draws; forest plot, pairwise differences (descriptive), diagnostic notes (no approach is selected) and a paragraph for the Methods section (PL/EN) |
| Report | Results section in Polish or in APA 7 in English with tables; export to HTML, Word (.doc), print/PDF |
| Decision log | tracked changes to data and model (reversals, exclusions, scales, EFA suggestions, modifications from MI, missing-data handling mode in CFA, releases of equality constraints in the invariance ladder, EFA runs with seed) with rationale and effect; researcher notes; undo with a list of modules to recompute; CSV and JSON export |

The Power and sample size, PLS-SEM/IPMA/NCA (v1), and Multilevel models (v2) modules show a preview screen in the interface, in line with the release specification. They are not functional and are not described in the articles.

Common to all screens: Simple / Advanced / Code switch, command palette (Ctrl K), light and dark theme, background tasks with progress and cancellation, saving and loading `.sxp` project files (Ctrl S), inspector that collapses into a drawer below 1280 px.

## Runtime dependencies

Pyodide 0.29.5 and its NumPy, SciPy and pandas packages are loaded from a version-pinned jsDelivr URL (`public/engine/worker.js`, constants `PYODIDE_VERSION` and `PYODIDE_URL`). `openpyxl` 3.1.5 is installed with micropip from PyPI the first time an XLSX file is opened; CSV, TXT and TSV import needs no extra package.

**Self-hosting the runtime.** The page can point the engine at a local copy instead of the CDN. Download the matching Pyodide distribution, serve it next to the application, and set the two optional globals before the bundle loads (`index.html`):

```html
<script>
  window.SEMPLEX_PYODIDE_URL = './pyodide/';  // base address of the local Pyodide distribution
  window.SEMPLEX_OPENPYXL_URL = './wheels/openpyxl-3.1.5-py2.py3-none-any.whl';  // optional, XLSX import
</script>
```

`SEMPLEX_PYODIDE_URL` is passed to Pyodide as `indexURL`, so the distribution's `pyodide.mjs` and package files must be reachable under that address. Without `SEMPLEX_OPENPYXL_URL`, opening an XLSX file still requires network access to PyPI.

Version pinning, self-hosting and fully offline operation are three different things: the versions are pinned, self-hosting is supported through the globals above, and an end-to-end offline run (start-up plus CSV and XLSX import with the network blocked) has not been tested and is not claimed. The application does not verify a cryptographic digest of the downloaded runtime.

## Python package and command line

The engine in `public/engine/semplex/` is an ordinary Python package (numpy, scipy, pandas; Python 3.10 or newer), so the analyses of the application can be repeated in scripts and on a server:

```bash
pip install .                         # from the repository root; add ".[xlsx]" for Excel input
semplex --version
semplex fit data.csv --model model.lav --estimator MLR --missing fiml
semplex invariance data.csv --model model.lav --group school --estimator MLR --missing fiml --json ladder.json
```

`model.lav` holds the model in lavaan syntax (`=~`, `~`, `~~`, `:=`, `~ 1`). `semplex invariance` prints the fit at each level, the change statistics with the Chen / Cheung-Rensvold signals, the release candidates from the score tests and the latent means, and writes the full result to JSON. In Python: `from semplex import lik; res = lik.invariance(model, df, "school", estimator="MLR", missing="fiml")`. The package is not published on PyPI; install it from the repository.

## Running locally

Tested with Node.js 20 (same as in CI). The UI tests (`tools/ui-test.mjs`) do not work in Node.js 24 due to the assignment of `globalThis.navigator` in the test environment.

```bash
npm install
npm run build          # → dist/ folder
npx serve dist         # or: python -m http.server 8080 -d dist
```

Open the indicated address (e.g. http://localhost:3000). The `dist/index.html` file opened directly from disk (`file://`) will not work, because browsers block computation threads in that case - any file server is needed.

Development mode with hot reload: `npm run dev` (Vite).

## Publishing to GitHub Pages

1. Create a repository on GitHub and push the contents of this folder (`main` branch).
2. In the repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Every `push` to `main` triggers `.github/workflows/deploy.yml`: engine tests (pytest), build, interface test, and publish. The application will be available at `https://<username>.github.io/<repository>/`.

The application uses relative paths, so it works in a repository subfolder without additional configuration.

### Alternative hosting

Netlify, Cloudflare Pages, Vercel: build command `npm run build`, publish folder `dist`. University server: copy the contents of `dist/` to the WWW directory. The server performs no computations.

## Architecture

```
browser
├── React 18 + semplex-ui interface        src/ (screens in src/screens/)
│     └── engine client                    src/engine/client.js - call queue, tasks computed in chunks
└── computation thread (Web Worker)        public/engine/worker.js
      └── Pyodide 0.29.5 (CPython 3.13 in WebAssembly, from cdn.jsdelivr.net)
            └── SEMplex engine (Python)    public/engine/semplex/
                  syntax.py    lavaan syntax parser (=~, ~, ~~, :=, labels, fixed values)
                  sem.py       RAM model, ML with analytic gradient, MLM (Satorra-Bentler), fit, MI, bootstrap
                  lik.py       version 2: mean structure, FIML, MLR (Yuan-Bentler), multigroup models, invariance ladder, score tests
                  cli.py       command line (`semplex fit`, `semplex invariance`)
                  efa.py       polychoric correlations, extraction, GPA rotations, criteria for number of factors
                  data.py      import, types, missing values, personal data, careless respondents, MCAR, EM
                  measure.py   descriptives, Mardia's test, group tests, ω, α, CR, AVE, HTMT
                  bridge.py    comparison of 7 approaches
                  mediation.py PROCESS templates 4, 7, 14, and 1
                  api.py       JSON commands invoked from the interface
```

The engine is a regular Python package - the same code can be run outside the browser (`sys.path.insert(0, "public/engine")`, then `from semplex.sem import fit_model`); this is how code export works in the application.

The build (`tools/build.mjs`) uses esbuild-wasm in a single Node process, with no system-dependent binaries, so the result is identical locally and in GitHub Actions.

## Tests

| Command | What it checks |
|---|---|
| `npm run test:engine` | 58 tests. Version 2: agreement with lavaan 0.7.2 for FIML, MLR and multigroup invariance (single group, 2 and 3 groups, with and without missing data), properties that need no reference (row order, group labels, units of measurement, duplicated data, FIML = ML on complete data), clear errors for unusable input, command line. Version 1: Satorra-Bentler χ² difference test and collinearity diagnostics; agreement with lavaan on the Holzinger-Swineford (CFA: χ² = 85.306, df = 24, CFI = 0.931, RMSEA = 0.092 [0.071; 0.114], SRMR = 0.065, loadings and SE) and Political Democracy (SEM with residual covariances: χ² = 38.125, df = 35, paths and SE) datasets; syntax parser; EFA; the API path on sample data |
| `npm run test:ui` (and `SX_LANG=en`) | the built application in happy-dom, in the Polish or English version: importing the sample, all modules and main buttons, mediation templates, PL/EN report, decision and its reversal - on recorded engine responses (`tests/fixtures/engine.json`) |
| `npm run test:wasm <pyodide_folder>` | the actual `worker.js` with Pyodide in Node: WebAssembly results compared against CPython (requires a local copy of Pyodide 0.29.5 with numpy, scipy, pandas wheels); version 2 checks (MLR + FIML, invariance ladder, latent means) compare with `tests/fixtures/wasm_v2.json`, recorded by `python tools/record_wasm_v2.py` |
| `node tools/e2e-browser.mjs` (address of the served `dist` folder in `APP_URL`; CI job `browser`) | the built application in Chromium (Playwright): Pyodide starts in the page, the sample is imported, the MLR + FIML invariance ladder is run through the interface and compared with `tests/fixtures/e2e_groups_v2.json`, recorded by `python tools/record_e2e_groups.py`; run in continuous integration on every push; the same job runs `tools/screenshots.mjs`, which saves English screenshots of the group comparison (three-group synthetic data, MLR and FIML) as a CI artifact |

WebAssembly timings (Node 20, Pyodide 0.29.5 with numpy 2.2.5 and scipy 1.14.1 from local files, sample data N = 512; version 2 measured on an idle 8-thread machine): the invariance ladder with MLR and FIML (four levels, two groups, 12 indicators) takes 21.5 s in WebAssembly and 13.5 s in CPython; one MLR + FIML CFA takes 1.9 s; the WebAssembly results differ from CPython by at most 5.4·10⁻¹¹ (standard errors) in the version 2 checks. Version 1 timings: engine startup approx. 25 s (in the browser there is also the initial download of approx. 25 MB, subsequent runs use the cache), CFA 0.1 s, EFA with consensus 2.3 s, CFA bootstrap approx. 0.06 s per sample, approach comparison approx. 0.2 s per bootstrap sample.

## Validation

The `validation/` folder reproduces the validation results described in the SEMplex paper.

| Script | What it does |
|---|---|
| `Rscript validation/lavaan_reference.R` | downloads the ECSI data (`satisfaction`, N = 250 bank customers, 27 indicators; cSEM 0.7.1 package from CRAN, GPL-3 - data are not stored in the repository) and computes reference values in lavaan 0.7-2, semTools 0.5-9, and psych 2.6.9 |
| `Rscript validation/lavaan_definitions.R` | reference values for the definitions used in SEMplex (ω from a one-factor CFA, Fornell-Larcker AVE, HTMT in the original version, parallel analysis on components) and the Satorra-Bentler (2001) χ² difference test |
| `python validation/semplex_vs_lavaan.py` | compares 1988 quantities (fit, estimates, standard errors, standardized SEs and 95% CI bounds, MI, R², EFA loadings, reliability, comparative approaches); exits with an error if any reference parameter lacks a counterpart, a value is not finite, or the difference (absolute, for p-values) exceeds 10⁻⁴ → `validation/results/agreement.csv` |
| `python validation/monte_carlo.py 500` | simulation study of a human-resource-management model (autonomy → engagement → burnout → turnover intention; Likert items 1-7; N = 150, 300, 600; 500 replications) → `validation/results/monte_carlo_summary.csv` |
| `python validation/ecsi_case_study.py` (and `--zero-missing`) | reproduces all the numbers from the ECSI case study in the paper (with the data file's SHA-256 checksum and environment versions in the output) plus a sensitivity analysis with an added val2 ~~ val3 covariance; the `--zero-missing` variant is a sensitivity analysis in which a response of 0 is treated as missing (the meaning of 0 is not documented in either cSEM or plspm) |

Result: the largest normalized difference, computed as |SEMplex - reference| / max(1, |reference|), is 3.3·10⁻⁵; in the simulation, the bias of standardized SEM path coefficients does not exceed 6.0% (N = 150), and the coverage of 95% Wald intervals falls within the range 91.8-96.2%.

*English:* `validation/` reproduces the agreement study against lavaan, semTools and psych on the ECSI customer-satisfaction data and the Monte Carlo recovery study reported in the SEMplex software paper.

### Version 2.0

| Script | What it does |
|---|---|
| `Rscript validation/v2/lavaan_reference_v2.R` | reference values from lavaan 0.7.2 for FIML, MLR and multigroup models on Holzinger-Swineford (two schools), the same data with missing values added at random, and a synthetic three-group data set; writes `tests/fixtures/lavaan_v2.json` (semTools 0.5.9 is loaded by the script, but no reference value comes from it) |
| `Rscript validation/v2/lavaan_reference_score_hs.R` | `lavTestScore` reference for the scalar model of Holzinger-Swineford (complete data, ML); writes `tests/fixtures/lavaan_v2_score_hs.json`, used for the 15 score-test comparisons |
| `python validation/v2/semplex_vs_lavaan_v2.py` | refits every case and compares 8,214 quantities (fit statistics, estimates including intercepts and latent means, standard errors, standardized estimates, χ² difference tests, score tests) → `validation/v2/results/agreement_v2.json` |
| `python validation/v2/fiml_monte_carlo.py` | FIML against listwise deletion, two-factor model with a structural path (β = .40), N = 300, 500 replications, MCAR and MAR at 15% and 40% (shards run as separate processes, see the script header) |
| `python validation/v2/ladder_monte_carlo.py run 500 <shard> <shards>` and `... merge 500` | Type I error and power of the invariance steps and recovery of the differing parameter by the score tests; 7 scenarios x 500 replications, MLR, complete data |
| `Rscript validation/v2/bfi_example.R`, then `python validation/v2/bfi_example.py` | gender invariance of Neuroticism and Agreeableness in `psych::bfi` (N = 2,800, incomplete) with FIML and with listwise deletion; the data are read from the installed psych package and are not stored in the repository |

Results (lavaan 0.7.2): the largest normalized difference over the 8,214 quantities is 2.8·10⁻⁵ (median 1.1·10⁻⁷); the check against `lavTestScore` is limited to complete data, because lavaan evaluates the score test with expected information and SEMplex uses observed information under FIML and MLR. **FIML Monte Carlo** (N = 300, 500 replications, four of eight indicators incomplete, target missingness 15% or 40%; both methods applied to the same incomplete data): with MAR missingness of 15%, the relative bias of the standardized path is -11.7% after listwise deletion and -0.7% with FIML (95% interval coverage 92.8% and 94.4%; complete data: -0.7%, 94.0%); at 40%, -21.2% and -0.8% (90.3% and 95.0%). Under MCAR the bias is -0.4% and -0.8% at 15% and -2.5% and -0.8% at 40%; at 40% listwise deletion keeps 38.8 respondents on average and the empirical standard deviation of the estimate is 0.183 against 0.063. Bias, standard deviation and coverage are computed over the retained fits: 16 of 500 listwise fits at MCAR 40% (1 not converged, 15 Heywood cases) and 7 of 500 at MAR 40% (Heywood cases) were excluded, FIML fits none (per-replication records: `validation/v2/results/mc_fiml_raw.json`). **Invariance Monte Carlo** (two groups, MLR, complete data, 7 scenarios x 500 replications): in the three scenarios without a planted difference the scaled χ² difference test rejected at α = .05 in 5.6% to 8.6% of replications (the highest, 43 of 500, at the strict step with 300 + 100 respondents; the Monte Carlo standard error is about 1 percentage point), and the ΔCFI ≤ -.010 rule was met in at most 1.6% with 200 respondents per group and in 4.8% to 8.2% with 100 per group. With one intercept shifted by 0.30 the scaled test rejected in 83.0% (200 + 200) and 98.8% (400 + 400) of replications and the ΔCFI rule was met in 48.6% and 58.0%; with one loading lower by 0.20, 42.8% and 67.8% (scaled test) and 16.6% and 4.4% (ΔCFI rule). The score tests ranked the planted constraint first in 74.2% (loading, 200 + 200), 91.0% (loading, 400 + 400), 94.8% (intercept, 200 + 200) and 99.8% (intercept, 400 + 400) of replications; candidates are ranked in every replication, whereas the application shows proposals only for steps that are flagged or significant (loading, 200 + 200: 214 of 500 steps shown, the planted loading first in 184 of them). All 3,500 ladders (14,000 fits) reported convergence and no Heywood case (`validation/v2/results/mc_ladder.json`). **`psych::bfi` example** (N = 2,800, 182 respondents incomplete, binary `gender` variable of the data set): with FIML and with listwise deletion (2,618 respondents) the scaled difference test does not reject the metric step and rejects the scalar and strict steps, and the ΔCFI rule flags only the scalar step (ΔCFI = -0.025). The configural model fits poorly (scaled CFI = .898, scaled RMSEA = .081), so the example shows numerical agreement and workflow behavior, not substantive evidence about the BFI instrument; the score test ranks the intercept of item N5 first at the scalar step in both analyses.

## Sample Data

`public/samples/lojalnosc_2026.csv` - synthetic "Customer Loyalty 2026" dataset (N = 524, 18 Likert items, SAT, LOY, TRU, VAL scales, reverse-coded item Q6, cross-loading item Q16, 12 careless respondents, an email column to demonstrate personal data protection). Generator: `python tools/make_sample.py` (seed 2026).

## Limitations of this release

Relative to the specification (`specyfikacja-semplex.md`), the following have been deliberately deferred:

- **Estimators:** ML, MLM (Satorra-Bentler) and, since 2.0, MLR are available. WLSMV for ordinal data is not implemented; Likert items are treated as continuous, and MLM or MLR is recommended.
- **Missing data:** complete cases (listwise) by default; since 2.0 FIML is available in CFA, SEM and the group comparison and assumes data missing at random given the model variables (not testable from the data, and no remedy for data missing not at random). Modification indices are not available under FIML. The older "EM (covariance)" mode of the CFA module is not FIML; standard errors and tests in that mode have not been validated, so treat them with caution. Little's test remains in the data module.
- **Mean structure and constraints:** intercepts and latent means (`~ 1`) are supported since 2.0, together with the equality constraints that the invariance ladder places across groups. User-written equality and inequality constraints (`==`, `<`, `>`) in the model syntax are still skipped with a warning.
- **Group comparison:** the ladder compares up to 12 groups of a grouping variable on continuous (Likert treated as continuous) indicators. It reports change statistics and score-test proposals but does not choose the level of invariance; the ΔCFI, ΔRMSEA and ΔSRMR signals are conventions, and the Monte Carlo results above show that the ΔCFI signal is far less sensitive than the scaled χ² difference test. Releasing parameters after looking at the data is exploratory. Latent means are meaningful only under scalar invariance (at least partial). Models with ordinal indicators, more than one level of nesting, and multilevel data are out of scope.
- **ESEM** in the approach comparison is a target rotation of the EFA solution with the effect from the Φ matrix (without full ESEM error estimation); intervals are provided by bootstrap.
- **SPSS, Stata, SAS files** - v1 release; save your data as CSV or XLSX instead.
- **First run** requires internet access: the browser downloads Pyodide and packages (about 25 MB) from cdn.jsdelivr.net, then uses the cache. XLSX support installs openpyxl from PyPI on first use with an Excel file.

## Privacy

The file is read by the browser, and the engine computes in a thread of the same tab. The network is used only to download the Python environment. Columns containing personal data are skipped by default during import. The `.sxp` project file does not contain columns skipped during import by default, but it does contain the remaining responses - store it as you would the data itself.

## License and Author

MIT (implementation from scratch, no lavaan code). Sebastian Matysik, University of Szczecin, Institute of Management, Doctoral School · ORCID [0009-0002-7264-0501](https://orcid.org/0009-0002-7264-0501).

React and React DOM - MIT, © Meta Platforms, Inc. Pyodide - MPL 2.0.
