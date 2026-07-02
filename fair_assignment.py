import logging
import math

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from may.social_networks.builder_functions.geo.geo_neighbors import _extract_coordinates, _km_to_degrees_adjusted
from may.social_networks.builder_functions.spatial_kernels import _haversine_km

logger = logging.getLogger("fair_assignment")


def select_guest_house(geo_unit):
    """
    Pick a random guest_house venue in geo_unit, falling back to any
    household if none exist. Returns None if geo_unit has neither.
    """
    guest_house_venues = geo_unit.get_venues_by_type('guest_house')
    if guest_house_venues:
        return guest_house_venues[np.random.randint(len(guest_house_venues))]

    fallback_venues = geo_unit.get_venues_by_type('household')
    if not fallback_venues:
        return None
    return fallback_venues[np.random.randint(len(fallback_venues))]


def _convert_households_to_guest_houses(world, geo_unit, num_to_create: int) -> int:
    """
    Convert up to num_to_create households in geo_unit into guest_house
    venues (residents migrate in, the original household venue is removed).
    Returns the number actually converted (capped by available households).
    """
    household_venues = geo_unit.get_venues_by_type('household')
    num_to_select = min(num_to_create, len(household_venues))
    if num_to_select <= 0:
        return 0

    selected_indices = np.random.choice(len(household_venues), size=num_to_select, replace=False)
    for index in selected_indices:
        household_venue = household_venues[index]
        guest_house_venue = world.venues.create_venue(
            venue_type="guest_house",
            geo_unit=geo_unit,
            properties=dict(household_venue.properties),
        )
        household_venue.migrate_subsets_to(guest_house_venue)
        world.venues.remove_venue(household_venue)
    return num_to_select


def _fair_bands(day_trip_radius_km: float, catchment_radius_km: float) -> list[dict]:
    """
    Two exclusive rings: day-trip (0-day_trip_radius_km) and lodging
    (day_trip_radius_km-catchment_radius_km). `lo` is an exclusive lower
    bound except for the first band, which uses -1 as a sentinel for "no
    lower bound" (distances are never negative).
    """
    return [
        {"schedule_name": "Fair_day_trip", "lo": -1, "hi": day_trip_radius_km},
        {"schedule_name": "Fair_lodging", "lo": day_trip_radius_km, "hi": catchment_radius_km},
    ]


