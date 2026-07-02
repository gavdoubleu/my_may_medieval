from calendar_event_registry import CalendarEventRegistry


def test_add_event_mints_sequential_calendar_event_id_and_records_it():
    registry = CalendarEventRegistry()

    calendar_event_id = registry.add_event(
        date="1348-07-15",
        schedule_name="Fair_day_trip",
        hosting_geo_unit_id=42,
        venue_type_name="fair",
        duration_days=3,
        compliance_rate=0.9,
        category="fair",
        geo_unit_ids=["GU1", "GU2"],
    )

    assert calendar_event_id == 0

    calendar_events_df, _ = registry.to_dataframes()
    row = calendar_events_df.iloc[0]
    assert row["calendar_event_id"] == 0
    assert row["date"] == "1348-07-15"
    assert row["schedule_name"] == "Fair_day_trip"
    assert row["hosting_geo_unit_id"] == 42
    assert row["venue_type_name"] == "fair"
    assert row["duration_days"] == 3
    assert row["compliance_rate"] == 0.9
    assert row["category"] == "fair"


def test_geo_unit_ids_recorded_under_the_events_catchment_rule_id():
    registry = CalendarEventRegistry()

    calendar_event_id = registry.add_event(
        date="1348-07-15",
        schedule_name="Fair_day_trip",
        hosting_geo_unit_id=42,
        venue_type_name="fair",
        duration_days=3,
        compliance_rate=0.9,
        category="fair",
        geo_unit_ids=["GU1", "GU2"],
    )

    calendar_events_df, catchment_rules_df = registry.to_dataframes()
    catchment_rule_id = calendar_events_df.iloc[0]["catchment_rule_id"]

    rule_geo_units = set(
        catchment_rules_df[catchment_rules_df["catchment_rule_id"] == catchment_rule_id]["geo_unit_id"]
    )
    assert rule_geo_units == {"GU1", "GU2"}


def test_repeated_calls_mint_unique_ids_even_with_identical_geo_unit_ids():
    """Two bands of the same fair occurrence both reuse the same geo_unit set
    computation upstream, but each must still get its own catchment_rule_id
    so a future per-event tweak to one band never silently affects the other."""
    registry = CalendarEventRegistry()

    day_trip_event_id = registry.add_event(
        date="1348-07-15", schedule_name="Fair_day_trip", hosting_geo_unit_id=1, venue_type_name="fair",
        duration_days=3, compliance_rate=0.9, category="fair",
        geo_unit_ids=["GU1", "GU2"],
    )
    lodging_event_id = registry.add_event(
        date="1348-07-15", schedule_name="Fair_lodging", hosting_geo_unit_id=1, venue_type_name="guest_house",
        duration_days=3, compliance_rate=0.9, category="fair",
        geo_unit_ids=["GU1", "GU2"],
    )

    assert day_trip_event_id != lodging_event_id

    calendar_events_df, catchment_rules_df = registry.to_dataframes()
    assert len(calendar_events_df) == 2
    assert calendar_events_df["calendar_event_id"].nunique() == 2
    assert calendar_events_df["catchment_rule_id"].nunique() == 2

    day_trip_rule_id = calendar_events_df.set_index("calendar_event_id").loc[day_trip_event_id, "catchment_rule_id"]
    lodging_rule_id = calendar_events_df.set_index("calendar_event_id").loc[lodging_event_id, "catchment_rule_id"]

    day_trip_geo_units = set(catchment_rules_df[catchment_rules_df["catchment_rule_id"] == day_trip_rule_id]["geo_unit_id"])
    lodging_geo_units = set(catchment_rules_df[catchment_rules_df["catchment_rule_id"] == lodging_rule_id]["geo_unit_id"])
    assert day_trip_geo_units == {"GU1", "GU2"}
    assert lodging_geo_units == {"GU1", "GU2"}
