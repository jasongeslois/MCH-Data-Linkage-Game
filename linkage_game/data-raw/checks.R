# Self-checks for the synthetic data in "The Unmatched".
#
# run_checks() proves that the generated tables tell the intended story: the
# linkage looks fine in 2024, breaks silently in 2025 at the four migrated
# hospitals, and is fully explained by the vendor's format changes. Every
# check calls stopifnot() with a named message, so a bad parameter change
# fails loudly instead of shipping a game whose answers drift.
#
# Needs data-raw/linkage_helpers.R to be sourced first.

MIGRATED  <- c("H02", "H05", "H07", "H08")   # phase 1 of the AHDS vendor switch
BUNDLE    <- c("H01", "H03", "H06")          # hemorrhage bundle (fall 2024)
GO_LIVE   <- as.Date("2025-01-06")
H09_CLOSE <- as.Date("2025-03-31")

pct <- function(x) 100 * x
in_range <- function(x, lo, hi) !is.na(x) && x >= lo && x <= hi
# Rounding safety: a value is safe if it is not within 0.05 of an x.5 boundary.
round_safe <- function(x) abs((x - floor(x)) - 0.5) > 0.05
by_year <- function(tbl, yr, col) tbl[[col]][tbl$year == yr]
as_answer <- function(x) sprintf("%d", as.integer(round(x)))

# Do two MRNs differ in exactly one digit of the same-length number?
one_digit_apart <- function(a, b) {
  da <- str_extract(a, "\\d+$")
  db <- str_extract(b, "\\d+$")
  same_len <- nchar(da) == nchar(db)
  diffs <- vapply(seq_along(da), function(i) {
    if (!same_len[i]) return(NA_integer_)
    sum(strsplit(da[i], "")[[1]] != strsplit(db[i], "")[[1]])
  }, integer(1))
  same_len & !is.na(diffs) & diffs == 1
}

