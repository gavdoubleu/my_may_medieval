"""Create one priest for each loaded parish church.

Priests, like the religious, were exempt from the Lay Subsidy, so they are not
in the demography: each is a new man added on top of the population, with an
age sampled from the national lay male distribution (ages >= min_age). He
lives at his church (`residence` activity, subset `priest`) in the church's
geo_unit and carries `priest=True`.

Run after household allocation, so household waves never see priests.
"""

import logging
from pathlib import Path

import numpy as np
from may.population import Person

from world_specific_code.MedievalYaml.religious_residents import national_age_distribution

logger = logging.getLogger("priest_allocation")

CHURCH_VENUE_TYPE = "church"
PRIEST_SUBSET_KEY = "priest"


def create_priests(world, male_demography_path, min_age=24):
    """Create and house one priest per loaded church. Returns the priests created."""
    ages, probabilities = national_age_distribution(Path(male_demography_path), min_age)
    churches = world.venues.get_venues_by_type(CHURCH_VENUE_TYPE)
    sampled_ages = np.random.choice(ages, size=len(churches), p=probabilities)

    priests = []
    for church, age in zip(churches, sampled_ages):
        geo_unit = church.geographical_unit
        priest = Person(age=int(age), sex="male", geographical_unit=geo_unit, properties={"priest": True})
        geo_unit.add_person(priest)
        church.add_to_subset(priest, subset_key=PRIEST_SUBSET_KEY, activity_name="residence")
        priests.append(priest)

    world.population.add_people(priests)
    logger.info(f"priest_allocation: {len(priests)} priests created for {len(churches)} churches")
    return priests
