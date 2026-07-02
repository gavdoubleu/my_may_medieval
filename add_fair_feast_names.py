"""Add Fair_Feast name to calendar_events.csv via nearest-geo-unit join."""

import pandas as pd
from scipy.spatial import KDTree

FAIRS_CSV = "data/markets_and_fairs/fairs_dates.csv"
GEO_CSV = "data/geography/coord_mbd_temp_id.csv"
CALENDAR_CSV = "/home/gavin/Documents/MAY2/MAY/output/Medieval/calendar_events.csv"
OUTPUT_CSV = "/home/gavin/Documents/MAY2/MAY/output/Medieval/calendar_events_named.csv"

geo_units = pd.read_csv(GEO_CSV).reset_index().rename(columns={"index": "geo_unit_id"})
tree = KDTree(geo_units[["longitude", "latitude"]].values)

fairs = pd.read_csv(FAIRS_CSV).dropna(subset=["Fair_Feast_Date_Computed"])

_, nearest_indices = tree.query(fairs[["Longitude", "Latitude"]].values)
fairs = fairs.copy()
fairs["hosting_geo_unit_id"] = nearest_indices

# One fair feast per (date, geo_unit_id) — drop duplicates keeping first name
fair_lookup = (
    fairs[["Fair_Feast_Date_Computed", "hosting_geo_unit_id", "Fair_Feast"]]
    .drop_duplicates(subset=["Fair_Feast_Date_Computed", "hosting_geo_unit_id"])
    .rename(columns={"Fair_Feast_Date_Computed": "date", "Fair_Feast": "event_name"})
)

calendar = pd.read_csv(CALENDAR_CSV)
calendar = calendar.merge(fair_lookup, on=["date", "hosting_geo_unit_id"], how="left")

calendar.to_csv(OUTPUT_CSV, index=False)
print(f"Written {len(calendar)} rows to {OUTPUT_CSV}")
print(f"Fair rows with name: {calendar['event_name'].notna().sum()}")
print(f"Fair rows missing event_name: {(calendar['event_name'].isna()).sum()}")
