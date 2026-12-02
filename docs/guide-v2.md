# SEMplex 2.0: incomplete data and group comparison - quick guide

The full manual of version 1.3 is `SEMplex_instruction.pdf` (archival). This page covers what is new in 2.0. Application: https://s-matysik.github.io/semplex_v2.0/

## 1. Keep respondents with missing answers (FIML)

1. Import your file and finish the Data steps as before. Missing values stay missing.
2. In the CFA or SEM module open the missing-data option and choose **FIML (full information)**. Every respondent with at least one observed model indicator is used; the sample size shown is the number of such respondents.
3. FIML assumes that data are missing at random given the variables in the model. This cannot be tested from the data, and FIML does not help with data missing not at random.
4. The **MLR** estimator (Huber-White standard errors, Yuan-Bentler scaled test) works with or without missing data. MLM needs complete data: with FIML the engine fits MLR instead and every output (screen, code, log) says MLR.
5. Modification indices are not available under FIML.

## 2. Check whether a scale measures the same thing in every group (Group comparison)

1. Open **Group comparison** and define the model in lavaan syntax (the screen takes the model of the CFA module).
2. Choose the **grouping variable** (a column with 2 to 12 values; at least a few dozen respondents per group are recommended), the estimator (MLR recommended) and the missing-data mode.
3. Run the ladder. Four models are fitted one after another: configural (same structure), metric (equal loadings), scalar (equal loadings and intercepts) and strict (also equal residual variances).
4. Read the tables:
   * **Fit at each level:** scaled CFI, TLI, RMSEA and SRMR for MLM and MLR.
   * **Changes between levels:** the scaled difference test (Satorra-Bentler 2001; ordinary likelihood-ratio test for ML), delta CFI, delta RMSEA and delta SRMR (more constrained minus preceding model). The delta CFI rule (<= -.010) and the combined rule of Chen (2007) are conventions; they are shown beside the tests and the program does not choose a level.
   * **Candidates for release:** score tests that rank the equality constraints which, if released, would reduce misfit most. The tests run for steps that are flagged or significant.
5. To release a constraint, press **Release and refit** on one candidate. The model is refitted, the action is labelled exploratory and written to the Decision log with its score statistic and appears in the Methods paragraph.
6. **Latent means** relative to the first group are shown with the level they come from; they are meaningful only under at least partial scalar invariance.
7. **Code:** Python and lavaan scripts, plus the analysis data as CSV, reproduce the result outside the browser.

The first start needs internet access to download the Python runtime (about 25 MB); fully offline start has not been tested.

## 3. Python package and command line

```bash
pip install .                 # from the repository root (Python 3.10 or newer)
semplex --version
semplex fit data.csv --model model.lav --estimator MLR --missing fiml
semplex invariance data.csv --model model.lav --group school --estimator MLR --missing fiml --json ladder.json
```

In Python: `from semplex import lik; res = lik.invariance(model_text, dataframe, "school", estimator="MLR", missing="fiml")`.
