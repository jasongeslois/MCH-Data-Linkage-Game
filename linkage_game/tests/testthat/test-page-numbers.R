# The Level 5 page states two data-derived rates in its prose: the draft 2025
# rate on the rate card and 2024's rate in the model briefing. Read both from
# the page text and recompute them from the shipped case files, so the page
# can't drift if the data are ever rebuilt. No answer value is written here.
# Run from the project root: Rscript -e 'testthat::test_dir("tests/testthat")'

root <- c(".", "../..")
root <- root[file.exists(file.path(root, "data-raw/linkage_helpers.R"))][1]
source(file.path(root, "data-raw/linkage_helpers.R"))

read_case <- function(name) read.csv(file.path(root, "data", name))
births <- read_case("births.csv")
stays <- read_case("discharges.csv")

page <- paste(readLines(file.path(root, "levels/level-5.qmd"), warn = FALSE),
              collapse = " ")
page <- gsub("\\s+", " ", page)

# The one number that follows a phrase on the page, as text ("42.6")
number_after <- function(phrase) {
  m <- regmatches(page, regexec(paste0(phrase, "\\s*([0-9]+\\.[0-9])"), page))[[1]]
  if (length(m) == 2) m[2] else NA_character_
}

rate_text <- function(rates, yr) {
  sprintf("%.1f", rates$smm[rates$year == yr])
}

test_that("the rate card's draft 2025 rate matches Sarah's join on the data", {
  on_page <- number_after("Draft \\(Sarah's script\\):")
  expect_false(is.na(on_page))
  expect_identical(on_page, rate_text(smm_rate(link_naive(births, stays)), 2025))
})

test_that("the briefing's 2024 rate matches the repaired join on the data", {
  on_page <- number_after("2024's")
  expect_false(is.na(on_page))
  expect_identical(on_page, rate_text(smm_rate(link_repaired(births, stays)), 2024))
})
