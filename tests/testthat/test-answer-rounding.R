# Rounding safety for the numeric answers, computed from the shipped case
# files (never from data-raw/answers.local.json, and no answer is written
# here). R's round() goes to the even number at an exact .5 and the answer box
# rounds half up, so every unrounded value must sit well away from x.5.
# Run from the project root: Rscript -e 'testthat::test_dir("tests/testthat")'

root <- c(".", "../..")
root <- root[file.exists(file.path(root, "data-raw/checks.R"))][1]
source(file.path(root, "data-raw/linkage_helpers.R"))
source(file.path(root, "data-raw/checks.R"))

read_case <- function(name) read.csv(file.path(root, "data", name))
result <- run_checks(read_case("births.csv"), read_case("discharges.csv"),
                     read_case("facilities.csv"))
v <- result$summary

# The unrounded value behind each numeric level's answer
numeric_levels <- list(
  "1" = v$naive_match_2025,      # percent
  "3" = v$l3_mmdd_count_2025,    # count
  "4" = v$repaired_match_2025,   # percent
  "5" = v$corrected_smm_2025     # per 10,000
)

test_that("every numeric level is a whole number or more than 0.05 from x.5", {
  for (lvl in names(numeric_levels)) {
    x <- numeric_levels[[lvl]]
    expect_true(is.numeric(x) && length(x) == 1 && is.finite(x), info = lvl)
    # expect_gt() has no info argument, so the level goes in the label
    expect_gt(abs((x - floor(x)) - 0.5), 0.05,
              label = paste0("level ", lvl, "'s distance from x.5"))
  }
})

test_that("the answer box (half up) and R's round() agree on each value", {
  for (lvl in names(numeric_levels)) {
    x <- numeric_levels[[lvl]]
    expect_identical(floor(x + 0.5), round(x), info = lvl)
  }
})

test_that("no answer can be written as -0 or be negative", {
  expect_identical(as_answer(-0), "0")
  expect_identical(as_answer(-0.3), "0")
  for (lvl in names(result$levels)) {
    expect_false(startsWith(result$levels[[lvl]]$answer, "-"), info = lvl)
  }
  for (lvl in names(numeric_levels)) expect_gte(numeric_levels[[lvl]], 0.5)
})
