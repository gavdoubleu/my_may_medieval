import cProfile
import os
import logging
import pstats
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "MAY"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import numpy as np
import numba as nb
import pandas as pd
import yaml
from may.config_loader import setup_geography
from may.geography import VenueManager
from may.population import PopulationManager
from may.world import World, setup_households
from may.venue_distributor import VenueDistributor
from may.venue_child_creator import VenueChildCreator
#from may.relationships import FriendshipBuilder
from may.utils.debug_output import export_venue_allocations, export_people, print_world_examples, export_relationships
from world_specific_code.MedievalYaml.travel_assignment import assign_travel_activities, convert_to_guest_houses, assign_sailing_activities
from world_specific_code.MedievalYaml.lords_land_assignment import assign_lords_land_venues
from world_specific_code.MedievalYaml.market_assignment import assign_market_venues
from world_specific_code.MedievalYaml.fair_assignment import load_fair_venues
from world_specific_code.MedievalYaml.religious_residents import create_religious_residents
from world_specific_code.MedievalYaml.priest_allocation import allocate_priests
from world_specific_code.MedievalYaml.calendar_event_registry import CalendarEventRegistry

from may.social_networks import SocialNetworkBuilder

if os.environ.get('PYTHONHASHSEED') is None:
    os.environ['PYTHONHASHSEED'] = '0'
    os.execv(sys.executable, [sys.executable] + sys.argv)

logger = logging.getLogger("create_world_medieval")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

# Suppress numexpr logging
logging.getLogger('numexpr').setLevel(logging.WARNING)

def set_random_seed(seed=999):
    """
    Sets global seeds for testing in numpy and numbaised numpy.
    """

    @nb.njit(cache=True)
    def set_seed_numba(seed):
        return np.random.seed(seed)

    np.random.seed(seed)
    set_seed_numba(seed)
    return

set_random_seed(0)

