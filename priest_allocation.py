"""Allocate one priest to each loaded parish church.

The priest is an adult lay man who leaves his household and lives at the
church (`residence` activity, subset `priest`, property `priest=True`).

Candidates are household men aged >= min_age who are not religious and not
already priests. Unpartnered men (no `cohabiting_couple`) are preferred. The
search runs through the church's own settlement first, then the other loaded
settlements of the same Parish, nearest first; a man from another settlement
moves to the church settlement. If no candidate is found, a new man is created
on top of the population, with an age from the national male distribution.

Run after household allocation and the religious, before guest houses,
travel, lands and church attendance.
"""

import logging
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from may.population import Person

from world_specific_code.MedievalYaml.religious_residents import national_age_distribution

logger = logging.getLogger("priest_allocation")

CHURCH_VENUE_TYPE = "church"
HOUSEHOLD_VENUE_TYPE = "household"
PRIEST_SUBSET_KEY = "priest"
COUPLE_PROPERTY = "cohabiting_couple"


def load_parish_geo_unit_names(settlement_parishes_path):
    """Return {parish_id: [geo_unit name, ...]} from settlement_parish_churches.csv."""
    settlement_parishes = pd.read_csv(settlement_parishes_path, usecols=["settlement_id", "parish_id"])
    geo_unit_names_by_parish = defaultdict(list)
    for settlement_id, parish_id in zip(settlement_parishes["settlement_id"], settlement_parishes["parish_id"]):
        geo_unit_names_by_parish[parish_id].append(f"S{int(settlement_id):06d}")
    return geo_unit_names_by_parish


def approximate_distance_km(first_coordinates, second_coordinates):
    """Equirectangular distance between two (lat, lon) pairs; inf if either is missing."""
    if first_coordinates is None or second_coordinates is None:
        return math.inf
    first_latitude, first_longitude = map(math.radians, first_coordinates)
    second_latitude, second_longitude = map(math.radians, second_coordinates)
    x = (second_longitude - first_longitude) * math.cos((first_latitude + second_latitude) / 2)
    y = second_latitude - first_latitude
    return 6371.0 * math.hypot(x, y)


def household_of(person):
    """Return the person's household venue, or None if they do not live in one."""
    household_subsets = person.activity_map.get("residence", {}).get(HOUSEHOLD_VENUE_TYPE)
    return household_subsets[0].venue if household_subsets else None


def is_candidate(person, min_age):
    return (
        person.sex == "male"
        and person.age >= min_age
        and not person.properties.get("religious")
        and not person.properties.get("priest")
        and household_of(person) is not None
    )


def choose_candidate(geo_unit, min_age):
    """Pick a random eligible man in geo_unit, preferring the unpartnered. None if there is none."""
    candidates = [person for person in geo_unit.people if is_candidate(person, min_age)]
    if not candidates:
        return None
    unpartnered = [person for person in candidates if not person.properties.get(COUPLE_PROPERTY)]
    pool = unpartnered or candidates
    return pool[np.random.randint(len(pool))]


def leave_household(person, venue_manager):
    """Remove person from his household; drop empty subsets and an emptied household. Returns True if emptied."""
    household = household_of(person)
    for subset in person.activity_map["residence"].pop(HOUSEHOLD_VENUE_TYPE):
        subset.remove_member(person)

    for subset_key in [key for key, subset in household.subsets.items() if not subset.members]:
        del household.subsets[subset_key]
    if household.subsets:
        return False
    venue_manager.remove_venue(household)
    return True


def leave_partner(person, people_by_id):
    """Unpair person from his cohabiting partner(s)."""
    for partner_id in person.properties.pop(COUPLE_PROPERTY, None) or []:
        partner = people_by_id.get(partner_id)
        if partner is None:
            continue
        remaining = [other_id for other_id in partner.properties.get(COUPLE_PROPERTY, []) if other_id != person.id]
        if remaining:
            partner.properties[COUPLE_PROPERTY] = remaining
        else:
            partner.properties.pop(COUPLE_PROPERTY, None)


def move_to_geo_unit(person, geo_unit):
    if person.geographical_unit is geo_unit:
        return
    person.geographical_unit.people.remove(person)
    person.geographical_unit = geo_unit
    geo_unit.add_person(person)


def allocate_priests(world, settlement_parishes_path, male_demography_path, min_age=24):
    """Give every loaded church one priest. Returns the list of priests."""
    geo_unit_names_by_parish = load_parish_geo_unit_names(Path(settlement_parishes_path))
    geo_units_by_name = world.geography.get_units_by_level(world.geography.levels[0])
    people_by_id = {person.id: person for person in world.population.people}
    churches = world.venues.get_venues_by_type(CHURCH_VENUE_TYPE)

    priests = []
    created_people = []
    counts = defaultdict(int)
    male_age_distribution = None

    for church in churches:
        church_geo_unit = church.geographical_unit
        parish_geo_units = [
            geo_units_by_name[name]
            for name in geo_unit_names_by_parish.get(church.properties.get("parish_id"), [])
            if name in geo_units_by_name and name != church_geo_unit.name
        ]
        parish_geo_units.sort(
            key=lambda geo_unit: approximate_distance_km(church_geo_unit.coordinates, geo_unit.coordinates)
        )

        priest = None
        for geo_unit in [church_geo_unit, *parish_geo_units]:
            priest = choose_candidate(geo_unit, min_age)
            if priest is not None:
                break

        if priest is None:
            if male_age_distribution is None:
                male_age_distribution = national_age_distribution(Path(male_demography_path), min_age)
            ages, probabilities = male_age_distribution
            priest = Person(age=int(np.random.choice(ages, p=probabilities)), sex="male", geographical_unit=church_geo_unit)
            church_geo_unit.add_person(priest)
            created_people.append(priest)
            counts["created"] += 1
        else:
            counts["from_church_settlement" if priest.geographical_unit is church_geo_unit else "from_parish"] += 1
            counts["partnered"] += bool(priest.properties.get(COUPLE_PROPERTY))
            leave_partner(priest, people_by_id)
            counts["emptied_households"] += leave_household(priest, world.venues)
            move_to_geo_unit(priest, church_geo_unit)

        priest.properties["priest"] = True
        church.add_to_subset(priest, subset_key=PRIEST_SUBSET_KEY, activity_name="residence")
        priests.append(priest)

    if created_people:
        world.population.add_people(created_people)
    logger.info(
        f"priest_allocation: {len(priests)} priests for {len(churches)} churches "
        f"({counts['from_church_settlement']} from the church settlement, {counts['from_parish']} from elsewhere "
        f"in the parish, {counts['created']} created; {counts['partnered']} left a partner, "
        f"{counts['emptied_households']} households emptied)"
    )
    return priests
