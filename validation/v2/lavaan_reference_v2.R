# Reference results for SEMplex 2.0 (mean structures, FIML, MLR, multigroup invariance).
# Run from the repository root:  Rscript validation/v2/lavaan_reference_v2.R
# Data written to tests/fixtures: hs_school.csv (Holzinger-Swineford, 2 schools), hs_mar.csv (same, with MAR missingness
# added by the rule below), syn3.csv (synthetic, 3 groups, MAR missingness; generator below, fixed seed).
suppressMessages({ library(lavaan); library(semTools); library(jsonlite) })
dir.create("tests/fixtures", showWarnings = FALSE, recursive = TRUE)

# ------------------------------------------------------------------ data
hs <- HolzingerSwineford1939[, c("school", paste0("x", 1:9))]
hs$school <- as.character(hs$school)
write.csv(hs, "tests/fixtures/hs_school.csv", row.names = FALSE)

set.seed(1)
hsm <- hs
z <- function(v) as.numeric(scale(v))
hsm$x5[runif(nrow(hs)) < plogis(-1.4 + 0.9 * z(hs$x1))] <- NA   # x5 missing more often when x1 is high
hsm$x7[runif(nrow(hs)) < plogis(-1.4 + 0.9 * z(hs$x3))] <- NA
hsm$x9[runif(nrow(hs)) < plogis(-1.6 - 0.8 * z(hs$x2))] <- NA
write.csv(hsm, "tests/fixtures/hs_mar.csv", row.names = FALSE, na = "")

gen_syn <- function(n = 300, seed = 20261201) {
  set.seed(seed)
  out <- list()
  lam_y <- c(1, .9, .8, .7); lam_z <- c(1, 1.1, .9, .8)
  nu_y <- c(2.0, 2.2, 1.8, 2.1); nu_z <- c(3.0, 2.8, 3.1, 2.9)
  th_y <- c(.5, .4, .5, .6); th_z <- c(.4, .5, .4, .5)
  for (g in 1:3) {
    a1 <- c(0, .4, -.3)[g]; v1 <- c(1, 1.2, .9)[g]
    f1 <- a1 + rnorm(n, 0, sqrt(v1))
    f2 <- c(0, .2, .4)[g] + c(.5, .5, .8)[g] * f1 + rnorm(n, 0, .7)
    ly <- lam_y; if (g == 3) ly[3] <- 1.1       # metric non-invariance of y3 in group 3
    nz <- nu_z; if (g == 2) nz[2] <- nz[2] + .4  # scalar non-invariance of z2 in group 2
    d <- data.frame(group = rep(paste0("G", g), n))
    for (j in 1:4) d[[paste0("y", j)]] <- round(nu_y[j] + ly[j] * f1 + rnorm(n, 0, sqrt(th_y[j])), 3)
    for (j in 1:4) d[[paste0("z", j)]] <- round(nz[j] + lam_z[j] * f2 + rnorm(n, 0, sqrt(th_z[j])), 3)
    out[[g]] <- d
  }
  d <- do.call(rbind, out)
  d$y2[runif(nrow(d)) < plogis(-2.0 + 0.8 * z(d$y1))] <- NA
  d$y4[runif(nrow(d)) < plogis(-2.0 + 0.8 * z(d$z3))] <- NA
  d$z1[runif(nrow(d)) < plogis(-2.2 + 0.8 * z(d$y3))] <- NA
  d
}
syn <- gen_syn()
write.csv(syn, "tests/fixtures/syn3.csv", row.names = FALSE, na = "")

