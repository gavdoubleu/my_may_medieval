# MedievalYaml

World-building config for a medieval-England JUNE simulation: turns raw historical CSVs (population, geography, fairs, travel) into `Venue`/`Subset` allocations the JUNE runtime consumes.

## Language

**Fair**:
A physical gathering location, represented as one `Venue` (`venue_type="fair"`) per hosting geo_unit. A geo_unit with several fair sites still gets a single Fair venue.
_Avoid_: Market (markets_and_fairs.csv covers both, but only fairs are modelled here), Venue (too generic).

**Feast**:
One surviving row of `fairs_dates.csv` — a specific feast-day event at a Fair, identified by a minted `feast_id`. A feast recurring across years (e.g. 1348 and 1349) is two separate feasts, each with its own `feast_id` and `Subset`.
_Avoid_: Fair (a Fair is the venue; a Feast is one dated occurrence at it).

**Hosting geo_unit**:
The geo_unit (`MBD_Temp_ID`) nearest to a fair's raw lat/lon — the anchor for the Fair venue, the catchment-radius query, and the guest-house search.

**Catchment radius**:
Configurable max distance (default 30km) within which a person is allocated to a Feast's `Fair` activity.

**Day-trip band / overnight band**:
Catchment split at `day_trip_radius_km` (default 5km): people inside it attend only (`Fair` activity); people in 5–30km also get a `Fair_accommodation` activity at a guest-house.

**Guest house**:
A household selected to host travellers/fair-lodgers, represented as its own `Venue` (`venue_type="guest_house"`) — the host family's residents are migrated into it (subsets + activity_map) and the original `household` Venue is deleted, so the family and their guests share one Venue and can mix socially.
_Avoid_: `properties['guest_house']` flag on a `household` Venue (superseded 2026-06-25 — `venue_type` now carries this meaning so JUNE2 can filter venues by type directly).

Provisioned by two independent, coexisting mechanisms (`fair_assignment.py`/`travel_assignment.py`):
- **Fair-driven**: one guest house per ~10 residents in a fair's lodging band (`ceil(lodging-band headcount / 10)`), capped at `floor(0.5 * hosting geo_unit's household count)`, converted from households in the hosting geo_unit itself. Sized and provisioned once per hosting geo_unit (not once per feast), the first time that host's lodging band is processed.
- **Travel-driven**: `convert_to_guest_houses` converts households per `large_geo_units_csv` (`Num_guest_houses` column), for travel/sailing waypoint geo_units unrelated to fairs.
Fair-driven provisioning always runs first; travel-driven provisioning skips any geo_unit that already has guest_house venues entirely (no top-up), since the two purposes (fair lodging vs travel-route stops) don't need to be reconciled into one combined cap.

**Parish church**:
A church `Venue` (`venue_type="church"`), one per Parish, standing in its Church settlement. Every resident of every Settlement in the Parish attends it, whatever their age or residence, the religious included.
_Avoid_: church (unqualified); "local church" (the old one-per-geo_unit churches).

**Religious**:
A person living in a Monastic house (monk, nun, canon, friar). Added on top of the Lay Subsidy population, since the religious were exempt from it.

**Monastic house**:
A religious house (monastery, priory, nunnery, friary) standing in 1348, represented as a residence `Venue` (`venue_type="monastic_house"`). It is home and workplace to its Religious, and to no one else. Houses with no residents in 1348 (later foundations) are not modelled.

## Relationships

- A **Fair** Venue hosts one or more **Feasts**, each with its own `Subset` (`subset_key='attendee'`, `activity_type=f'Fair_{feast_id}'`).
- A **Feast** has exactly one **hosting geo_unit**.
- People in the overnight band get a second `Subset` at a guest-house **Venue**, tied to the same `feast_id`.

**Catchment rule**:
A geography-keyed, fair-scoped (one per `CalendarEvent`, not shared venue-wide) rule resolved dynamically at JUNE2 runtime, replacing the per-person `Subset`/`activity_map` storage model. Lives in `calendar_event_catchment_rules.csv` (sidecar, long-format: `catchment_rule_id, geo_unit_id`), never serialised into the `.h5`.
_Avoid_: catchment_rules.csv (PRD's original sidecar name — renamed for clarity once it sits alongside other generated files).

**Band**:
One ring of a catchment (e.g. day-trip 0–5km, lodging 5–30km, exclusive — no overlap), each its own `CalendarEvent`/hop with its own `catchment_rule_id`. Which geo_units fall in which band is fair-specific logic (`fair_assignment.py`) — the generic calendar-event writer just takes a pre-computed geo_unit_id list per rule, with no opinion on how it was partitioned.

## Flagged ambiguities

- The original `docs/PRD_fairs.md` keyed `Venue` by exact (lat,lon); this was superseded (2026-06-23) in favour of keying by hosting geo_unit — see plan note in that doc's revision.
- `docs/PRD_fairs_dynamic_catchment.md` superseded `PRD_fairs.md`'s storage model (2026-06-24): no more per-person `Subset`/`activity_map` for fairs — resolved dynamically at JUNE2 runtime from `calendar_events.csv`/`calendar_event_catchment_rules.csv` sidecars instead.
