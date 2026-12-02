# Reference score tests (lavaan lavTestScore) for the scalar model of Holzinger-Swineford 1939, two schools, ML, complete data.
# Used by validation/v2/semplex_vs_lavaan_v2.py for the 15 score-test comparisons. lavTestScore evaluates the test with expected
# information, so the comparison is limited to complete-data ML (SEMplex uses observed information under FIML and MLR).
# Run from the repository root:  Rscript validation/v2/lavaan_reference_score_hs.R   -> tests/fixtures/lavaan_v2_score_hs.json
suppressMessages({ library(lavaan); library(jsonlite) })
hs <- HolzingerSwineford1939[, c("school", paste0("x", 1:9))]
hs$school <- as.character(hs$school)
M3 <- paste(readLines("tests/fixtures/hs_model.lav", warn = FALSE), collapse = "\n")
fit <- cfa(M3, hs, group = "school", group.equal = c("loadings", "intercepts"), meanstructure = TRUE)
ts <- lavTestScore(fit)
pt <- parTable(fit)
out <- list(uni = as.data.frame(ts$uni),
            partable = pt[, c("id", "lhs", "op", "rhs", "group", "free", "plabel")],
            group_order = lavInspect(fit, "group.label"))
write_json(out, "tests/fixtures/lavaan_v2_score_hs.json", digits = NA, auto_unbox = TRUE, na = "string", pretty = FALSE)
cat("written tests/fixtures/lavaan_v2_score_hs.json; lavaan", as.character(packageVersion("lavaan")), "\n")
