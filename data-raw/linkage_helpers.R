# Author-side linkage helpers for "The Unmatched".
#
# These are the reference versions of the joins learners write in the game.
# make_data.R and checks.R use them to prove the synthetic data tells the
# intended story; tests/testthat/test-linkage-helpers.R tests them.
# Base R + dplyr + stringr only, to match what runs in the browser.

suppressPackageStartupMessages({
  library(dplyr)
  library(stringr)
})

# Out-of-hospital births have no AHDS stay by design, so every linkage
# drops them from the denominator.
OUT_OF_HOSPITAL <- c("BC1", "HOME")

# Rebuild a registry-style MRN ("MRN-H05-001234") from the migrated
# "simplified" form ("H05-1234"). Full MRNs pass through unchanged.
repair_mrn <- function(x) {
  if_else(
    str_starts(x, "MRN-"),
    x,
    str_c("MRN-", str_extract(x, "H\\d{2}"), "-",
          str_pad(str_extract(x, "\\d+$"), 6, pad = "0"))
  )
}

# Parse a DOB stored either as ISO or in the migrated format. Explicit
# formats return NA instead of guessing. `alt_format` exists so the checks
# can build the DD/MM trap ("%d/%m/%Y"); the correct format is MM/DD/YYYY.
repair_dob <- function(x, alt_format = "%m/%d/%Y") {
  coalesce(as.Date(x, "%Y-%m-%d"), as.Date(x, alt_format))
}

# Hospital births with a delivery year, as the former analyst's script
# prepares them.
hospital_births <- function(births) {
  births |>
    filter(!facility_id %in% OUT_OF_HOSPITAL) |>
    mutate(year = as.integer(substr(birth_date, 1, 4)))
}

# Exactly what data/evidence/sarah_linkage.R does: join on the raw keys.
link_naive <- function(births, stays) {
  hospital_births(births) |>
    left_join(stays, by = c("facility_id", "mother_mrn" = "mrn", "mother_dob"))
}

# The repaired join: rebuild the stays' MRN and DOB, parse the registry DOB
# with its explicit ISO format, and (by default) keep delivery stays only so
# the join can assert one stay per birth.
link_repaired <- function(births, stays, delivery_only = TRUE,
                          dob_format = "%m/%d/%Y") {
  stays <- stays |>
    mutate(mrn = repair_mrn(mrn),
           mother_dob = repair_dob(mother_dob, dob_format))
  if (delivery_only) stays <- filter(stays, stay_type == "delivery")
  hospital_births(births) |>
    mutate(mother_dob = as.Date(mother_dob, "%Y-%m-%d")) |>
    left_join(stays,
              by = c("facility_id", "mother_mrn" = "mrn", "mother_dob"),
              relationship = if (delivery_only) "one-to-one" else "many-to-many")
}

# Share of linked rows that found a stay, by year (0 to 1).
match_rate <- function(linked) {
  linked |>
    group_by(year) |>
    summarise(match = mean(!is.na(stay_id)), .groups = "drop")
}

# SMM per 10,000 rows, by year. The formula keeps `na.rm = TRUE` on purpose:
# the game's fix is a match-rate guard, not dropping `na.rm`.
smm_rate <- function(linked) {
  linked |>
    group_by(year) |>
    summarise(smm = sum(smm_flag, na.rm = TRUE) / n() * 10000, .groups = "drop")
}