# ------------------------------------------------------------------ helpers
grab <- function(f) {
  fm <- fitMeasures(f)
  pe <- parameterEstimates(f, standardized = TRUE)
  if (!"group" %in% names(pe)) pe$group <- 1L
  pe <- pe[pe$op %in% c("=~", "~", "~~", "~1", ":="), c("group", "lhs", "op", "rhs", "est", "se", "std.all")]
  o <- lavInspect(f, "options")
  list(fit = as.list(fm), params = pe, n = lavInspect(f, "ntotal"), nobs = unlist(lavInspect(f, "nobs")),
       converged = lavInspect(f, "converged"),
       opts = list(information = o$information, se = o$se, test = o$test, estimator = o$estimator, missing = o$missing,
                   meanstructure = o$meanstructure))
}
lrt <- function(fl, method) {
  r <- tryCatch(do.call(lavTestLRT, c(unname(fl), list(method = method, model.names = names(fl)))), error = function(e) NULL)
  if (is.null(r)) NULL else as.data.frame(r)
}
ladder <- function(model, data, group, est, miss = "listwise", partial = NULL, extra_regr = FALSE) {
  eq <- list(configural = NULL, metric = "loadings", scalar = c("loadings", "intercepts"),
             strict = c("loadings", "intercepts", "residuals"))
  if (extra_regr) { eq$regressions <- c("loadings", "intercepts", "residuals", "regressions") }
  fits <- list()
  for (nm in names(eq)) {
    a <- list(model = model, data = data, group = group, estimator = est, meanstructure = TRUE)
    if (miss == "fiml") a$missing <- "fiml"
    if (!is.null(eq[[nm]])) a$group.equal <- eq[[nm]]
    if (!is.null(partial) && nm %in% c("scalar", "strict")) a$group.partial <- partial
    fits[[nm]] <- do.call(cfa, a)
  }
  list(fits = lapply(fits, grab), lrt_standard = lrt(fits, "standard"),
       lrt_sb2001 = if (est != "ML") lrt(fits, "satorra.bentler.2001") else NULL,
       lrt_satorra2000 = if (est != "ML") lrt(fits, "satorra.2000") else NULL)
}

M3 <- "visual =~ x1 + x2 + x3\ntextual =~ x4 + x5 + x6\nspeed =~ x7 + x8 + x9"
MS <- "F1 =~ y1 + y2 + y3 + y4\nF2 =~ z1 + z2 + z3 + z4\nF2 ~ F1"
out <- list(versions = list(lavaan = as.character(packageVersion("lavaan")), semTools = as.character(packageVersion("semTools")), R = R.version.string),
            M3 = M3, MS = MS)

# ------------------------------------------------------------------ single group
out$single <- list(
  hs_ms_ML    = grab(cfa(M3, hs, meanstructure = TRUE)),
  hs_ms_MLM   = grab(cfa(M3, hs, estimator = "MLM", meanstructure = TRUE)),
  hs_ms_MLR   = grab(cfa(M3, hs, estimator = "MLR", meanstructure = TRUE)),
  hs_nm_MLR   = grab(cfa(M3, hs, estimator = "MLR")),
  hsm_listwise_ML = grab(cfa(M3, hsm)),
  hsm_fiml_ML  = grab(cfa(M3, hsm, missing = "fiml")),
  hsm_fiml_MLR = grab(cfa(M3, hsm, missing = "fiml", estimator = "MLR")),
  syn_sem_fiml_ML  = grab(sem(MS, syn[syn$group == "G1", -1], missing = "fiml")),
  syn_sem_fiml_MLR = grab(sem(MS, syn[syn$group == "G1", -1], missing = "fiml", estimator = "MLR"))
)

# ------------------------------------------------------------------ multigroup ladders
out$multi <- list(
  hs_ML  = ladder(M3, hs, "school", "ML"),
  hs_MLM = ladder(M3, hs, "school", "MLM"),
  hs_MLR = ladder(M3, hs, "school", "MLR"),
  hs_partial_ML = ladder(M3, hs, "school", "ML", partial = c("x3~1")),
  hsm_fiml_ML  = ladder(M3, hsm, "school", "ML", miss = "fiml"),
  hsm_fiml_MLR = ladder(M3, hsm, "school", "MLR", miss = "fiml"),
  syn3_fiml_ML  = ladder(MS, syn, "group", "ML", miss = "fiml", extra_regr = TRUE),
  syn3_fiml_MLR = ladder(MS, syn, "group", "MLR", miss = "fiml", extra_regr = TRUE),
  syn3_partial_fiml_ML = ladder(MS, syn, "group", "ML", miss = "fiml", partial = c("F1=~y3", "z2~1"))
)
# score tests for the scalar model (used to check the partial-invariance proposals)
fsc <- cfa(MS, syn, group = "group", group.equal = c("loadings", "intercepts"), meanstructure = TRUE, missing = "fiml")
ts <- lavTestScore(fsc, epc = TRUE)
pt <- parTable(fsc)
out$score_syn3_scalar <- list(uni = as.data.frame(ts$uni), total = as.list(ts$test),
                              partable = pt[, c("id", "lhs", "op", "rhs", "group", "free", "plabel")])

jsonlite::write_json(out, "tests/fixtures/lavaan_v2.json", digits = NA, auto_unbox = TRUE, na = "string", pretty = FALSE)
cat("written tests/fixtures/lavaan_v2.json:", file.size("tests/fixtures/lavaan_v2.json"), "bytes\n")