def main():
    """
    Main entry point for world creation.

    """

    logger.info("=" * 60)
    logger.info("Medieval - World Creation (Updated Architecture)")
    logger.info("=" * 60)

    # Load config file (support command-line argument)
    import argparse
    parser = argparse.ArgumentParser(description="Create a simulated medieval world from configuration")
    parser.add_argument(
        "--config",
        type=str,
        default="../my_may/world_specific_code/MedievalYaml/config.yaml",
        help="Path to configuration YAML file (default: ../my_may/world_specific_code/MedievalYaml/config.yaml)"
    )
    args = parser.parse_args()

    logger.info(f"Loading configuration from: {args.config}")
    with open(args.config, "r") as f:
        config = yaml.safe_load(f)

    # Setup geography from config and command-line arguments
    geo, _ = setup_geography(config=config)

    # Load the geography data
    geo.load_from_csv()

    # Load venues
    logger.info("")
    logger.info("Loading venues...")
    venues = VenueManager(geography=geo, data_dir=config.get("venues", {}).get("data_dir", "../my_may/world_specific_code/MedievalYaml/data/venues"))
    venue_config = config.get("venues", {})
    yaml_config_file = venue_config.get("config_file", "../my_may/world_specific_code/MedievalYaml/yaml/venues/venues_config.yaml")
    venues.load_from_yaml_config(yaml_config_file)

    # Load population
    logger.info("")
    logger.info("Loading population...")
    pop_config = config.get("population", {})
    population = PopulationManager(
        geography=geo,
        data_dir=pop_config.get("data_dir", "../my_may/world_specific_code/MedievalYaml/data/population")
    )

    # Load demographic data
    male_file = pop_config.get("demographics_male_file", "demography_male.csv")
    female_file = pop_config.get("demographics_female_file", "demography_female.csv")
    population.load_demographics_from_csv(male_file, female_file)

    # Generate population
    population.generate_population()

    # Setup and distribute households
    household_distributor = setup_households(geo, population, venues, config)

    # Create World object
    logger.info("")
    logger.info("Creating World object...")
    world = World(geography=geo, population=population, venues=venues, household_distributor=household_distributor)

    # Religious: added on top of the Lay Subsidy population (they were exempt from it)
    religious_config = config.get("religious", {})
    create_religious_residents(
        world,
        male_demography_path=os.path.join(population.data_dir, male_file),
        female_demography_path=os.path.join(population.data_dir, female_file),
        min_age=religious_config.get("min_age", 10),
    )

    # Priests: one adult man per parish church leaves his household to live at the church
    priests_config = config.get("priests", {})
    allocate_priests(
        world,
        settlement_parishes_path=priests_config.get(
            "settlement_parishes_file",
            "../my_may/world_specific_code/MedievalYaml/data/parish_churches/settlement_parish_churches.csv",
        ),
        male_demography_path=os.path.join(population.data_dir, male_file),
        min_age=priests_config.get("min_age", 24),
    )
    logger.info(world)

    # Create fair venues, fair-driven guest houses, and register day-trip/lodging
    # calendar events for each feast. Runs before convert_to_guest_houses so that
    # geo_units already provisioned with fair-driven guest houses are skipped there.
    fairs_config = config.get("fairs", {})
    calendar_event_registry = CalendarEventRegistry()
    if fairs_config.get("enabled", True):
        load_fair_venues(
            world,
            fairs_csv_path=fairs_config.get("data_file", "../my_may/world_specific_code/MedievalYaml/data/markets_and_fairs/fairs_dates.csv"),
            registry=calendar_event_registry,
            day_trip_compliance_rate=fairs_config.get("day_trip_compliance_rate", 1.0),
            lodging_compliance_rate=fairs_config.get("lodging_compliance_rate", 1.0),
            day_trip_radius_km=5,
            catchment_radius_km=30,
        )

    # Convert random households in large geo units into dedicated guest_house venues
    convert_to_guest_houses(world, "../my_may/world_specific_code/MedievalYaml/data/large_geo_units.csv")

    # Assign travel itineraries to a fraction of residents in source geo_units
    assign_travel_activities(
        world,
        paths_names_json_path="../my_may/world_specific_code/MedievalYaml/data/travel/paths_names_full.json",
        travel_fraction=0.10,
        min_age=18,
        max_age=70,
    )

    assign_sailing_activities(
        world,
        paths_names_ports_json_path="../my_may/world_specific_code/MedievalYaml/data/travel/paths_names_ports.json",
        port_manor_map_csv_path="../my_may/world_specific_code/MedievalYaml/data/travel/port_manor_map.csv",
        sailing_fraction=0.05,
        min_age=18,
        max_age=70,
    )

    assign_lords_land_venues(world)

    markets_config = config.get("markets", {})
    if markets_config.get("enabled", True):
        assign_market_venues(
            world,
            market_towns_csv_path=markets_config.get("data_file", "../my_may/world_specific_code/MedievalYaml/data/Market_towns.csv"),
            max_distance_km=markets_config.get("max_distance_km", 10),
        )

    # ========================================
    # TIMELINE - Unified Event Processing
    # ========================================
    
    timeline_config = config.get("timeline", {})

    if timeline_config.get("enabled", False) and timeline_config.get("steps"):
        logger.info("")
        logger.info("=" * 60)
        logger.info("SIMULATION TIMELINE")
        logger.info("=" * 60)
        
        for step in timeline_config.get("steps", []):
            step_type = step.get("type")
            step_config = step.get("config")
            
            if step_type == "attribute":
                logger.info("")
                logger.info(f"[ATTRIBUTE] {step_config}")
                world.assign_attributes(step_config)
                
            elif step_type == "distributor":
                logger.info("")
                logger.info(f"[DISTRIBUTOR] {step_config}")
                try:
                    distributor = VenueDistributor.from_yaml(step_config)
                    distributor.allocate(world)
                except Exception as e:
                    logger.error(f"Failed to run distributor {step_config}: {e}")
                    logger.exception(e)
                    
            elif step_type == "child_creator":
                logger.info("")
                logger.info(f"[CHILD CREATOR] {step_config}")
                try:
                    creator = VenueChildCreator.from_yaml(step_config)
                    creator.create_children(world)
                except Exception as e:
                    logger.error(f"Failed to run child creator {step_config}: {e}")
                    logger.exception(e)
                    
            else:
                logger.warning(f"Unknown timeline step type: {step_type}")

    else:
        # FALLBACK: LEGACY PIPELINE
        logger.info("No timeline configured, using pipeline attributes -> venues")

        # Assign attributes
        attribute_config = config.get("attributes", {})
        if attribute_config.get("enabled", True):
            configs = attribute_config.get("configs")
            if configs is None:
                configs = [attribute_config.get("config", "../my_may/world_specific_code/MedievalYaml/yaml/attributes/attribute_assignment.yaml")]

            for config_path in configs:
                logger.info(f"Assigning attributes from: {config_path}")
                world.assign_attributes(config_path)

        # Venue Pipeline
        pipeline_config = config.get("venue_pipeline", {})

        if pipeline_config.get("enabled", False):
            logger.info("")
            logger.info("=" * 60)
            logger.info("VENUE PIPELINE")
            logger.info("=" * 60)

            pipeline_steps = pipeline_config.get("steps", [])

            for step in pipeline_steps:
                step_type = step.get("type")
                step_config = step.get("config")

                if step_type == "distributor":
                    logger.info("")
                    logger.info(f"[DISTRIBUTOR] {step_config}")
                    try:
                        distributor = VenueDistributor.from_yaml(step_config)
                        distributor.allocate(world)
                    except Exception as e:
                        logger.error(f"Failed to run distributor {step_config}: {e}")
                        logger.exception(e)

                elif step_type == "child_creator":
                    logger.info("")
                    logger.info(f"[CHILD CREATOR] {step_config}")
                    try:
                        creator = VenueChildCreator.from_yaml(step_config)
                        creator.create_children(world)
                    except Exception as e:
                        logger.error(f"Failed to run child creator {step_config}: {e}")
                        logger.exception(e)

    # ========================================
    # RELATIONSHIP PIPELINE - Build agent networks
    # ========================================
    relationship_config = config.get("relationship_pipeline", {})

    if relationship_config.get("enabled", True):
        logger.info("")
        logger.info("=" * 60)
        logger.info("RELATIONSHIP PIPELINE")
        logger.info("=" * 60)

        relationship_configs = relationship_config.get("relationships", [])

        for rel_config in relationship_configs:
            config_path = rel_config.get("config")

            logger.info("")
            logger.info(f"[RELATIONSHIP] {config_path}")

            try:
                builder = SocialNetworkBuilder.from_yaml(world, config_path)
                builder.build_all()

            except Exception as e:
                logger.error(f"Failed to build relationships from {config_path}: {e}")
                logger.exception(e)


    logger.info("")
    logger.info("=" * 60)
    logger.info("World creation complete!")
    logger.info(f"Geography: {len(world.geography.get_all_units())} units")
    logger.info(f"Venues: {len(world.venues.get_all_venues_list())} venues across {len(venues.get_venue_types())} types")
    logger.info(f"Population: {len(world.population.get_all_people()):,} people")
    logger.info("=" * 60)

    # Export venue allocations
    #export_venue_allocations(world)

    # Export calendar events / catchment rules sidecars (for JUNE2)
    if fairs_config.get("enabled", True):
        calendar_events_df, catchment_rules_df = calendar_event_registry.to_dataframes()
        calendar_events_df.to_csv("calendar_events.csv", index=False)
        catchment_rules_df.to_csv("calendar_event_catchment_rules.csv", index=False)
        logger.info(
            f"fairs: exported {len(calendar_events_df)} calendar_events, "
            f"{len(catchment_rules_df)} catchment_rule rows."
        )

    # Export people data
    #export_people(world)

    # Export world to HDF5 for C++ simulation
    output_config = config.get("output", {})
    world.export_to_hdf5(
        output_config.get("hdf5_file", "world_state_medieval.h5"),
        config_file=output_config.get(
            "serialization_config_file",
            "../my_may/world_specific_code/MedievalYaml/yaml/serialization_config.yaml",
        ),
    )

    return world


if __name__ == "__main__":
    profiler = cProfile.Profile()
    profiler.enable()

    world = main()

    try:
        profiler.disable()
        stats = pstats.Stats(profiler).sort_stats('cumulative')
        profile_filename = 'medieval_simulation_profile.stats'
        stats.dump_stats(profile_filename)
        logger.info(f"Performance profiling data saved to {profile_filename}")
    except Exception as e:
        logger.error(f"Failed to save profiling data: {e}")
