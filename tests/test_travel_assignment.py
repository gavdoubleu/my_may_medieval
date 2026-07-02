import pandas as pd

from may.geography.geographical_unit import GeographicalUnit
from may.geography.venue_manager import VenueManager
from may.population.person import Person

from travel_assignment import convert_to_guest_houses


class FakeGeography:
    def __init__(self, geo_unit):
        self.units = {geo_unit.name: geo_unit}

    def get_unit(self, name):
        return self.units.get(name)

    def get_all_units(self):
        return self.units


class FakeWorld:
    def __init__(self, geo_unit):
        self.geography = FakeGeography(geo_unit)
        self.venues = VenueManager(geography=self.geography)


def _write_large_geo_units_csv(tmp_path, geo_unit_code, num_guest_houses=1):
    path = tmp_path / "large_geo_units.csv"
    pd.DataFrame([{"MBD_Temp_ID": geo_unit_code, "Num_guest_houses": num_guest_houses}]).to_csv(path, index=False)
    return str(path)


def test_convert_to_guest_houses_migrates_residents_and_removes_old_household(tmp_path):
    geo_unit = GeographicalUnit(id=1, name="GU1", level="MBD_Temp_ID")
    world = FakeWorld(geo_unit)

    world.venues.venue_configs["household"] = {"is_residence": True}
    world.venues.venue_configs["guest_house"] = {"is_residence": True}

    household_venue = world.venues.create_venue(venue_type="household", geo_unit=geo_unit)
    resident = Person(age=40, sex="male", geographical_unit=geo_unit)
    household_venue.add_to_subset(resident, subset_key="Adults")

    csv_path = _write_large_geo_units_csv(tmp_path, geo_unit.name)

    convert_to_guest_houses(world, csv_path)

    assert geo_unit.get_venues_by_type("household") == []
    guest_houses = geo_unit.get_venues_by_type("guest_house")
    assert len(guest_houses) == 1

    guest_house_venue = guest_houses[0]
    assert resident.residence is guest_house_venue
    assert resident.residence_type == "guest_house"
    assert "household" not in resident.activity_map["residence"]
