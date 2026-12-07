# Synthetic data generator for "The Unmatched".
#
# Story: the Atlantis Bureau of Family Health reports severe maternal
# morbidity (SMM) per 10,000 hospital births by linking the Atlantis Birth
# Registry to the Atlantis Hospital Discharge System (AHDS). On 2025-01-06,
# four hospitals (H02, H05, H07, H08) moved AHDS to a new vendor platform.
# The new platform writes DOBs as MM/DD/YYYY, "simplifies" MRNs and exports
# antepartum stays too. The linkage script wasn't re-checked after the
# switch, so the 2025 SMM rate appears to drop by half. Every table below exists to tell that story.
#
# All data are synthetic. No person names appear in any table.
# Run from the project root:  Rscript data-raw/make_data.R
# Outputs: data/*.csv, data/evidence/*, data-raw/answers.local.json (gitignored)

source("data-raw/linkage_helpers.R")
source("data-raw/checks.R")
set.seed(2026)

# ---- Tuning parameters ---------------------------------------------------
# Tuned until every check in checks.R passes and the answers land near the
# story's targets (see the printed summary).
N_BIRTHS     <- c("2024" = 6018, "2025" = 6013)
P_BIRTH_CTR  <- 0.014   # births at the birth center (BC1)
P_HOME       <- 0.010   # planned home births
# Share of hospital births by facility (2024 pattern; H09 closes in 2025).
HOSP_SHARE <- c(H01 = 0.16, H02 = 0.13, H03 = 0.14, H04 = 0.125, H05 = 0.08,
                H06 = 0.15, H07 = 0.11, H08 = 0.055, H09 = 0.05)
# True SMM risk per 10,000 deliveries. These are made-up teaching values, not
# estimates. The game's rate is per 10,000 hospital births (published SMM
# rates are usually per 10,000 delivery hospitalizations), and with about 48
# flagged deliveries a year, a year's rate has a wide interval (roughly 60 to
# 108 per 10,000 at 95%), so small year-to-year gaps mean nothing.
# The Level IV centers (H02, H07) care
# for the highest-risk pregnancies, which is why losing them from the link
# drags the rate down so far.
SMM_RISK <- c(H01 = 70, H02 = 120, H03 = 70, H04 = 70, H05 = 78,
              H06 = 70, H07 = 120, H08 = 78, H09 = 70)
P_NO_STAY    <- 0.015   # births whose AHDS stay was never submitted
P_BACKLOG    <- 0.025   # extra unsubmitted stays at migrated hospitals, 2025
P_TYPO       <- 0.015   # AHDS MRNs with a one-digit keying error
P_ANTEPARTUM <- 0.080   # migrated mothers who also had an antepartum stay
P_ANTE_SMM   <- 0.030   # antepartum stays carrying an SMM flag

# MIGRATED, GO_LIVE and H09_CLOSE come from checks.R, so the generator and
# the checks always agree on the story's facts.
SHOWCASE_NUM <- 1234L             # the L3 showcase mother, MRN-H05-001234
SHOWCASE_DOB <- as.Date("1991-03-07")

# ---- 1. Facilities -------------------------------------------------------
# Six plain, fictional regions. H09's labor and delivery unit closes on
# 2025-03-31; its births move to H04. That closure is a red herring in L2.
facilities <- data.frame(
  facility_id = c(names(HOSP_SHARE), "BC1", "HOME"),
  facility_name = c(
    "North Coast Regional Hospital", "Atlantis University Medical Center",
    "Bay Road General Hospital", "Cedar Valley Regional Hospital",
    "Saltmarsh Community Hospital", "East Shore Medical Center",
    "Atlantis Central Hospital", "South Coast Hospital",
    "Willow Creek Community Hospital", "Tidewater Birth Center", "Home birth"),
  region = c("North Coast", "Harbor", "Harbor", "Central Valley", "East Shore",
             "East Shore", "Central Valley", "South Coast", "Upland", "Harbor", NA),
  level = c("III", "IV", "II", "III", "II", "II", "IV", "II", "I", NA, NA),
  # The hemorrhage bundle (fall 2024) is a tempting but wrong explanation:
  # none of its hospitals migrated, and they all still link.
  bundle_participant = c(TRUE, FALSE, TRUE, FALSE, FALSE, TRUE,
                         FALSE, FALSE, FALSE, FALSE, FALSE),
  ld_closed_date = c(rep(NA, 8), "2025-03-31", NA, NA)
)
REGIONS <- c("North Coast", "Harbor", "East Shore", "South Coast",
             "Central Valley", "Upland")
