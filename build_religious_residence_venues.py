"""Place religious houses in or beside Lay Subsidy settlements.

Source: ~/Documents/Black_Death/Churches/output/religious_residences.csv
(TEMP-keyed). Each house is matched to its nearest settlement. Within
IN_SETTLEMENT_THRESHOLD_KM it sits in that settlement's geo_unit. Beyond it the
house gets its own minted geo_unit R{n:06d} (houses sharing coordinates share
one), with County and parish_id taken from the nearest settlement. Houses with
no residents in 1348 (mostly later foundations) are dropped before placement.

Writes:
- data/venues/religious_residences.csv (geo_unit = S… or R…)
- R… rows appended to geography_lay_subsidies/{hierarchy,coord_mbd_temp_id}.csv
  (existing R… rows replaced, so reruns are idempotent)
- data/parish_churches/minted_geo_unit_parishes.csv: R… geo_unit → parish_id
- all-zero R… rows in population_lay_subsidies/demography_{male,female}.csv
  (MAY requires a demography row per loaded geo_unit; the religious are added
  later by religious_residents.py)
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

IN_SETTLEMENT_THRESHOLD_KM = 1.0
EARTH_RADIUS_KM = 6371.0
MINTED_PREFIX = "R"

DATA_DIRECTORY = Path(__file__).parent / "data"
SOURCE_PATH = (
    Path.home() / "Documents" / "Black_Death" / "Churches" / "output" / "religious_residences.csv"
)
GEOGRAPHY_DIRECTORY = DATA_DIRECTORY / "geography_lay_subsidies"
HIERARCHY_PATH = GEOGRAPHY_DIRECTORY / "hierarchy.csv"
COORDINATES_PATH = GEOGRAPHY_DIRECTORY / "coord_mbd_temp_id.csv"
SETTLEMENT_PARISHES_PATH = DATA_DIRECTORY / "parish_churches" / "settlement_parish_churches.csv"
VENUES_OUTPUT_PATH = DATA_DIRECTORY / "venues" / "religious_residences.csv"
MINTED_PARISHES_OUTPUT_PATH = DATA_DIRECTORY / "parish_churches" / "minted_geo_unit_parishes.csv"
DEMOGRAPHY_PATHS = [
    DATA_DIRECTORY / "population_lay_subsidies" / f"demography_{sex}.csv" for sex in ("male", "female")
]


def settlement_geo_unit(settlement_id: int) -> str:
    return f"S{int(settlement_id):06d}"


def drop_unoccupied_houses(houses: pd.DataFrame) -> pd.DataFrame:
    """Drop houses with no residents (not standing in 1348)."""
    occupied = (houses["male_residents"].fillna(0) + houses["female_residents"].fillna(0)) > 0
    return houses[occupied].reset_index(drop=True)


def nearest_settlements(houses: pd.DataFrame, settlements: pd.DataFrame) -> pd.DataFrame:
    """Return nearest settlement geo_unit and distance (km) for each house."""
    tree = BallTree(np.radians(settlements[["latitude", "longitude"]].to_numpy()), metric="haversine")
    distances, indices = tree.query(np.radians(houses[["latitude", "longitude"]].to_numpy()), k=1)
    return pd.DataFrame(
        {
            "nearest_geo_unit": settlements["MBD_Temp_ID"].to_numpy()[indices[:, 0]],
            "distance_km": distances[:, 0] * EARTH_RADIUS_KM,
        },
        index=houses.index,
    )


def place_religious_houses(
    houses: pd.DataFrame,
    settlements: pd.DataFrame,
    hierarchy: pd.DataFrame,
    settlement_parishes: pd.DataFrame,
    threshold_km: float = IN_SETTLEMENT_THRESHOLD_KM,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (venues, minted hierarchy rows, minted coordinate rows, minted parish rows)."""
    nearest = nearest_settlements(houses, settlements)
    is_beside = nearest["distance_km"] > threshold_km

    beside_coordinates = houses.loc[is_beside, ["latitude", "longitude"]]
    unique_coordinates = beside_coordinates.drop_duplicates()
    minted_ids = {
        (row.latitude, row.longitude): f"{MINTED_PREFIX}{number:06d}"
        for number, row in enumerate(unique_coordinates.itertuples(index=False), start=1)
    }

    geo_units = nearest["nearest_geo_unit"].copy()
    geo_units[is_beside] = [
        minted_ids[(row.latitude, row.longitude)] for row in beside_coordinates.itertuples(index=False)
    ]

    venues = pd.DataFrame(
        {
            "geo_unit": geo_units,
            "name": houses["name"],
            "monastic_order": houses["monastic order"],
            "male_residents": houses["male_residents"],
            "female_residents": houses["female_residents"],
            "latitude": houses["latitude"],
            "longitude": houses["longitude"],
        }
    )

    minted = pd.DataFrame(
        {
            "geo_unit": geo_units[is_beside],
            "nearest_geo_unit": nearest.loc[is_beside, "nearest_geo_unit"],
            "latitude": houses.loc[is_beside, "latitude"],
            "longitude": houses.loc[is_beside, "longitude"],
        }
    ).drop_duplicates("geo_unit")

    county_by_geo_unit = hierarchy.set_index("MBD_Temp_ID")["County"]
    country_by_geo_unit = hierarchy.set_index("MBD_Temp_ID")["Country"]
    minted_hierarchy = pd.DataFrame(
        {
            "MBD_Temp_ID": minted["geo_unit"],
            "County": minted["nearest_geo_unit"].map(county_by_geo_unit),
            "Country": minted["nearest_geo_unit"].map(country_by_geo_unit),
        }
    )
    minted_coordinates = minted.rename(columns={"geo_unit": "MBD_Temp_ID"})[
        ["MBD_Temp_ID", "latitude", "longitude"]
    ]

    parish_by_geo_unit = settlement_parishes.assign(
        geo_unit=settlement_parishes["settlement_id"].map(settlement_geo_unit)
    ).set_index("geo_unit")["parish_id"]
    minted_parishes = pd.DataFrame(
        {
            "geo_unit": minted["geo_unit"],
            "parish_id": minted["nearest_geo_unit"].map(parish_by_geo_unit),
            "nearest_geo_unit": minted["nearest_geo_unit"],
        }
    )

    for frame in (minted_hierarchy, minted_coordinates, minted_parishes):
        frame.reset_index(drop=True, inplace=True)
    return venues.reset_index(drop=True), minted_hierarchy, minted_coordinates, minted_parishes