def load_fair_venues(
    world,
    fairs_csv_path: str,
    registry,
    day_trip_compliance_rate: float = 1.0,
    lodging_compliance_rate: float = 1.0,
    day_trip_radius_km: float = 5,
    catchment_radius_km: float = 15,
) -> None:
    """
    Build one fair Venue per hosting geo_unit and, per surviving feast, one
    CalendarEvent per band (day-trip, lodging) registered with `registry`.

    Each row of fairs_csv_path with a computed feast date is treated as a single
    feast occurrence (a recurrence of the same feast across 1348/1349 is two
    separate occurrences). Its hosting geo_unit is the nearest geo_unit centroid
    to its raw lat/lon; one fair Venue is created per hosting geo_unit (shared
    across all feasts hosted there). The catchment geo_unit-set for a
    (hosting geo_unit, band) pair is computed once and reused for every feast
    hosted there. Feasts whose nearest geo_unit is farther than
    catchment_radius_km from the raw coordinates (i.e. the fair isn't really
    within the currently-loaded geography) are skipped entirely.

    Args:
        world: World object containing geography and venues.
        fairs_csv_path: Path to fairs_dates.csv (Place_ID_GAZ, MODNAME, Fair_Feast,
            Fair_Duration_Days, Latitude, Longitude, Year, Fair_Feast_Date_Computed).
        registry: CalendarEventRegistry to record day-trip/lodging events into.
        day_trip_compliance_rate: Compliance fraction for Fair_day_trip events.
        lodging_compliance_rate: Compliance fraction for Fair_lodging events.
        day_trip_radius_km: Max distance for day-trip-only attendance.
        catchment_radius_km: Max distance for attendance (with lodging beyond day_trip_radius_km).
    """
    fairs_df = pd.read_csv(fairs_csv_path)
    surviving_fairs = fairs_df.dropna(subset=['Fair_Feast_Date_Computed']).reset_index(drop=True)
    logger.info(
        f"fairs: {len(surviving_fairs)}/{len(fairs_df)} rows have a computed feast date "
        f"and will be loaded; {len(fairs_df) - len(surviving_fairs)} dropped."
    )

    smallest_level = world.geography.levels[0]
    all_geo_units = list(world.geography.get_units_by_level(smallest_level).values())
    coords_lon_lat, geo_units = _extract_coordinates(all_geo_units)
    tree = cKDTree(coords_lon_lat)

    bands = _fair_bands(day_trip_radius_km, catchment_radius_km)
    max_catchment_deg = _km_to_degrees_adjusted(catchment_radius_km, coords_lon_lat) * 1.2

    venues_by_hosting_geo_unit = {}
    candidates_by_hosting_geo_unit = {}
    guest_houses_provisioned_by_hosting_geo_unit = set()
    feasts_allocated = 0
    feasts_skipped_out_of_region = 0

    for feast_id, row in surviving_fairs.iterrows():
        fair_lat, fair_lon = row['Latitude'], row['Longitude']

        _, nearest_index = tree.query([fair_lon, fair_lat])
        hosting_geo_unit = geo_units[nearest_index]
        host_lat, host_lon = hosting_geo_unit.coordinates

        nearest_distance_km = _haversine_km(fair_lon, fair_lat, host_lon, host_lat)
        if nearest_distance_km > catchment_radius_km:
            feasts_skipped_out_of_region += 1
            continue

        if hosting_geo_unit.name not in venues_by_hosting_geo_unit:
            venues_by_hosting_geo_unit[hosting_geo_unit.name] = world.venues.create_venue(
                venue_type="fair",
                geo_unit=hosting_geo_unit,
            )
        venue = venues_by_hosting_geo_unit[hosting_geo_unit.name]

        if hosting_geo_unit.name not in candidates_by_hosting_geo_unit:
            candidate_indices = tree.query_ball_point([host_lon, host_lat], max_catchment_deg)
            candidate_units = [geo_units[i] for i in candidate_indices]
            candidate_coords = coords_lon_lat[candidate_indices]
            candidate_distances_km = _haversine_km(
                host_lon, host_lat,
                candidate_coords[:, 0], candidate_coords[:, 1],
            )
            candidates_by_hosting_geo_unit[hosting_geo_unit.name] = list(zip(candidate_units, candidate_distances_km))
        candidates = candidates_by_hosting_geo_unit[hosting_geo_unit.name]

        for band in bands:
            band_units = [
                (catchment_unit, distance_km)
                for catchment_unit, distance_km in candidates
                if band["lo"] < distance_km <= band["hi"]
            ]
            if not band_units:
                continue
            geo_unit_ids = [catchment_unit.id for catchment_unit, _ in band_units]

            if (
                band["schedule_name"] == "Fair_lodging"
                and hosting_geo_unit.name not in guest_houses_provisioned_by_hosting_geo_unit
            ):
                lodging_headcount = sum(len(catchment_unit.get_people()) for catchment_unit, _ in band_units)
                max_convertible = math.floor(0.5 * len(hosting_geo_unit.get_venues_by_type('household')))
                num_guest_houses = min(math.ceil(lodging_headcount / 10), max_convertible)
                _convert_households_to_guest_houses(world, hosting_geo_unit, num_guest_houses)
                guest_houses_provisioned_by_hosting_geo_unit.add(hosting_geo_unit.name)

            is_day_trip = band["schedule_name"] == "Fair_day_trip"
            venue_type_name = "fair" if is_day_trip else "guest_house"
            compliance_rate = day_trip_compliance_rate if is_day_trip else lodging_compliance_rate
            registry.add_event(
                date=row['Fair_Feast_Date_Computed'],
                schedule_name=band["schedule_name"],
                hosting_geo_unit_id=hosting_geo_unit.id,
                venue_type_name=venue_type_name,
                duration_days=row['Fair_Duration_Days'],
                compliance_rate=compliance_rate,
                category="fair",
                geo_unit_ids=geo_unit_ids,
            )

        feasts_allocated += 1

    logger.info(
        f"fairs: created {len(venues_by_hosting_geo_unit)} venues, "
        f"{feasts_allocated} feasts allocated, "
        f"{feasts_skipped_out_of_region} skipped as out-of-region."
    )