COUNTIES <- split(sprintf("C%02d", 1:18), rep(REGIONS, each = 3))

# ---- 2. Births (the registry) ----------------------------------------------
make_year <- function(year, n) {
  days <- seq(as.Date(sprintf("%d-01-01", year)), as.Date(sprintf("%d-12-31", year)),
              by = "day")
  setting <- sample(c("hospital", "BC1", "HOME"), n, replace = TRUE,
                    prob = c(1 - P_BIRTH_CTR - P_HOME, P_BIRTH_CTR, P_HOME))
  fac <- ifelse(setting == "hospital",
                sample(names(HOSP_SHARE), n, replace = TRUE, prob = HOSP_SHARE),
                setting)
  data.frame(year = year, birth_date = sort(sample(days, n, replace = TRUE)),
             facility_id = fac)
}
b <- rbind(make_year(2024, N_BIRTHS[["2024"]]), make_year(2025, N_BIRTHS[["2025"]]))
# Willow Creek closes: its later 2025 births happen at H04 instead.
moved <- b$facility_id == "H09" & b$birth_date > H09_CLOSE
b$facility_id[moved] <- "H04"
b$hospital <- !b$facility_id %in% OUT_OF_HOSPITAL

# Mothers' ages 18-45 at delivery, with a realistic peak in the late 20s.
ages <- 18:45
age_prob <- dnorm(ages, mean = 29.5, sd = 5.5)
b$age <- sample(ages, nrow(b), replace = TRUE, prob = age_prob)
b$dob <- b$birth_date - floor(b$age * 365.25 + sample(0:364, nrow(b), replace = TRUE))
b_lt <- as.POSIXlt(b$birth_date)
d_lt <- as.POSIXlt(b$dob)
exact_age <- b_lt$year - d_lt$year -
  (b_lt$mon < d_lt$mon | (b_lt$mon == d_lt$mon & b_lt$mday < d_lt$mday))
b$age_grp <- as.character(cut(exact_age, c(17, 24, 29, 34, 39, 45),
                              labels = c("18-24", "25-29", "30-34", "35-39", "40-45")))
b$delivery_method <- ifelse(b$hospital & runif(nrow(b)) < 0.32, "Cesarean", "Vaginal")
b$plurality <- ifelse(runif(nrow(b)) < 0.03, 2L, 1L)

# Registry MRNs are hospital MRNs. Birth-center and home-birth mothers carry
# the MRN from the hospital where they had prenatal care. One delivery per
# mother, so every MRN is unique. Numbers start at 1000 and are zero-padded
# to six digits, so every registry MRN has a leading zero to lose later.
b$mrn_fac <- ifelse(b$hospital, b$facility_id,
                    sample(names(HOSP_SHARE)[1:8], nrow(b), replace = TRUE))
b$mrn_num <- NA_integer_
used <- list()
for (f in sort(unique(b$mrn_fac))) {
  idx <- which(b$mrn_fac == f)
  nums <- sample(setdiff(1000:99999, SHOWCASE_NUM), length(idx))
  b$mrn_num[idx] <- nums
  used[[f]] <- nums
}

# Region of residence: mostly the facility's region.
fac_region <- setNames(facilities$region, facilities$facility_id)
resid_region <- unname(fac_region[b$facility_id])
elsewhere <- is.na(resid_region) | runif(nrow(b)) < 0.12
resid_region[elsewhere] <- sample(REGIONS, sum(elsewhere), replace = TRUE)
b$county <- vapply(resid_region, function(r) sample(COUNTIES[[r]], 1),
                   character(1), USE.NAMES = FALSE)

# Delivery admission is the birth day or the day before (kept inside 2024-2025).
b$admit <- b$birth_date - sample(0:1, nrow(b), replace = TRUE, prob = c(0.7, 0.3))
b$admit <- pmax(b$admit, as.Date("2024-01-01"))
b$migrated <- b$facility_id %in% MIGRATED & b$admit >= GO_LIVE

# The hand-planted showcase mother (L3): a 2025 H05 delivery after go-live.
# The registry has MRN-H05-001234 and 1991-03-07; AHDS will store H05-1234
# and 03/07/1991, whose day <= 12 makes DD/MM parsing silently wrong.
sc <- which(b$facility_id == "H05" & b$migrated & b$birth_date >= as.Date("2025-03-01") &
              b$birth_date <= as.Date("2025-03-31"))[1]
