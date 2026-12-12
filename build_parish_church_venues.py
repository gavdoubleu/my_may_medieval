"""Build data/venues/churches.csv: one Parish church venue per Parish.

Source: data/parish_churches/parish_churches.csv (copied from
~/Documents/Black_Death/Churches/output). Each venue is hosted by the geo_unit
of its church settlement, S{church_settlement_id:06d}.
"""

from pathlib import Path

import pandas as pd

DATA_DIRECTORY = Path(__file__).parent / "data"
PARISH_CHURCHES_PATH = DATA_DIRECTORY / "parish_churches" / "parish_churches.csv"
HIERARCHY_PATH = DATA_DIRECTORY / "geography_lay_subsidies" / "hierarchy.csv"
OUTPUT_PATH = DATA_DIRECTORY / "venues" / "churches.csv"


def build_parish_church_venues(parish_churches: pd.DataFrame) -> pd.DataFrame:
    """Return one venue row per Parish, keyed by its church settlement geo_unit."""
    return pd.DataFrame(
        {
            "geo_unit": parish_churches["church_settlement_id"]
            .astype(int)
            .map(lambda settlement_id: f"S{settlement_id:06d}"),
            "name": parish_churches["parish_name"],
            "latitude": parish_churches["church_latitude"],
            "longitude": parish_churches["church_longitude"],
            "parish_id": parish_churches["parish_id"],
        }
    )


def main():
    parish_churches = pd.read_csv(PARISH_CHURCHES_PATH)
    venues = build_parish_church_venues(parish_churches)
    known_geo_units = set(pd.read_csv(HIERARCHY_PATH)["MBD_Temp_ID"])
    missing_geo_units = sorted(set(venues["geo_unit"]) - known_geo_units)
    if missing_geo_units:
        raise ValueError(f"Church settlements missing from hierarchy: {missing_geo_units}")
    venues.to_csv(OUTPUT_PATH, index=False)
    print(f"Wrote {len(venues)} parish church venues to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
