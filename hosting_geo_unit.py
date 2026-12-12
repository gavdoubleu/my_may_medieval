import pandas as pd
from scipy.spatial import cKDTree

from may.social_networks.builder_functions.geo.geo_neighbors import _extract_coordinates
from may.social_networks.builder_functions.spatial_kernels import _haversine_km


def settlement_geo_unit_name(settlement_id) -> str:
    """Lay Subsidy settlement_id -> geo_unit name, e.g. 1632 -> 'S001632'."""
    return f"S{int(settlement_id):06d}"


class HostingGeoUnitResolver:
    """
    Find the loaded geo_unit hosting a market/fair row.

    Rows with a settlement_id are keyed directly to geo_unit
    S{settlement_id:06d}; if that geo_unit is not loaded the row is
    out-of-region. Rows without one (no Lay Subsidy settlement within 500 m)
    fall back to the nearest loaded geo_unit within max_distance_km.
    """

    def __init__(self, world, max_distance_km: float):
        smallest_level = world.geography.levels[0]
        self.geo_units_by_name = world.geography.get_units_by_level(smallest_level)
        self.coords_lon_lat, self.geo_units = _extract_coordinates(list(self.geo_units_by_name.values()))
        self.tree = cKDTree(self.coords_lon_lat)
        self.max_distance_km = max_distance_km
        self.counts = {"by_settlement_id": 0, "by_nearest": 0, "out_of_region": 0}

    def resolve(self, row):
        settlement_id = row.get("settlement_id")
        if settlement_id is not None and pd.notna(settlement_id):
            hosting_geo_unit = self.geo_units_by_name.get(settlement_geo_unit_name(settlement_id))
            self.counts["by_settlement_id" if hosting_geo_unit else "out_of_region"] += 1
            return hosting_geo_unit

        place_lat, place_lon = row["Latitude"], row["Longitude"]
        _, nearest_index = self.tree.query([place_lon, place_lat])
        hosting_geo_unit = self.geo_units[nearest_index]
        host_lat, host_lon = hosting_geo_unit.coordinates
        if _haversine_km(place_lon, place_lat, host_lon, host_lat) > self.max_distance_km:
            self.counts["out_of_region"] += 1
            return None
        self.counts["by_nearest"] += 1
        return hosting_geo_unit