used[["H05"]] <- c(setdiff(used[["H05"]], b$mrn_num[sc]), SHOWCASE_NUM)
b$mrn_num[sc] <- SHOWCASE_NUM
b$dob[sc] <- SHOWCASE_DOB
b$age[sc] <- 33L
b$age_grp[sc] <- "30-34"

# ---- 3. What AHDS knows: SMM, missing stays, typos ------------------------
# Exact counts per facility-year (and per export format) keep the rates close
# to the story's targets instead of drifting with sampling noise.
# Each record gets fixed random draws up front, and `pick()` takes the k
# lowest. Changing a rate then adds or removes records at the margin instead
# of reshuffling everything, which makes the parameters tunable.
b$u_smm  <- runif(nrow(b))
b$u_miss <- runif(nrow(b))
b$u_typo <- runif(nrow(b))
b$u_ante <- runif(nrow(b))
pick <- function(idx, k, u) idx[order(u[idx])][seq_len(min(max(k, 0), length(idx)))]
# True SMM: each facility-year gets its expected count of flagged deliveries.
# Largest-remainder rounding keeps each year's total equal to its expectation.
b$smm <- 0L
for (yr in c(2024, 2025)) {
  idx <- which(b$hospital & b$year == yr)
  n_fac <- table(factor(b$facility_id[idx], levels = names(SMM_RISK)))
  expected <- n_fac * SMM_RISK / 1e4
  k <- floor(expected)
  extra <- round(sum(expected)) - sum(k)
  top <- order(expected - k, decreasing = TRUE)[seq_len(extra)]
  k[top] <- k[top] + 1
  for (f in names(SMM_RISK)) {
    pool <- setdiff(idx[b$facility_id[idx] == f], sc)  # showcase: no SMM
    b$smm[pick(pool, k[[f]], b$u_smm)] <- 1L
  }
}
b$no_stay <- FALSE
b$typo <- FALSE
groups <- split(which(b$hospital), paste(b$facility_id, b$year, b$migrated)[b$hospital])
for (g in names(groups)) {
  idx <- groups[[g]]
  pool <- setdiff(idx, sc)   # the showcase mother always links cleanly
  # Some stays never reach AHDS (late or missing submissions). In 2025 the
  # migrated hospitals also left a cutover backlog, which is why even the
  # repaired 2025 match rate sits a point below 2024.
  p_missing <- P_NO_STAY + if (b$migrated[idx[1]]) P_BACKLOG else 0
  missing <- pick(pool, round(length(idx) * p_missing), b$u_miss)
  b$no_stay[missing] <- TRUE
  b$typo[pick(setdiff(pool, missing), round(length(idx) * P_TYPO), b$u_typo)] <- TRUE
}

# A keying error changes one digit of the MRN number to a number no other
# mother at that hospital has. No repair can recover these.
typo_number <- function(n, taken) {
  repeat {
    d <- strsplit(as.character(n), "")[[1]]
    pos <- sample.int(length(d), 1)
    choices <- setdiff(if (pos == 1) 1:9 else 0:9, as.integer(d[pos]))
    d[pos] <- as.character(choices[sample.int(length(choices), 1)])
    new <- as.integer(paste(d, collapse = ""))
    if (!new %in% taken) return(new)
  }
}
b$stay_num <- b$mrn_num
for (i in which(b$typo)) {
  b$stay_num[i] <- typo_number(b$mrn_num[i], used[[b$mrn_fac[i]]])
  used[[b$mrn_fac[i]]] <- c(used[[b$mrn_fac[i]]], b$stay_num[i])
}

# ---- 4. Delivery stays ---------------------------------------------------
# Legacy AHDS (all of 2024, non-migrated hospitals, and the migrated
# hospitals' first five days of 2025): full MRN and ISO DOB.
# New platform: "H05-1234" and MM/DD/YYYY.
fmt_mrn <- function(fac, num, new) ifelse(new, sprintf("%s-%d", fac, num),
                                          sprintf("MRN-%s-%06d", fac, num))
fmt_dob <- function(d, new) ifelse(new, format(d, "%m/%d/%Y"), format(d, "%Y-%m-%d"))
d <- b[b$hospital & !b$no_stay, ]
los <- ifelse(d$delivery_method == "Cesarean", sample(2:5, nrow(d), TRUE),
              sample(1:3, nrow(d), TRUE))
