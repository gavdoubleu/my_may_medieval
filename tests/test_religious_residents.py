from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from may.geography import Venue

from lords_land_assignment import assign_lords_land_venues
from religious_residents import create_religious_residents, national_age_distribution


class FakeGeoUnit:
    def __init__(self, name):
        self.name = name
        self.people = []

    def add_person(self, person):
        self.people.append(person)

    def get_people(self):
        return self.people


class FakePopulation:
    def __init__(self):
        self.people = []

    def add_people(self, people):
        self.people.extend(people)


def write_demography(path, counts_by_age):
    row = {"geo_unit": "S000001", **{str(age): counts_by_age.get(age, 0) for age in range(100)}}
    pd.DataFrame([row]).to_csv(path, index=False)


def make_world(houses):
    venues = SimpleNamespace(get_venues_by_type=lambda venue_type: houses if venue_type == "monastic_house" else [])
    return SimpleNamespace(venues=venues, population=FakePopulation())


def make_house(geo_unit, male_residents, female_residents, monastic_order="Benedictine monks"):
    return Venue(
        name="house",
        venue_type="monastic_house",
        geographical_unit=geo_unit,
        properties={
            "is_residence": True,
            "male_residents": male_residents,
            "female_residents": female_residents,
            "monastic_order": monastic_order,
        },
    )


@pytest.fixture
def demography_paths(tmp_path):
    male_path, female_path = tmp_path / "male.csv", tmp_path / "female.csv"
    write_demography(male_path, {5: 100, 20: 3, 40: 1})
    write_demography(female_path, {5: 100, 30: 1})
    return male_path, female_path


def test_national_age_distribution_drops_ages_below_minimum(demography_paths):
    ages, probabilities = national_age_distribution(demography_paths[0], min_age=10)
    assert set(ages[probabilities > 0]) == {20, 40}
    assert probabilities[ages == 20][0] == pytest.approx(0.75)


def test_creates_religious_per_house_counts_and_houses_them(demography_paths):
    np.random.seed(0)
    geo_unit = FakeGeoUnit("R000001")
    house = make_house(geo_unit, 3.0, 2.0, "Gilbertine canons & nuns")
    world = make_world([house])

    people = create_religious_residents(world, *demography_paths, min_age=10)

    assert [person.sex for person in people].count("male") == 3
    assert [person.sex for person in people].count("female") == 2
    assert all(person.age >= 10 for person in people)
    assert all(person.properties == {"religious": True, "monastic_order": "Gilbertine canons & nuns"} for person in people)
    assert all(person.residence is house for person in people)
    assert len(house.subsets["resident"].members) == 5
    assert geo_unit.people == people
    assert world.population.people == people


def test_house_with_no_residents_of_a_sex_creates_none(demography_paths):
    house = make_house(FakeGeoUnit("S000001"), 0.0, 4.0)
    people = create_religious_residents(make_world([house]), *demography_paths)
    assert {person.sex for person in people} == {"female"}


def test_lords_land_skips_religious(demography_paths):
    geo_unit = FakeGeoUnit("S000001")
    house = make_house(geo_unit, 2.0, 0.0)
    world = make_world([house])
    create_religious_residents(world, *demography_paths)
    created_venues = []

    def create_venue(venue_type, geo_unit):
        venue = Venue(name="land", venue_type=venue_type, geographical_unit=geo_unit)
        created_venues.append(venue)
        return venue

    world.venues.create_venue = create_venue
    world.geography = SimpleNamespace(levels=["MBD_Temp_ID"], get_units_by_level=lambda level: {"S000001": geo_unit})

    assign_lords_land_venues(world)

    assert all(not person.has_activity("lords_land_work") for person in geo_unit.people)
