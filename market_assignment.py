import logging

from scipy.spatial import cKDTree

import pandas as pd

from may.social_networks.builder_functions.geo.geo_neighbors import _extract_coordinates
from may.social_networks.builder_functions.spatial_kernels import _haversine_km

logger = logging.getLogger("market_assignment")


def assign_market_venues(world, market_towns_csv_path, min_age=13, max_distance_km=10):
    """
    Create one market venue per hosting geo_unit (nearest loaded geo_unit to
    each market town) and assign the 'market' activity to all residents of
    that geo_unit aged >= min_age (13 = strictly over 12).

    Towns whose nearest loaded geo_unit is farther than max_distance_km away
    are skipped as out-of-region.

    Args:
        world: World object containing geography and venues.
        market_towns_csv_path: Path to Market_towns.csv (MODNAME, County, M_DAYS,
            M_No_Of_Days, Latitude, Longitude).
        min_age: Minimum age (inclusive) to assign the 'market' activity.
        max_distance_km: Max distance from a town's raw coordinates to its
            nearest loaded geo_unit for the town to be counted as in-region.
    """
    market_towns_df = pd.read_csv(market_towns_csv_path)

    smallest_level = world.geography.levels[0]
    all_geo_units = list(world.geography.get_units_by_level(smallest_level).values())
    coords_lon_lat, geo_units = _extract_coordinates(all_geo_units)
    tree = cKDTree(coords_lon_lat)

    hosting_geo_units_by_name = {}
    towns_allocated = 0
    towns_skipped_out_of_region = 0
    people_assigned = 0

    for _, row in market_towns_df.iterrows():
        town_lat, town_lon = row['Latitude'], row['Longitude']

        _, nearest_index = tree.query([town_lon, town_lat])
        hosting_geo_unit = geo_units[nearest_index]
        host_lat, host_lon = hosting_geo_unit.coordinates

        nearest_distance_km = _haversine_km(town_lon, town_lat, host_lon, host_lat)
        if nearest_distance_km > max_distance_km:
            towns_skipped_out_of_region += 1
            continue

        if hosting_geo_unit.name not in hosting_geo_units_by_name:
            venue = world.venues.create_venue(
                venue_type="market",
                geo_unit=hosting_geo_unit,
            )
            hosting_geo_units_by_name[hosting_geo_unit.name] = venue

            for person in hosting_geo_unit.get_people():
                if person.age >= min_age:
                    venue.add_to_subset(
                        person,
                        subset_key="visitor",
                        activity_name="market",
                    )
                    people_assigned += 1

        towns_allocated += 1

    logger.info(
        f"markets: created {len(hosting_geo_units_by_name)} venues, "
        f"{towns_allocated} towns allocated, "
        f"{towns_skipped_out_of_region} skipped as out-of-region, "
        f"{people_assigned} people assigned the 'market' activity."
    )