deliveries <- data.frame(
  facility_id = d$facility_id,
  mrn = fmt_mrn(d$facility_id, d$stay_num, d$migrated),
  mother_dob = fmt_dob(d$dob, d$migrated),
  admit = d$admit, discharge = d$birth_date + los,
  stay_type = "delivery", smm_flag = d$smm, typo = d$typo
)

# ---- 5. Antepartum stays (new platform only) -------------------------------
# The new platform exports every inpatient stay, so some migrated mothers
# now appear twice in AHDS. Unfiltered, they break the one-to-one join and
# shift the SMM rate.
ante_pool <- which(d$migrated & !d$typo & d$mrn_num != SHOWCASE_NUM &
                     d$birth_date >= GO_LIVE + 60)
ante <- d[pick(ante_pool, round(sum(d$migrated) * P_ANTEPARTUM), d$u_ante), ]
ante_admit <- ante$birth_date - sample(10:56, nrow(ante), TRUE)
ante_flag <- integer(nrow(ante))
ante_flag[pick(seq_len(nrow(ante)), round(nrow(ante) * P_ANTE_SMM), ante$u_typo)] <- 1L
antepartum <- data.frame(
  facility_id = ante$facility_id,
  mrn = fmt_mrn(ante$facility_id, ante$stay_num, rep(TRUE, nrow(ante))),
  mother_dob = fmt_dob(ante$dob, rep(TRUE, nrow(ante))),
  admit = ante_admit, discharge = ante_admit + sample(1:4, nrow(ante), TRUE),
  stay_type = "antepartum", smm_flag = ante_flag, typo = FALSE
)

stays <- rbind(deliveries, antepartum)
stays <- stays[order(stays$admit, stays$facility_id, stays$mrn), ]
stay_yr <- format(stays$admit, "%y")
stays$stay_id <- sprintf("ST%s-%07d", stay_yr, ave(seq_along(stay_yr), stay_yr, FUN = seq_along))

# ---- 6. Write the tables -------------------------------------------------
b$birth_id <- sprintf("AB%s-%06d", format(b$birth_date, "%y"),
                      ave(b$year, b$year, FUN = seq_along))
births_out <- data.frame(
  birth_id = b$birth_id, birth_date = format(b$birth_date, "%Y-%m-%d"),
  facility_id = b$facility_id,
  mother_mrn = sprintf("MRN-%s-%06d", b$mrn_fac, b$mrn_num),
  mother_dob = format(b$dob, "%Y-%m-%d"), county = b$county,
  age_grp = b$age_grp, delivery_method = b$delivery_method, plurality = b$plurality
)
stays_out <- data.frame(
  stay_id = stays$stay_id, facility_id = stays$facility_id, mrn = stays$mrn,
  mother_dob = stays$mother_dob, admit_date = format(stays$admit, "%Y-%m-%d"),
  discharge_date = format(stays$discharge, "%Y-%m-%d"),
  stay_type = stays$stay_type, smm_flag = as.integer(stays$smm_flag)
)
migration_log <- data.frame(
  facility_id = names(HOSP_SHARE),
  phase = ifelse(names(HOSP_SHARE) %in% MIGRATED, "Phase 1", "Phase 2"),
  go_live_date = ifelse(names(HOSP_SHARE) %in% MIGRATED, "2025-01-06", NA),
  status = ifelse(names(HOSP_SHARE) %in% MIGRATED, "Live", "Planned 2026")
)

dir.create("data/evidence", recursive = TRUE, showWarnings = FALSE)
write.csv(births_out, "data/births.csv", row.names = FALSE)
write.csv(stays_out, "data/discharges.csv", row.names = FALSE)
write.csv(facilities, "data/facilities.csv", row.names = FALSE)
write.csv(migration_log, "data/ahds_migration_log.csv", row.names = FALSE)