run_checks <- function(births, stays, facilities, typo_stay_ids = NULL) {

  # --- 0. Volume -----------------------------------------------------------
  birth_year <- as.integer(substr(births$birth_date, 1, 4))
  n_by_year <- table(factor(birth_year, levels = c(2024, 2025)))
  stopifnot(
    "0: births per year are near 6,000 (5,700-6,300)" =
      all(n_by_year >= 5700 & n_by_year <= 6300)
  )

  # --- 1. Keys --------------------------------------------------------------
  birth_keys <- births[c("birth_id", "birth_date", "facility_id",
                         "mother_mrn", "mother_dob")]
  stay_keys <- stays[c("stay_id", "facility_id", "mrn", "mother_dob",
                       "admit_date", "discharge_date", "stay_type", "smm_flag")]
  stopifnot(
    "1: birth_id is unique" = !anyDuplicated(births$birth_id),
    "1: stay_id is unique" = !anyDuplicated(stays$stay_id),
    "1: no NA keys in births" = !anyNA(birth_keys),
    "1: no NA keys in discharges" = !anyNA(stay_keys),
    "1: birth_id format is AByy-000000" =
      all(str_detect(births$birth_id, "^AB2[45]-\\d{6}$")),
    "1: stay_id format is STyy-0000000" =
      all(str_detect(stays$stay_id, "^ST2[45]-\\d{7}$")),
    "1: every births facility_id exists in facilities" =
      all(births$facility_id %in% facilities$facility_id),
    "1: every discharge facility_id exists in facilities" =
      all(stays$facility_id %in% facilities$facility_id),
    "1: out-of-hospital births have no AHDS stays" =
      !any(stays$facility_id %in% OUT_OF_HOSPITAL),
    "1: smm_flag is integer 0/1" =
      is.integer(stays$smm_flag) && all(stays$smm_flag %in% c(0L, 1L)),
    "1: stay_type is delivery or antepartum" =
      all(stays$stay_type %in% c("delivery", "antepartum"))
  )

  # --- One delivery per mother (design 6.2) ---------------------------------
  stopifnot(
    "j: no mother appears in more than one birth row" =
      !anyDuplicated(births$mother_mrn)
  )

  # --- 2. Where and when the linkage broke ---------------------------------
  naive <- link_naive(births, stays)
  by_fac <- naive |>
    group_by(facility_id, year) |>
    summarise(match = mean(!is.na(stay_id)), .groups = "drop")
  mig25 <- filter(by_fac, facility_id %in% MIGRATED, year == 2025)
  non_mig <- filter(by_fac, !facility_id %in% MIGRATED)
  admit <- as.Date(stays$admit_date)
  new_dob <- str_detect(stays$mother_dob, "^\\d{2}/\\d{2}/\\d{4}$")
  new_mrn <- !str_starts(stays$mrn, "MRN-")
  should_be_new <- stays$facility_id %in% MIGRATED & admit >= GO_LIVE
  stopifnot(
    "2: each migrated hospital's naive 2025 match rate is < 5%" =
      nrow(mig25) == 4 && all(mig25$match < 0.05),
    "2: each non-migrated hospital matches >= 95% in both years" =
      all(non_mig$match >= 0.95),
    "2: no new-format DOB or MRN before 2025-01-06" =
      !any((new_dob | new_mrn) & admit < GO_LIVE),
    "2: every migrated stay on or after go-live uses both new formats" =
      all((new_dob & new_mrn) == should_be_new)
  )

  # --- 3. The reference repair recovers every key except planted typos -----
  registry_keys <- births |>
    transmute(facility_id, mrn = mother_mrn,
              mother_dob = as.Date(mother_dob, "%Y-%m-%d"), birth_mrn = mother_mrn)
  migrated <- stays[should_be_new, ] |>
    mutate(mrn = repair_mrn(mrn), mother_dob = repair_dob(mother_dob))
  unrecovered <- anti_join(migrated, registry_keys,
                           by = c("facility_id", "mrn", "mother_dob"))
  # A planted typo has a registry mother at the same facility, with the same
  # DOB, whose MRN differs in exactly one digit.
  typo_like <- unrecovered |>
    inner_join(select(registry_keys, -mrn), by = c("facility_id", "mother_dob"),
               relationship = "many-to-many") |>
    filter(one_digit_apart(mrn, birth_mrn)) |>
    distinct(stay_id)
  stopifnot(
    "3: every migrated DOB parses with the reference repair" =
      !anyNA(migrated$mother_dob),
    "3: every unrecovered migrated record is a one-digit MRN typo" =
      nrow(unrecovered) == nrow(typo_like),
    "3: unrecovered migrated records are exactly the planted typos" =
      is.null(typo_stay_ids) ||
        setequal(unrecovered$stay_id, intersect(typo_stay_ids, migrated$stay_id))
  )

  # --- Core numbers ---------------------------------------------------------
  naive_match <- match_rate(naive)
  naive_smm   <- smm_rate(naive)
  repaired    <- tryCatch(link_repaired(births, stays), error = function(e) NULL)
  stopifnot(
    "5: delivery-only repaired join passes relationship = 'one-to-one'" =
      !is.null(repaired)
  )
  rep_match   <- match_rate(repaired)
  rep_smm     <- smm_rate(repaired)
  unfiltered  <- link_repaired(births, stays, delivery_only = FALSE)
  unf_smm     <- smm_rate(unfiltered)
  ddmm        <- link_repaired(births, stays, dob_format = "%d/%m/%Y")
  ddmm_match  <- match_rate(ddmm)
  ddmm_smm    <- smm_rate(ddmm)
  stay_year   <- as.integer(substr(stays$admit_date, 1, 4))
  l3_count    <- sum(stay_year == 2025 & new_dob)

  v <- list(
    naive_match_2024    = pct(by_year(naive_match, 2024, "match")),
    naive_match_2025    = pct(by_year(naive_match, 2025, "match")),
    naive_smm_2024      = by_year(naive_smm, 2024, "smm"),
    naive_smm_2025      = by_year(naive_smm, 2025, "smm"),
    l3_mmdd_count_2025  = l3_count,
    repaired_match_2024 = pct(by_year(rep_match, 2024, "match")),
    repaired_match_2025 = pct(by_year(rep_match, 2025, "match")),
    corrected_smm_2024  = by_year(rep_smm, 2024, "smm"),
    corrected_smm_2025  = by_year(rep_smm, 2025, "smm"),
    unfiltered_smm_2025 = by_year(unf_smm, 2025, "smm"),
    ddmm_match_2025     = pct(by_year(ddmm_match, 2025, "match")),
    ddmm_smm_2025       = by_year(ddmm_smm, 2025, "smm")
  )
  v$unmatched_2025 <- 100 - v$naive_match_2025

  # --- 4. Targets -------------------------------------------------------------
  stopifnot(
    "4: naive 2024 match is 96-98" = in_range(v$naive_match_2024, 96, 98),
    "4: naive 2025 match is 58-64" = in_range(v$naive_match_2025, 58, 64),
    "4: naive 2025 SMM is 40-46"   = in_range(v$naive_smm_2025, 40, 46),
    "4: naive 2024 SMM is 78-86"   = in_range(v$naive_smm_2024, 78, 86),
    "4: repaired 2025 match is 95-97" = in_range(v$repaired_match_2025, 95, 97),
    "4: corrected 2025 SMM is 76-84"  = in_range(v$corrected_smm_2025, 76, 84),
    "4: L3 count is about 2,400 (2,000-2,600)" =
      in_range(v$l3_mmdd_count_2025, 2000, 2600)
  )

  # --- 5. Antepartum stays break a one-to-one join ----------------------------
  dup_mothers <- unfiltered |> count(birth_id) |> filter(n > 1) |> nrow()
  v$duplicate_mothers <- dup_mothers
  stopifnot(
    "5: unfiltered join has >= 50 duplicate mothers" = dup_mothers >= 50,
    "5: unfiltered 2025 SMM differs from the correct value by >= 3" =
      abs(v$unfiltered_smm_2025 - v$corrected_smm_2025) >= 3,
    "5: unfiltered 2025 SMM differs from every other trap value" =
      length(unique(round(c(v$unfiltered_smm_2025, v$corrected_smm_2025,
                            v$naive_smm_2025, v$ddmm_smm_2025)))) ==
        length(unique(round(c(v$corrected_smm_2025, v$naive_smm_2025,
                              v$ddmm_smm_2025)))) + 1
  )

  # --- 6. The DD/MM trap -----------------------------------------------------
  stopifnot(
    "6: DD/MM repaired match is >= 10 points lower" =
      v$repaired_match_2025 - v$ddmm_match_2025 >= 10,
    "6: DD/MM final SMM differs from the correct answer" =
      round(v$ddmm_smm_2025) != round(v$corrected_smm_2025)
  )

  # --- 7. Red herrings stay ruled out -----------------------------------------
  bundle_rates <- filter(by_fac, facility_id %in% BUNDLE)
  h09_dates <- as.Date(births$birth_date[births$facility_id == "H09"])
  h04 <- table(birth_year[births$facility_id == "H04"])
  matched_delivery_smm <- repaired |>
    filter(!is.na(stay_id)) |>
    group_by(year) |>
    summarise(smm = mean(smm_flag) * 10000, .groups = "drop")
  v$matched_delivery_smm_2024 <- by_year(matched_delivery_smm, 2024, "smm")
  v$matched_delivery_smm_2025 <- by_year(matched_delivery_smm, 2025, "smm")
  bundle_fac <- facilities$facility_id[facilities$bundle_participant]
  stopifnot(
    "7: bundle hospitals are H01, H03, H06" = setequal(bundle_fac, BUNDLE),
    "7: no bundle hospital migrated" = length(intersect(bundle_fac, MIGRATED)) == 0,
    "7: bundle hospitals match >= 95% in both years" =
      nrow(bundle_rates) == 6 && all(bundle_rates$match >= 0.95),
    "7: zero H09 births after 2025-03-31" = !any(h09_dates > H09_CLOSE),
    "7: H04 has more births in 2025 than 2024" = h04[["2025"]] > h04[["2024"]],
    "7: matched-delivery SMM changes < 10 per 10,000 year over year" =
      abs(v$matched_delivery_smm_2025 - v$matched_delivery_smm_2024) < 10
  )

  # --- j. The L2 answer is unambiguous ---------------------------------------
  unmatched_25 <- naive |>
    filter(year == 2025, is.na(stay_id)) |>
    count(facility_id, sort = TRUE)
  stopifnot(
    "j: top 4 facilities by unmatched 2025 births are H02, H05, H07, H08" =
      setequal(unmatched_25$facility_id[1:4], MIGRATED),
    "j: the 5th facility has fewer than half the unmatched births of the 4th" =
      unmatched_25$n[5] < unmatched_25$n[4] / 2
  )

  # --- 8. Rounding safety ----------------------------------------------------
  stopifnot(
    "8: L1 answer is not near an x.5 boundary" = round_safe(v$naive_match_2025),
    "8: L4 answer is not near an x.5 boundary" = round_safe(v$repaired_match_2025),
    "8: L5 answer is not near an x.5 boundary" = round_safe(v$corrected_smm_2025),
    "8: L1 wrong value (2024 rate) is not near an x.5 boundary" =
      round_safe(v$naive_match_2024)
  )

  # --- 9. Synthetic guardrails ------------------------------------------------
  person_cols <- c(names(births), names(stays),
                   setdiff(names(facilities), "facility_name"))
  stopifnot(
    "9: registry MRNs match ^MRN-H0[1-9]-\\d{6}$" =
      all(str_detect(births$mother_mrn, "^MRN-H0[1-9]-\\d{6}$")),
    "9: no column names suggest names, addresses or SSNs" =
      !any(str_detect(person_cols,
        regex("name|first|last|addr|street|city|zip|ssn|social|phone|email",
              ignore_case = TRUE)))
  )

  # --- Showcase mother (L3) ---------------------------------------------------
  sc_birth <- births[births$mother_mrn == "MRN-H05-001234", ]
  sc_stay  <- stays[stays$mrn == "H05-1234", ]
  stopifnot(
    "showcase: one 2025 H05 birth with an ISO DOB" =
      nrow(sc_birth) == 1 && sc_birth$facility_id == "H05" &&
        substr(sc_birth$birth_date, 1, 4) == "2025" &&
        str_detect(sc_birth$mother_dob, "^\\d{4}-\\d{2}-\\d{2}$"),
    "showcase: one AHDS delivery stay as H05-1234 with an MM/DD DOB, day <= 12" =
      nrow(sc_stay) == 1 && sc_stay$stay_type == "delivery" &&
        repair_dob(sc_stay$mother_dob) == as.Date(sc_birth$mother_dob) &&
        as.integer(substr(sc_stay$mother_dob, 4, 5)) <= 12
  )

  # --- Answers and wrong values ---------------------------------------------
  wrong <- function(answer, ...) {
    pairs <- list(...)
    out <- list()
    for (p in pairs) {
      value <- as_answer(p[[1]])
      if (value != answer && !value %in% vapply(out, `[[`, "", "value")) {
        out[[length(out) + 1]] <- list(value = value, message = p[[2]])
      }
    }
    out
  }
  a1 <- as_answer(v$naive_match_2025)
  a3 <- as_answer(v$l3_mmdd_count_2025)
  a4 <- as_answer(v$repaired_match_2025)
  a5 <- as_answer(v$corrected_smm_2025)
  # decimals = 0: the answer box rounds numeric input to a whole number
  # before hashing (build_hashes.py copies it into game/answers.js).
  levels <- list(
    "1" = list(mode = "percent", decimals = 0L, answer = a1, wrong = wrong(a1,
      list(v$naive_match_2024, "That's 2024. The headline is about 2025."),
      list(v$unmatched_2025, "That's the share that didn't match."))),
    "2" = list(mode = "sorted-list", answer = paste(sort(MIGRATED), collapse = ","),
               wrong = list()),
    "3" = list(mode = "number", decimals = 0L, answer = a3, wrong = list()),
    "4" = list(mode = "percent", decimals = 0L, answer = a4, wrong = wrong(a4,
      list(v$ddmm_match_2025, "Check the vendor's date format."))),
    "5" = list(mode = "number", decimals = 0L, answer = a5, wrong = wrong(a5,
      list(v$naive_smm_2025, "That's the unrepaired number. Did you use your repaired join?"),
      list(v$unfiltered_smm_2025, "Close. Did every stay count, or only deliveries?"),
      list(v$ddmm_smm_2025, "Check the vendor's date format.")))
  )
  # The wrong() helper already drops matches; this guards future edits.
  stopifnot(
    "j: every wrong value differs from its level's answer" =
      all(vapply(levels, function(l) all(vapply(l$wrong, `[[`, "", "value") != l$answer),
                 logical(1)))
  )

  list(levels = levels, summary = v)
}
