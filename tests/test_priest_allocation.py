from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from may.geography import GeographicalUnit, Venue
from may.population import Person

from lords_land_assignment import assign_lords_land_venues
from priest_allocation import allocate_priests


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

    def remove_venue(self, venue):
        assert not venue.subsets
        self.venues.remove(venue)
        venue.geographical_unit.venues.discard(venue)

    def create_venue(self, venue_type, geo_unit):
        venue = Venue(name=venue_type, venue_type=venue_type, geographical_unit=geo_unit)
        self.venues.append(venue)
        return venue


def make_geo_unit(name, coordinates=(52.0, -1.0)):
    return GeographicalUnit(id=name, name=name, level="MBD_Temp_ID", coordinates=coordinates)


def make_household(geo_unit, residents):
    household = Venue(name="household", venue_type="household", geographical_unit=geo_unit, properties={"is_residence": True})
    geo_unit.add_venue(household)
    for person, subset_key in residents:
        household.add_to_subset(person, subset_key=subset_key)
    return household


def make_person(geo_unit, age, sex="male", properties=None):
    person = Person(age=age, sex=sex, geographical_unit=geo_unit, properties=properties)
    geo_unit.add_person(person)
    return person


def make_church(geo_unit, parish_id="PAR00001"):
    church = Venue(name="church", venue_type="church", geographical_unit=geo_unit, properties={"is_residence": True, "parish_id": parish_id})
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
def data_paths(tmp_path):
    parishes_path, male_path = tmp_path / "settlement_parish_churches.csv", tmp_path / "male.csv"
    pd.DataFrame(
        {"settlement_id": [1, 2, 3, 4], "parish_id": ["PAR00001", "PAR00001", "PAR00001", "PAR00002"]}
    ).to_csv(parishes_path, index=False)
    pd.DataFrame([{"geo_unit": "S000001", **{str(age): (5 if age == 40 else 0) for age in range(100)}}]).to_csv(male_path, index=False)
    return parishes_path, male_path


def test_prefers_unpartnered_adult_man_in_church_settlement(data_paths):
    np.random.seed(0)
    geo_unit = make_geo_unit("S000001")
    husband = make_person(geo_unit, 40, properties={"cohabiting_couple": []})
    wife = make_person(geo_unit, 38, "female")
    husband.properties["cohabiting_couple"], wife.properties["cohabiting_couple"] = [wife.id], [husband.id]
    son = make_person(geo_unit, 25)
    boy = make_person(geo_unit, 15)
    household = make_household(geo_unit, [(husband, "Adults"), (wife, "Adults"), (son, "Adults"), (boy, "Young Adults")])
    church = make_church(geo_unit)
    world = make_world([geo_unit], [household, church], [husband, wife, son, boy])

    priests = allocate_priests(world, *data_paths)

    assert priests == [son]
    assert son.residence is church and son.residence_type == "church"
    assert son.properties["priest"] is True
    assert son.geographical_unit is geo_unit
    assert church.subsets["priest"].members == {son}
    assert household.get_all_members() and son not in household.get_all_members()
    assert household in world.venues.venues


def test_takes_partnered_man_and_unpairs_partner(data_paths):
    geo_unit = make_geo_unit("S000001")
    husband = make_person(geo_unit, 40)
    wife = make_person(geo_unit, 38, "female")
    husband.properties["cohabiting_couple"], wife.properties["cohabiting_couple"] = [wife.id], [husband.id]
    household = make_household(geo_unit, [(husband, "Adults"), (wife, "Adults")])
    church = make_church(geo_unit)
    world = make_world([geo_unit], [household, church], [husband, wife])

    assert allocate_priests(world, *data_paths) == [husband]
    assert "cohabiting_couple" not in husband.properties
    assert "cohabiting_couple" not in wife.properties
    assert household.get_all_members() == [wife]


def test_ignores_women_boys_religious_and_falls_back_to_nearest_parish_settlement(data_paths):
    church_geo_unit = make_geo_unit("S000001", (52.0, -1.0))
    near_geo_unit = make_geo_unit("S000002", (52.01, -1.0))
    far_geo_unit = make_geo_unit("S000003", (52.5, -1.0))
    other_parish_geo_unit = make_geo_unit("S000004", (52.0, -1.0))
    woman = make_person(church_geo_unit, 40, "female")
    boy = make_person(church_geo_unit, 20)
    monk = make_person(church_geo_unit, 40, properties={"religious": True})
    near_man = make_person(near_geo_unit, 30)
    far_man = make_person(far_geo_unit, 30)
    other_parish_man = make_person(other_parish_geo_unit, 30)
    venues = [
        make_household(church_geo_unit, [(woman, "Adults"), (boy, "Young Adults")]),
        make_household(near_geo_unit, [(near_man, "Adults")]),
        make_household(far_geo_unit, [(far_man, "Adults")]),
        make_household(other_parish_geo_unit, [(other_parish_man, "Adults")]),
    ]
    church = make_church(church_geo_unit)
    world = make_world(
        [church_geo_unit, near_geo_unit, far_geo_unit, other_parish_geo_unit],
        [*venues, church],
        [woman, boy, monk, near_man, far_man, other_parish_man],
    )

    assert allocate_priests(world, *data_paths) == [near_man]
    assert near_man.geographical_unit is church_geo_unit
    assert near_man in church_geo_unit.people and near_man not in near_geo_unit.people
    assert venues[1] not in world.venues.venues  # emptied household removed
    assert venues[1] not in near_geo_unit.venues


def test_creates_new_man_when_parish_has_none(data_paths):
    geo_unit = make_geo_unit("S000004")
    church = make_church(geo_unit, parish_id="PAR00002")
    world = make_world([geo_unit], [church], [])

    [priest] = allocate_priests(world, *data_paths)

    assert priest.sex == "male" and priest.age == 40
    assert priest.residence is church
    assert world.population.people == [priest]
    assert geo_unit.people == [priest]


def test_lords_land_skips_priests(data_paths):
    geo_unit = make_geo_unit("S000001")
    man = make_person(geo_unit, 30)
    farmer = make_person(geo_unit, 30, properties={"cohabiting_couple": [999]})
    household = make_household(geo_unit, [(man, "Adults"), (farmer, "Adults")])
    church = make_church(geo_unit)
    world = make_world([geo_unit], [household, church], [man, farmer])
    allocate_priests(world, *data_paths)

    assign_lords_land_venues(world)

    assert not man.has_activity("lords_land_work")
    assert farmer.has_activity("lords_land_work")
