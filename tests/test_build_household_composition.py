import pandas as pd

from build_household_composition import build_household_composition

AGES = [str(age) for age in range(100)]


def make_demography(rows):
    """rows: {geo_unit: {age: count}} -> age-by-geo_unit frame."""
    frame = pd.DataFrame(0, index=list(rows), columns=AGES)
    for geo_unit, counts in rows.items():
        for age, count in counts.items():
            frame.loc[geo_unit, str(age)] = count
    frame.index.name = "geo_unit"
    return frame


def test_dependants_and_adults_split_into_families_and_adult_households():
    male = make_demography({"S000001": {5: 6, 30: 10}})
    female = make_demography({"S000001": {5: 4, 30: 10}})
    composition = build_household_composition(male, female)
    # 10 dependants -> 2 families; (20 adults - 4) / 2 -> 8 adult households
    assert composition.loc["S000001"].to_dict() == {"Adults with children": 2, "Adults only": 8}


def test_age_20_is_a_dependant_and_21_an_adult():
    male = make_demography({"S000001": {20: 5, 21: 2}})
    female = make_demography({"S000001": {}})
    composition = build_household_composition(male, female)
    assert composition.loc["S000001"].to_dict() == {"Adults with children": 1, "Adults only": 0}


def test_counts_round_up():
    male = make_demography({"S000001": {5: 6, 30: 7}})
    female = make_demography({"S000001": {}})
    composition = build_household_composition(male, female)
    # 6 dependants -> 2 families; 3 spare adults -> 2 adult households, one a single adult
    assert composition.loc["S000001"].to_dict() == {"Adults with children": 2, "Adults only": 2}


def test_lone_adult_gets_a_household():
    male = make_demography({"S000001": {40: 1}})
    female = make_demography({"S000001": {}})
    composition = build_household_composition(male, female)
    assert composition.loc["S000001"].to_dict() == {"Adults with children": 0, "Adults only": 1}


def test_child_heavy_unit_clips_adults_only_at_zero():
    male = make_demography({"S000001": {5: 23, 30: 8}})
    female = make_demography({"S000001": {}})
    composition = build_household_composition(male, female)
    assert composition.loc["S000001", "Adults only"] == 0


def test_empty_religious_unit_gets_zero_households():
    male = make_demography({"R000001": {}})
    female = make_demography({"R000001": {}})
    composition = build_household_composition(male, female)
    assert composition.loc["R000001"].to_dict() == {"Adults with children": 0, "Adults only": 0}
