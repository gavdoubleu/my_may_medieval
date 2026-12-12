"""Build data/households/household_comp_lay_subsidies.csv: household counts per geo_unit.

Provenance: the rule is the one in
~/Documents/Black_Death/Households_By_Area/Household_Builder_super_simple.ipynb,
which produced the TEMP-keyed household_comp_simple.csv (it reproduces all 19,710
TEMP rows exactly from data/population): kids 0-17, adults 18+,
round(kids / 5) families and round((adults - 2 * families) / 3) adult households.

Here it is applied to the Lay Subsidy demography (data/population_lay_subsidies),
so every S and R geo_unit gets a row, with changes:
- Adult = 21+ (as MAY's Adults and the Demography glossary); Dependants 0-20.
- 2 Adults per adult household, giving a mean household size near 4.7.
- Counts round up, so every populated settlement gets at least one household;
  an odd Adult gets a household of their own (demoted to "Single Adult").

    Adults with children = ceil(dependants / 5)
    Adults only          = ceil(max(0, adults - 2 * Adults with children) / 2)

R units have empty demography, so they get zero households; their religious
are added later.
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIRECTORY = Path(__file__).parent / "data"
DEMOGRAPHY_DIRECTORY = DATA_DIRECTORY / "population_lay_subsidies"
HIERARCHY_PATH = DATA_DIRECTORY / "geography_lay_subsidies" / "hierarchy.csv"
OUTPUT_PATH = DATA_DIRECTORY / "households" / "household_comp_lay_subsidies.csv"

ADULT_AGE = 21
DEPENDANTS_PER_FAMILY = 5
ADULTS_PER_FAMILY = 2
ADULTS_PER_ADULT_HOUSEHOLD = 2


def build_household_composition(demography_male: pd.DataFrame, demography_female: pd.DataFrame) -> pd.DataFrame:
    """Return household counts per geo_unit from age-by-sex demography indexed by geo_unit."""
    people_by_age = demography_male.add(demography_female, fill_value=0)
    age_columns = [column for column in people_by_age.columns if str(column).isdigit()]
    dependant_columns = [column for column in age_columns if int(column) < ADULT_AGE]
    adult_columns = [column for column in age_columns if int(column) >= ADULT_AGE]
    dependants = people_by_age[dependant_columns].sum(axis=1)
    adults = people_by_age[adult_columns].sum(axis=1)

    adults_with_children = np.ceil(dependants / DEPENDANTS_PER_FAMILY)
    spare_adults = (adults - ADULTS_PER_FAMILY * adults_with_children).clip(lower=0)
    adults_only = np.ceil(spare_adults / ADULTS_PER_ADULT_HOUSEHOLD)
    composition = pd.DataFrame(
        {"Adults with children": adults_with_children, "Adults only": adults_only}
    ).astype(int)
    composition.index.name = "geo_unit"

    populated_without_households = composition.index[(dependants + adults > 0) & (composition.sum(axis=1) == 0)]
    if len(populated_without_households):
        raise ValueError(f"Populated geo_units without households: {list(populated_without_households[:10])}")
    return composition


def main():
    demography_male = pd.read_csv(DEMOGRAPHY_DIRECTORY / "demography_male.csv", index_col="geo_unit")
    demography_female = pd.read_csv(DEMOGRAPHY_DIRECTORY / "demography_female.csv", index_col="geo_unit")
    composition = build_household_composition(demography_male, demography_female)
    known_geo_units = set(pd.read_csv(HIERARCHY_PATH)["MBD_Temp_ID"])
    missing_geo_units = sorted(known_geo_units - set(composition.index))
    if missing_geo_units:
        raise ValueError(f"Hierarchy geo_units without demography: {missing_geo_units[:10]}")
    composition.to_csv(OUTPUT_PATH)
    print(f"Wrote {len(composition)} rows, {composition.to_numpy().sum()} households to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
