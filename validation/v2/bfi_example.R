# Real incomplete questionnaire data: psych::bfi (25 IPIP Big Five items, 2800 respondents, SAPA project; Revelle et al.).
# Measurement invariance of Neuroticism (N1-N5) and Agreeableness (A1-A5, A1 reverse keyed) across gender, with FIML and MLR.
# The data are read from the installed psych package and are NOT redistributed in this repository (psych is GPL-2 | GPL-3).
# Run from the repository root:  Rscript validation/v2/bfi_example.R
suppressMessages({ library(lavaan); library(psych); library(jsonlite) })
dir.create("validation/v2/data", showWarnings = FALSE, recursive = TRUE)
dir.create("validation/v2/results", showWarnings = FALSE, recursive = TRUE)
d <- psych::bfi[, c(paste0("N", 1:5), paste0("A", 1:5), "gender")]
d$A1 <- 7 - d$A1                         # reverse keyed, 6-point scale
d$gender <- ifelse(d$gender == 1, "male", "female")
d <- d[order(match(d$gender, c("male", "female")), seq_len(nrow(d))), ]   # male first = reference group
write.csv(d, "validation/v2/data/bfi_NA.csv", row.names = FALSE, na = "")
model <- "N =~ N1 + N2 + N3 + N4 + N5\nA =~ A1 + A2 + A3 + A4 + A5"
eq <- list(configural = NULL, metric = "loadings", scalar = c("loadings", "intercepts"), strict = c("loadings", "intercepts", "residuals"))
run <- function(miss) {
  fits <- lapply(names(eq), function(nm) {
    a <- list(model = model, data = d, group = "gender", estimator = "MLR", meanstructure = TRUE)
    if (miss == "fiml") a$missing <- "fiml"
    if (!is.null(eq[[nm]])) a$group.equal <- eq[[nm]]
    do.call(cfa, a)
  })
  names(fits) <- names(eq)
  lr <- as.data.frame(do.call(lavTestLRT, c(unname(fits), list(method = "satorra.bentler.2001", model.names = names(eq)))))
  lr$level <- names(eq)
  pe <- parameterEstimates(fits$scalar); lm <- pe[pe$op == "~1" & pe$lhs %in% c("N", "A"), c("group", "lhs", "est", "se")]
  list(n = lavInspect(fits$configural, "nobs"), fits = lapply(fits, function(f) as.list(fitMeasures(f))), lrt = lr, latent_means_scalar = lm)
}
out <- list(versions = list(lavaan = as.character(packageVersion("lavaan")), psych = as.character(packageVersion("psych"))),
            n_total = nrow(d), n_complete_rows = sum(complete.cases(d)), missing_per_item = as.list(colSums(is.na(d[, 1:10]))),
            fiml = run("fiml"), listwise = run("listwise"))
write_json(out, "validation/v2/results/bfi_lavaan.json", digits = NA, auto_unbox = TRUE, na = "string")
cat("done; complete rows:", out$n_complete_rows, "of", out$n_total, "\n")
