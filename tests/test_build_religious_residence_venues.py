import pandas as pd

from build_religious_residence_venues import drop_unoccupied_houses, place_religious_houses, with_empty_demography_rows

SETTLEMENTS = pd.DataFrame(
    {"MBD_Temp_ID": ["S000001", "S000002"], "latitude": [52.0, 53.0], "longitude": [-1.0, -1.0]}
)
HIERARCHY = pd.DataFrame(
    {"MBD_Temp_ID": ["S000001", "S000002"], "County": ["A", "B"], "Country": ["England"] * 2}
)
SETTLEMENT_PARISHES = pd.DataFrame({"settlement_id": [1, 2], "parish_id": ["PAR1", "PAR2"]})


def make_houses(coordinates):
    return pd.DataFrame(
        {
            "geo_unit": ["TEMP"] * len(coordinates),
            "name": [f"house{index}" for index in range(len(coordinates))],
            "monastic order": ["Benedictine"] * len(coordinates),
            "male_residents": [10.0] * len(coordinates),
            "female_residents": [0.0] * len(coordinates),
            "latitude": [latitude for latitude, _ in coordinates],
            "longitude": [longitude for _, longitude in coordinates],
        }
    )


def test_house_within_threshold_sits_in_nearest_settlement():
    houses = make_houses([(52.001, -1.0)])  # ~0.1 km
    venues, minted_hierarchy, _, _ = place_religious_houses(houses, SETTLEMENTS, HIERARCHY, SETTLEMENT_PARISHES)
    assert venues["geo_unit"].tolist() == ["S000001"]
    assert minted_hierarchy.empty


def test_house_beyond_threshold_gets_minted_geo_unit_with_nearest_county_and_parish():
    houses = make_houses([(52.95, -1.0)])  # ~5.6 km from S000002
    venues, minted_hierarchy, minted_coordinates, minted_parishes = place_religious_houses(
        houses, SETTLEMENTS, HIERARCHY, SETTLEMENT_PARISHES
    )
    assert venues["geo_unit"].tolist() == ["R000001"]
    assert minted_hierarchy.to_dict("records") == [
        {"MBD_Temp_ID": "R000001", "County": "B", "Country": "England"}
    ]
    assert minted_coordinates["MBD_Temp_ID"].tolist() == ["R000001"]
    assert minted_parishes[["geo_unit", "parish_id"]].to_dict("records") == [
        {"geo_unit": "R000001", "parish_id": "PAR2"}
    ]


def test_coincident_far_houses_share_one_minted_geo_unit():
    houses = make_houses([(52.5, -1.0), (52.5, -1.0), (52.05, -1.0)])
    venues, minted_hierarchy, _, _ = place_religious_houses(houses, SETTLEMENTS, HIERARCHY, SETTLEMENT_PARISHES)
    assert venues["geo_unit"].tolist() == ["R000001", "R000001", "R000002"]
    assert len(minted_hierarchy) == 2


def test_unoccupied_houses_are_dropped():
    houses = make_houses([(52.0, -1.0), (53.0, -1.0), (52.5, -1.0)])
    houses.loc[1, "male_residents"] = 0.0
    houses.loc[2, ["male_residents", "female_residents"]] = [0.0, 4.0]
    kept = drop_unoccupied_houses(houses)
    assert kept["name"].tolist() == ["house0", "house2"]


def test_minted_geo_units_get_all_zero_demography_rows_replacing_old_ones():
    demography = pd.DataFrame({"geo_unit": ["S000001", "R000009"], "0": [3, 1], "1": [2, 1]})
    result = with_empty_demography_rows(demography, ["R000001"])
    assert result["geo_unit"].tolist() == ["S000001", "R000001"]
    assert result.loc[1, ["0", "1"]].tolist() == [0, 0]
