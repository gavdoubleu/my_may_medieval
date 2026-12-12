"""Create the Religious on top of the Lay Subsidy population.

The religious were exempt from the Lay Subsidy, so they are not in the
demography. For each loaded monastic_house venue, create `male_residents` men
and `female_residents` women, with ages sampled from the national lay age
distribution of the same sex (ages >= min_age). Each lives in their house
(`residence` activity, subset `resident`) and carries `religious=True` and
`monastic_order` properties.

Run after household allocation, so household waves never see them.
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from may.population import Person

logger = logging.getLogger("religious_residents")

MONASTIC_HOUSE_VENUE_TYPE = "monastic_house"
RESIDENT_SUBSET_KEY = "resident"
SEX_COUNT_PROPERTIES = {"male": "male_residents", "female": "female_residents"}


def national_age_distribution(demography_path, min_age):
    """Return (ages, probabilities) of the national lay population aged >= min_age."""
    demography = pd.read_csv(demography_path)
    age_columns = [column for column in demography.columns if column.isdigit() and int(column) >= min_age]
    counts = demography[age_columns].sum().to_numpy(dtype=float)
    if counts.sum() == 0:
        raise ValueError(f"No people aged >= {min_age} in {demography_path}")
    return np.array([int(column) for column in age_columns]), counts / counts.sum()


def create_religious_residents(world, male_demography_path, female_demography_path, min_age=10):
    """Create and house the religious of every loaded monastic_house. Returns the people created."""
    age_distributions = {
        "male": national_age_distribution(Path(male_demography_path), min_age),
        "female": national_age_distribution(Path(female_demography_path), min_age),
    }

    houses = world.venues.get_venues_by_type(MONASTIC_HOUSE_VENUE_TYPE)
    religious_people = []
    counts_by_sex = {"male": 0, "female": 0}

    for house in houses:
        geo_unit = house.geographical_unit
        monastic_order = house.properties.get("monastic_order")
        for sex, count_property in SEX_COUNT_PROPERTIES.items():
            resident_count = int(house.properties.get(count_property) or 0)
            if resident_count == 0:
                continue
            ages, probabilities = age_distributions[sex]
            sampled_ages = np.random.choice(ages, size=resident_count, p=probabilities)
            for age in sampled_ages:
                person = Person(
                    age=int(age),
                    sex=sex,
                    geographical_unit=geo_unit,
                    properties={"religious": True, "monastic_order": monastic_order},
                )
                geo_unit.add_person(person)
                house.add_to_subset(person, subset_key=RESIDENT_SUBSET_KEY, activity_name="residence")
                religious_people.append(person)
            counts_by_sex[sex] += resident_count

    world.population.add_people(religious_people)
    logger.info(
        f"religious_residents: {len(religious_people)} created in {len(houses)} houses "
        f"({counts_by_sex['male']} male, {counts_by_sex['female']} female)"
    )
    return religious_people