def drop_minted_rows(frame: pd.DataFrame, id_column: str = "MBD_Temp_ID") -> pd.DataFrame:
    return frame[~frame[id_column].str.startswith(MINTED_PREFIX)]


def with_empty_demography_rows(demography: pd.DataFrame, minted_geo_units) -> pd.DataFrame:
    """Replace any R… rows with all-zero rows for the given minted geo_units."""
    lay_demography = drop_minted_rows(demography, "geo_unit")
    empty_rows = pd.DataFrame(0, index=range(len(minted_geo_units)), columns=lay_demography.columns)
    empty_rows["geo_unit"] = list(minted_geo_units)
    return pd.concat([lay_demography, empty_rows], ignore_index=True)


def main():
    source_houses = pd.read_csv(SOURCE_PATH)
    houses = drop_unoccupied_houses(source_houses)
    hierarchy = drop_minted_rows(pd.read_csv(HIERARCHY_PATH))
    coordinates = drop_minted_rows(pd.read_csv(COORDINATES_PATH))
    settlement_parishes = pd.read_csv(SETTLEMENT_PARISHES_PATH)

    venues, minted_hierarchy, minted_coordinates, minted_parishes = place_religious_houses(
        houses, coordinates, hierarchy, settlement_parishes
    )
    if minted_hierarchy["County"].isna().any() or minted_parishes["parish_id"].isna().any():
        raise ValueError("Minted geo_unit lacks a County or parish_id")

    venues.to_csv(VENUES_OUTPUT_PATH, index=False)
    pd.concat([hierarchy, minted_hierarchy]).to_csv(HIERARCHY_PATH, index=False)
    pd.concat([coordinates, minted_coordinates]).to_csv(COORDINATES_PATH, index=False)
    minted_parishes.to_csv(MINTED_PARISHES_OUTPUT_PATH, index=False)
    for demography_path in DEMOGRAPHY_PATHS:
        demography = pd.read_csv(demography_path)
        with_empty_demography_rows(demography, minted_hierarchy["MBD_Temp_ID"]).to_csv(
            demography_path, index=False
        )

    in_settlement = venues["geo_unit"].str.startswith("S")
    print(f"Dropped {len(source_houses) - len(houses)} houses with no residents")
    print(
        f"{len(venues)} houses: {in_settlement.sum()} in settlements, "
        f"{(~in_settlement).sum()} beside ({len(minted_hierarchy)} minted geo_units)"
    )


if __name__ == "__main__":
    main()
