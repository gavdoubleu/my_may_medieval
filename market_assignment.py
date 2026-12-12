import logging

import numpy as np
import pandas as pd

from hosting_geo_unit import HostingGeoUnitResolver

logger = logging.getLogger("market_assignment")


def assign_market_venues(world, market_towns_csv_path, min_age=13, max_distance_km=10):
    """
    Create one market venue per hosting geo_unit (geo_unit
    S{settlement_id:06d}, else nearest loaded geo_unit) and assign the 'market' activity to all residents of
    that geo_unit aged >= min_age (13 = strictly over 12).

    Towns whose settlement geo_unit is not loaded, or (without a
    settlement_id) whose nearest loaded geo_unit is farther than
    max_distance_km away, are skipped as out-of-region.

    Args:
        world: World object containing geography and venues.
        market_towns_csv_path: Path to Market_towns.csv (MODNAME, County, settlement_id,
            M_DAYS, M_No_Of_Days, Latitude, Longitude).
        min_age: Minimum age (inclusive) to assign the 'market' activity.
        max_distance_km: Max distance from a town without a settlement_id to
            its nearest loaded geo_unit for the town to be counted as in-region.
    """
    market_towns_df = pd.read_csv(market_towns_csv_path)
    has_finite_coords = np.isfinite(market_towns_df['Latitude']) & np.isfinite(market_towns_df['Longitude'])
    towns_skipped_bad_coords = int((~has_finite_coords).sum())
    market_towns_df = market_towns_df[has_finite_coords].reset_index(drop=True)

    resolver = HostingGeoUnitResolver(world, max_distance_km)

    hosting_geo_units_by_name = {}
    towns_allocated = 0
    people_assigned = 0

    for _, row in market_towns_df.iterrows():
        hosting_geo_unit = resolver.resolve(row)
        if hosting_geo_unit is None:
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
        f"{towns_allocated} towns allocated "
        f"({resolver.counts['by_settlement_id']} by settlement_id, {resolver.counts['by_nearest']} by nearest), "
        f"{resolver.counts['out_of_region']} skipped as out-of-region, "
        f"{towns_skipped_bad_coords} skipped for missing/non-finite coordinates, "
        f"{people_assigned} people assigned the 'market' activity."
    )
