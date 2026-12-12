from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from may.geography import GeographicalUnit, Venue
from may.population import Person

from lords_land_assignment import assign_lords_land_venues
from priest_allocation import create_priests


class FakePopulation:
    def __init__(self, people):
        self.people = list(people)

    def add_people(self, people):
        self.people.extend(people)


class FakeVenueManager:
    def __init__(self, venues):
        self.venues = list(venues)

    def get_venues_by_type(self, venue_type):
        return [venue for venue in self.venues if venue.type == venue_type]

    def create_venue(self, venue_type, geo_unit):
        venue = Venue(name=venue_type, venue_type=venue_type, geographical_unit=geo_unit)
        self.venues.append(venue)
        return venue


def make_geo_unit(name):
    return GeographicalUnit(id=name, name=name, level="MBD_Temp_ID", coordinates=(52.0, -1.0))


def make_church(geo_unit):
    church = Venue(name="church", venue_type="church", geographical_unit=geo_unit, properties={"is_residence": True, "parish_id": "PAR00001"})
    geo_unit.add_venue(church)
    return church


def make_world(geo_units, venues, people):
    geo_units_by_name = {geo_unit.name: geo_unit for geo_unit in geo_units}
    return SimpleNamespace(
        geography=SimpleNamespace(levels=["MBD_Temp_ID"], get_units_by_level=lambda level: geo_units_by_name),
        venues=FakeVenueManager(venues),
        population=FakePopulation(people),
    )


@pytest.fixture
def male_demography_path(tmp_path):
    path = tmp_path / "male.csv"
    pd.DataFrame([{"geo_unit": "S000001", **{str(age): {5: 100, 20: 50, 40: 5}.get(age, 0) for age in range(100)}}]).to_csv(path, index=False)
    return path


def test_creates_one_priest_per_church_on_top_of_population(male_demography_path):
    np.random.seed(0)
    first_geo_unit, second_geo_unit = make_geo_unit("S000001"), make_geo_unit("S000002")
    layman = Person(age=30, sex="male", geographical_unit=first_geo_unit)
    first_geo_unit.add_person(layman)
    churches = [make_church(first_geo_unit), make_church(second_geo_unit)]
    world = make_world([first_geo_unit, second_geo_unit], churches, [layman])

    priests = create_priests(world, male_demography_path, min_age=24)

    assert len(priests) == 2
    assert all(priest.sex == "male" and priest.age == 40 for priest in priests)
    assert all(priest.properties == {"priest": True} for priest in priests)
    for priest, church in zip(priests, churches):
        assert priest.residence is church and priest.residence_type == "church"
        assert priest.geographical_unit is church.geographical_unit
        assert church.subsets["priest"].members == {priest}
    assert first_geo_unit.people == [layman, priests[0]]
    assert second_geo_unit.people == [priests[1]]
    assert world.population.people == [layman, *priests]
    assert layman.properties == {} and layman.residence is None


def test_lords_land_skips_priests(male_demography_path):
    geo_unit = make_geo_unit("S000001")
    farmer = Person(age=30, sex="male", geographical_unit=geo_unit)
    geo_unit.add_person(farmer)
    church = make_church(geo_unit)
    world = make_world([geo_unit], [church], [farmer])
    [priest] = create_priests(world, male_demography_path)

    assign_lords_land_venues(world)

    assert not priest.has_activity("lords_land_work")
    assert farmer.has_activity("lords_land_work")
