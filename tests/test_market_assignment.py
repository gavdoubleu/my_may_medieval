import pandas as pd

from market_assignment import assign_market_venues
from fakes import FakeGeoUnit, FakePerson, FakeWorld

HOST_LAT, HOST_LON = 52.0, 0.0


def _write_market_towns_csv(tmp_path, rows):
    path = tmp_path / "Market_towns.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return str(path)


def _one_town_row(lat=HOST_LAT, lon=HOST_LON):
    return {
        "MODNAME": "AMPTHILL",
        "County": "BEDFORDSHIRE",
        "M_DAYS": "Thurs",
        "M_No_Of_Days": 1.0,
        "Latitude": lat,
        "Longitude": lon,
    }


def test_town_creates_one_market_venue_and_assigns_residents_over_12(tmp_path):
    residents = [FakePerson(age) for age in (5, 12, 13, 40)]
    geo_units = [
        FakeGeoUnit(1, "HOST", HOST_LAT, HOST_LON, people=residents),
        FakeGeoUnit(2, "OUT_OF_REGION", HOST_LAT, HOST_LON + 0.60),  # ~41km -> excluded
    ]
    world = FakeWorld(geo_units)
    market_towns_csv_path = _write_market_towns_csv(tmp_path, [_one_town_row()])

    assign_market_venues(world, market_towns_csv_path)

    market_venues = [venue for venue in world.venues.created_venues if venue.venue_type == "market"]
    assert len(market_venues) == 1
    assert market_venues[0].geo_unit.name == "HOST"

    assigned_ages = sorted(person.age for person in market_venues[0].subsets["visitor"])
    assert assigned_ages == [13, 40]


def test_town_far_from_any_loaded_geo_unit_is_skipped(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "HOST", HOST_LAT, HOST_LON),
        FakeGeoUnit(2, "NEAR", HOST_LAT, HOST_LON + 0.05),
    ]
    world = FakeWorld(geo_units)
    market_towns_csv_path = _write_market_towns_csv(tmp_path, [_one_town_row(lon=HOST_LON + 0.60)])

    assign_market_venues(world, market_towns_csv_path)

    assert len(world.venues.created_venues) == 0


def test_two_towns_snapping_to_same_geo_unit_share_one_venue(tmp_path):
    residents = [FakePerson(20)]
    geo_units = [
        FakeGeoUnit(1, "HOST", HOST_LAT, HOST_LON, people=residents),
        FakeGeoUnit(2, "ELSEWHERE", HOST_LAT + 5, HOST_LON + 5),
    ]
    world = FakeWorld(geo_units)
    market_towns_csv_path = _write_market_towns_csv(tmp_path, [
        _one_town_row(),
        _one_town_row(lon=HOST_LON + 0.01),
    ])

    assign_market_venues(world, market_towns_csv_path)

    market_venues = [venue for venue in world.venues.created_venues if venue.venue_type == "market"]
    assert len(market_venues) == 1
    # Person is only added once, not once per town snapping to the same geo_unit.
    assert len(market_venues[0].subsets["visitor"]) == 1


def test_town_with_settlement_id_is_keyed_to_its_settlement_geo_unit(tmp_path):
    residents = [FakePerson(30)]
    geo_units = [
        FakeGeoUnit(1, "S000001", HOST_LAT, HOST_LON),
        FakeGeoUnit(2, "S001632", HOST_LAT, HOST_LON + 0.05, people=residents),  # not nearest
    ]
    world = FakeWorld(geo_units)
    market_towns_csv_path = _write_market_towns_csv(tmp_path, [{**_one_town_row(), "settlement_id": 1632}])

    assign_market_venues(world, market_towns_csv_path)

    market_venues = [venue for venue in world.venues.created_venues if venue.venue_type == "market"]
    assert [venue.geo_unit.name for venue in market_venues] == ["S001632"]


def test_town_whose_settlement_geo_unit_is_not_loaded_is_skipped(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "S000001", HOST_LAT, HOST_LON),
        FakeGeoUnit(2, "S000002", HOST_LAT, HOST_LON + 0.05),
    ]
    world = FakeWorld(geo_units)
    market_towns_csv_path = _write_market_towns_csv(tmp_path, [{**_one_town_row(), "settlement_id": 1632}])

    assign_market_venues(world, market_towns_csv_path)

    assert len(world.venues.created_venues) == 0


def test_town_without_settlement_id_falls_back_to_nearest_geo_unit(tmp_path):
    geo_units = [
        FakeGeoUnit(1, "S000001", HOST_LAT, HOST_LON),
        FakeGeoUnit(2, "S000002", HOST_LAT + 5, HOST_LON + 5),
    ]
    world = FakeWorld(geo_units)
    market_towns_csv_path = _write_market_towns_csv(tmp_path, [
        {**_one_town_row(), "settlement_id": float("nan")},
    ])

    assign_market_venues(world, market_towns_csv_path)

    market_venues = [venue for venue in world.venues.created_venues if venue.venue_type == "market"]
    assert [venue.geo_unit.name for venue in market_venues] == ["S000001"]
