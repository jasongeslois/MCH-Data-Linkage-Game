# Tests for the author-side linkage helpers in data-raw/linkage_helpers.R.
# Run from the project root: Rscript -e 'testthat::test_dir("tests/testthat")'

# test_dir() runs files from tests/testthat, so try both locations.
helpers <- c("data-raw/linkage_helpers.R", "../../data-raw/linkage_helpers.R")
source(helpers[file.exists(helpers)][1])

# Three hospital births plus one birth-center birth (always dropped).
births_fixture <- data.frame(
  birth_id    = c("AB25-000001", "AB25-000002", "AB25-000003", "AB25-000004"),
  birth_date  = c("2025-02-01", "2025-02-02", "2025-02-03", "2025-02-04"),
  facility_id = c("H01", "H05", "H01", "BC1"),
  mother_mrn  = c("MRN-H01-004321", "MRN-H05-001234", "MRN-H01-012345",
                  "MRN-H03-005555"),
  mother_dob  = c("1990-05-20", "1991-03-07", "1988-11-30", "1993-01-15")
)

# One delivery stay per hospital birth; the H05 stay is in the migrated format.
stays_fixture <- data.frame(
  stay_id        = c("ST25-0000001", "ST25-0000002", "ST25-0000003"),
  facility_id    = c("H01", "H05", "H01"),
  mrn            = c("MRN-H01-004321", "H05-1234", "MRN-H01-012345"),
  mother_dob     = c("1990-05-20", "03/07/1991", "1988-11-30"),
  admit_date     = c("2025-02-01", "2025-02-02", "2025-02-03"),
  discharge_date = c("2025-02-03", "2025-02-04", "2025-02-05"),
  stay_type      = c("delivery", "delivery", "delivery"),
  smm_flag       = c(0L, 1L, 0L)
)

# The migrated mother also had an earlier antepartum stay.
antepartum_stay <- data.frame(
  stay_id = "ST25-0000004", facility_id = "H05", mrn = "H05-1234",
  mother_dob = "03/07/1991", admit_date = "2025-01-20",
  discharge_date = "2025-01-22", stay_type = "antepartum", smm_flag = 0L
)

test_that("repair_mrn rebuilds the full registry MRN", {
  expect_equal(
    repair_mrn(c("H05-1234", "MRN-H05-001234", "H12-7")),
    c("MRN-H05-001234", "MRN-H05-001234", "MRN-H12-000007")
  )
})

test_that("repair_dob reads ISO and MM/DD/YYYY, and refuses to guess", {
  expect_equal(
    repair_dob(c("1991-03-07", "03/07/1991", "13/07/1991")),
    as.Date(c("1991-03-07", "1991-03-07", NA))
  )
})

test_that("the naive join misses the migrated stay and the repaired join finds it", {
  naive <- link_naive(births_fixture, stays_fixture)
  repaired <- link_repaired(births_fixture, stays_fixture)
  expect_equal(nrow(naive), 3)
  expect_equal(match_rate(naive)$match, 2 / 3)
  expect_equal(match_rate(repaired)$match, 1)
  expect_equal(match_rate(naive)$year, 2025L)
})

test_that("smm_rate counts flags per 10,000 rows", {
  repaired <- link_repaired(births_fixture, stays_fixture)
  expect_equal(smm_rate(repaired)$smm, 1 / 3 * 10000)
  expect_equal(smm_rate(link_naive(births_fixture, stays_fixture))$smm, 0)
})

test_that("unfiltered repaired join keeps the antepartum stay as an extra row", {
  stays <- rbind(stays_fixture, antepartum_stay)
  expect_equal(nrow(link_repaired(births_fixture, stays, delivery_only = FALSE)), 4)
  expect_equal(nrow(link_repaired(births_fixture, stays, delivery_only = TRUE)), 3)
})

test_that("the delivery-only join errors only on a duplicate delivery", {
  expect_no_error(link_repaired(births_fixture, stays_fixture))
  duplicate <- stays_fixture[2, ]
  duplicate$stay_id <- "ST25-0000005"
  expect_error(link_repaired(births_fixture, rbind(stays_fixture, duplicate)))
})

test_that("the DD/MM format loses the migrated stay", {
  dd_mm <- link_repaired(births_fixture, stays_fixture, dob_format = "%d/%m/%Y")
  expect_equal(match_rate(dd_mm)$match, 2 / 3)
})
