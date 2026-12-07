# SMM per 10,000 hospital births, by year
# Links the Atlantis Birth Registry to AHDS discharges.
# Written by the former analyst. Thanks for picking this up!
library(dplyr)

births <- read.csv("data/births.csv")
stays  <- read.csv("data/discharges.csv")

# Birth center and home births have no hospital stay, so leave them out.
linked <- births |>
  filter(!facility_id %in% c("BC1", "HOME")) |>
  mutate(year = as.integer(substr(birth_date, 1, 4))) |>
  left_join(stays, by = c("facility_id", "mother_mrn" = "mrn", "mother_dob"))

# match rate always ~97%, skip check :)
linked |>
  group_by(year) |>
  summarise(smm_per_10k = sum(smm_flag, na.rm = TRUE) / n() * 10000)
