import pandas as pd

from calendar_event_registry import CalendarEventRegistry
from fair_assignment import load_fair_venues
from fakes import FakeGeoUnit, FakeWorld

HOST_LAT, HOST_LON = 52.0, 0.0


def _write_fairs_csv(tmp_path, rows):
    path = tmp_path / "fairs_dates.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return str(path)


def _one_feast_row(lat=HOST_LAT, lon=HOST_LON, duration_days=3):
    return {
        "Place_ID_GAZ": "P1",
        "MODNAME": "Place One",
        "Fair_Feast": "St Swithin",
        "Fair_Duration_Days": duration_days,
        "Latitude": lat,
        "Longitude": lon,
        "Fair_Feast_Date_Computed": "1348-07-15",
    }


def test_feast_produces_a_day_trip_and_a_lodging_calendar_event(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "HOST", HOST_LAT, HOST_LON, num_households=10),
        FakeGeoUnit(2, "NEAR", HOST_LAT, HOST_LON + 0.05, num_households=10),   # ~3.4km -> day_trip
        FakeGeoUnit(3, "FAR", HOST_LAT, HOST_LON + 0.20, num_people=20),        # ~13.7km -> lodging
        FakeGeoUnit(4, "OUT_OF_CATCHMENT", HOST_LAT, HOST_LON + 0.60),  # ~41km -> excluded
    ]
    world = FakeWorld(geo_units)
    fairs_csv_path = _write_fairs_csv(tmp_path, [_one_feast_row()])
    registry = CalendarEventRegistry()

    load_fair_venues(world, fairs_csv_path, registry, day_trip_compliance_rate=0.9, lodging_compliance_rate=0.2)

    calendar_events_df, catchment_rules_df = registry.to_dataframes()
    assert len(calendar_events_df) == 2
    assert set(calendar_events_df["schedule_name"]) == {"Fair_day_trip", "Fair_lodging"}
    assert (calendar_events_df["duration_days"] == 3).all()
    compliance_by_schedule = dict(zip(calendar_events_df["schedule_name"], calendar_events_df["compliance_rate"]))
    assert compliance_by_schedule["Fair_day_trip"] == 0.9
    assert compliance_by_schedule["Fair_lodging"] == 0.2
    assert (calendar_events_df["category"] == "fair").all()
    assert calendar_events_df["hosting_geo_unit_id"].nunique() == 1
    assert calendar_events_df["hosting_geo_unit_id"].iloc[0] == 1

    venue_type_by_schedule = dict(zip(calendar_events_df["schedule_name"], calendar_events_df["venue_type_name"]))
    assert venue_type_by_schedule["Fair_day_trip"] == "fair"
    assert venue_type_by_schedule["Fair_lodging"] == "guest_house"

    # FAR's lodging-band headcount is 20 -> ceil(20/10) = 2 guest houses,
    # capped at floor(0.5 * 10 households in HOST) = 5, so 2 are created in HOST.
    host_geo_unit = geo_units[0]
    assert len(host_geo_unit.get_venues_by_type("guest_house")) == 2
    assert len(host_geo_unit.get_venues_by_type("household")) == 8

    day_trip_rule_id = calendar_events_df.loc[calendar_events_df["schedule_name"] == "Fair_day_trip", "catchment_rule_id"].iloc[0]
    lodging_rule_id = calendar_events_df.loc[calendar_events_df["schedule_name"] == "Fair_lodging", "catchment_rule_id"].iloc[0]

    day_trip_geo_units = set(catchment_rules_df.loc[catchment_rules_df["catchment_rule_id"] == day_trip_rule_id, "geo_unit_id"])
    lodging_geo_units = set(catchment_rules_df.loc[catchment_rules_df["catchment_rule_id"] == lodging_rule_id, "geo_unit_id"])

    assert day_trip_geo_units == {1, 2}
    assert lodging_geo_units == {3}


def test_feast_far_from_any_loaded_geo_unit_is_skipped_entirely(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "HOST", HOST_LAT, HOST_LON),
        FakeGeoUnit(2, "NEAR", HOST_LAT, HOST_LON + 0.05),
    ]
    world = FakeWorld(geo_units)
    # Nearest loaded geo_unit (HOST) is ~41km from this feast's raw coordinates,
    # farther than the default 30km catchment_radius_km -> out of region.
    fairs_csv_path = _write_fairs_csv(tmp_path, [_one_feast_row(lon=HOST_LON + 0.60)])
    registry = CalendarEventRegistry()

    load_fair_venues(world, fairs_csv_path, registry)

    calendar_events_df, catchment_rules_df = registry.to_dataframes()
    assert len(calendar_events_df) == 0
    assert len(world.venues.created_venues) == 0


def test_two_feasts_at_same_hosting_geo_unit_share_venue_but_not_calendar_events(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "HOST", HOST_LAT, HOST_LON, num_households=10),
        FakeGeoUnit(2, "NEAR", HOST_LAT, HOST_LON + 0.05),
        FakeGeoUnit(3, "FAR", HOST_LAT, HOST_LON + 0.20, num_people=20),
    ]
    world = FakeWorld(geo_units)
    fairs_csv_path = _write_fairs_csv(tmp_path, [
        _one_feast_row(duration_days=3),
        _one_feast_row(duration_days=7),
    ])
    registry = CalendarEventRegistry()

    load_fair_venues(world, fairs_csv_path, registry)

    calendar_events_df, _ = registry.to_dataframes()
    fair_venues_created = [venue for venue in world.venues.created_venues if venue.venue_type == "fair"]
    guest_house_venues_created = [venue for venue in world.venues.created_venues if venue.venue_type == "guest_house"]
    assert len(fair_venues_created) == 1
    # Guest houses are provisioned once per hosting geo_unit, not once per feast.
    assert len(guest_house_venues_created) == 2
    assert calendar_events_df["hosting_geo_unit_id"].nunique() == 1
    assert len(calendar_events_df) == 4  # 2 feasts x 2 bands
    assert calendar_events_df["catchment_rule_id"].nunique() == 4
    assert sorted(calendar_events_df["duration_days"].unique()) == [3, 7]


def test_feast_with_settlement_id_is_hosted_at_its_settlement_geo_unit(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "S000001", HOST_LAT, HOST_LON, num_households=10),
        FakeGeoUnit(2, "S001632", HOST_LAT, HOST_LON + 0.05, num_households=10),  # not nearest
    ]
    world = FakeWorld(geo_units)
    fairs_csv_path = _write_fairs_csv(tmp_path, [{**_one_feast_row(), "settlement_id": 1632}])
    registry = CalendarEventRegistry()

    load_fair_venues(world, fairs_csv_path, registry)

    calendar_events_df, _ = registry.to_dataframes()
    assert set(calendar_events_df["hosting_geo_unit_id"]) == {2}
