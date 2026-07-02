# calendar_events.csv / calendar_event_catchment_rules.csv format

## `calendar_events.csv`

One row = one geography-resolved event (e.g. one fair band: day-trip or lodging).

| column | meaning |
|---|---|
| `calendar_event_id` | unique row ID |
| `date` | trigger date |
| `schedule_name` | hop type, e.g. `Fair_day_trip`, `Fair_lodging` |
| `hosting_geo_unit_id` | geo_unit (global integer `id`) where the destination venue is resolved; shared by every band row of the same feast (day-trip and lodging both point at the fair's hosting geo_unit) |
| `venue_type_name` | venue type to resolve in `hosting_geo_unit_id` at runtime via `WorldState::getVenuesInGeoUnit(hosting_geo_unit_id, venue_type_name)` — `"fair"` for day-trip rows, `"guest_house"` for lodging rows. Candidate venues are then hashed onto attendees (SplitMix64/mix_seed) — no baked `venue_id` |
| `catchment_rule_id` | FK → `calendar_event_catchment_rules.csv` |
| `duration_days` | hop length; loop schedule this many times before returning |
| `compliance_rate` | fraction of catchment expected to attend (rolled per-person at runtime) |
| `category` | event type, e.g. `fair` |

## `calendar_event_catchment_rules.csv`

Long format, one row per `(catchment_rule_id, geo_unit_id)`. `geo_unit_id` is the geo_unit's global integer `id` (not its string `name`). At runtime: people in any `geo_unit_id` under a rule are the attendee pool for that rule's `calendar_event`. Each event has its own `catchment_rule_id` (not shared/deduped across events, even if geo_unit lists are identical).