# ---- 7. Evidence files -----------------------------------------------------
# The vendor memo (L3/L4): every format change is documented, just not
# where the linkage team would see it.
writeLines(c(
  "AHDS PLATFORM UPDATE: RELEASE NOTES FOR PARTICIPATING HOSPITALS",
  "From: AHDS new-platform implementation team",
  "Applies to: Phase 1 hospitals (see ahds_migration_log.csv)",
  "Effective: admissions on or after 2025-01-06",
  "",
  "Thank you for your patience during the move to the new AHDS platform.",
  "Please note these changes to the discharge export:",
  "",
  "1. Date of birth is now exported as MM/DD/YYYY: month, then day, then the",
  "   four-digit year, separated by slashes (for example, 03/07/1991).",
  "2. Medical record numbers are simplified: the \"MRN-\" prefix and leading",
  "   zeros are removed (for example, H05-1234).",
  "3. All inpatient stays are now exported, not only delivery stays. Use the",
  "   stay_type field to tell them apart.",
  "",
  "Some stays from the cutover period are still being submitted; this",
  "backlog is expected to clear over the coming months.",
  "",
  "Phase 2 hospitals keep the current export until their 2026 go-live.",
  "Questions can go to the implementation team through the usual help desk."
), "data/evidence/vendor_change_notes.txt")

# The former analyst's script (L1). It was correct when written in 2024;
# its only flaw is trusting the match rate without checking it.
writeLines(c(
  "# SMM per 10,000 hospital births, by year",
  "# Links the Atlantis Birth Registry to AHDS discharges.",
  "# Written by the former analyst. Thanks for picking this up!",
  "library(dplyr)",
  "",
  "births <- read.csv(\"data/births.csv\")",
  "stays  <- read.csv(\"data/discharges.csv\")",
  "",
  "# Birth center and home births have no hospital stay, so leave them out.",
  "linked <- births |>",
  "  filter(!facility_id %in% c(\"BC1\", \"HOME\")) |>",
  "  mutate(year = as.integer(substr(birth_date, 1, 4))) |>",
  "  left_join(stays, by = c(\"facility_id\", \"mother_mrn\" = \"mrn\", \"mother_dob\"))",
  "",
  "# match rate always ~97%, skip check :)",
  "linked |>",
  "  group_by(year) |>",
  "  summarise(smm_per_10k = sum(smm_flag, na.rm = TRUE) / n() * 10000)"
), "data/evidence/sarah_linkage.R")

# ---- 8. Check the files exactly as learners will read them ----------------
births_csv <- read.csv("data/births.csv")
stays_csv  <- read.csv("data/discharges.csv")
fac_csv    <- read.csv("data/facilities.csv")
typo_ids   <- stays$stay_id[stays$typo]
result <- run_checks(births_csv, stays_csv, fac_csv, typo_stay_ids = typo_ids)

# The evidence script must reproduce the naive numbers.
sarah_env <- new.env()
sarah_out <- source("data/evidence/sarah_linkage.R", local = sarah_env)$value
stopifnot(
  "evidence: sarah_linkage.R reproduces link_naive()" =
    isTRUE(all.equal(sarah_out$smm_per_10k,
                     c(result$summary$naive_smm_2024, result$summary$naive_smm_2025)))
)

jsonlite::write_json(result, "data-raw/answers.local.json",
                     auto_unbox = TRUE, pretty = TRUE, digits = NA)

# ---- 9. Summary ----------------------------------------------------------
s <- result$summary
targets <- c(
  naive_match_2024 = "~97 (96-98)", naive_match_2025 = "L1 ~61 (58-64)",
  naive_smm_2024 = "~82 (78-86)", naive_smm_2025 = "~43 (40-46)",
  l3_mmdd_count_2025 = "L3 ~2,400", repaired_match_2024 = "",
  repaired_match_2025 = "L4 ~96 (95-97)", corrected_smm_2024 = "",
  corrected_smm_2025 = "L5 ~80 (76-84)", unfiltered_smm_2025 = "trap, >= 3 from L5",
  ddmm_match_2025 = "trap, >= 10 below L4", ddmm_smm_2025 = "trap, != L5",
  unmatched_2025 = "L1 wrong value", duplicate_mothers = ">= 50",
  matched_delivery_smm_2024 = "", matched_delivery_smm_2025 = "< 10 from 2024")
summary_tbl <- data.frame(
  metric = names(s), value = round(unlist(s), 2), rounded = round(unlist(s)),
  target = unname(targets[names(s)]), row.names = NULL
)
cat("\nAll checks passed.\n")
cat(sprintf("Births: 2024 = %d, 2025 = %d; discharge rows = %d\n\n",
            sum(substr(births_csv$birth_date, 1, 4) == "2024"),
            sum(substr(births_csv$birth_date, 1, 4) == "2025"), nrow(stays_csv)))
print(summary_tbl, right = FALSE)
cat("\nAnswers:", paste0("L", names(result$levels), "=",
                         vapply(result$levels, `[[`, "", "answer"), collapse = "  "), "\n")
