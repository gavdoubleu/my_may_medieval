import pandas as pd


class CalendarEventRegistry:
    """
    Accumulates calendar_events.csv / calendar_event_catchment_rules.csv rows.

    Purely bookkeeping: callers compute their own geo_unit_ids however they
    like (radius bands, travel-route weighting, ...) and just hand the
    resulting list in. Mints calendar_event_id/catchment_rule_id so IDs stay
    globally unique across every caller sharing one registry instance.
    """

    def __init__(self):
        self._next_calendar_event_id = 0
        self._calendar_event_rows = []
        self._catchment_rule_rows = []

    def add_event(
        self,
        date,
        schedule_name: str,
        hosting_geo_unit_id: int,
        venue_type_name: str,
        duration_days: int,
        compliance_rate: float,
        category: str,
        geo_unit_ids: list,
    ) -> int:
        calendar_event_id = self._next_calendar_event_id
        self._next_calendar_event_id += 1

        self._calendar_event_rows.append({
            "calendar_event_id": calendar_event_id,
            "date": date,
            "schedule_name": schedule_name,
            "hosting_geo_unit_id": hosting_geo_unit_id,
            "venue_type_name": venue_type_name,
            "catchment_rule_id": calendar_event_id,
            "duration_days": duration_days,
            "compliance_rate": compliance_rate,
            "category": category,
        })

        for geo_unit_id in geo_unit_ids:
            self._catchment_rule_rows.append({
                "catchment_rule_id": calendar_event_id,
                "geo_unit_id": geo_unit_id,
            })

        return calendar_event_id

    def to_dataframes(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        calendar_events_df = pd.DataFrame(self._calendar_event_rows)
        catchment_rules_df = pd.DataFrame(self._catchment_rule_rows)
        return calendar_events_df, catchment_rules_df
