# PRD: Dynamic catchment-rule resolution for Fairs (supersedes PRD_fairs.md's storage model)

## Problem

`PRD_fairs.md`'s design (per-person `Subset` membership + `activity_map` entries for every (person, Fair-band, Feast) triple) does not scale to the full-England build:

- ~4,656 surviving feasts across ~1,737 unique venue locations, 30km catchment radius, ~4.75M people → ~935M (person, activity) pairs.
- Estimated **+18-20GB** on a world `.h5` that is currently ~300MB.
- World-build time/memory in `fair_assignment.py` blows up because catchment is recomputed per-feast (not cached per-venue) and every person in catchment is walked in pure Python, including a per-call guest-house-list rebuild and a JUNE-side O(k) linear scan on every `add_to_subset`.

This PRD replaces the storage-heavy design with one that resolves Fair attendance and accommodation **dynamically at JUNE2 simulation runtime**, from a small geography-keyed rule table, instead of baking per-person membership into the world file.

## Decisions (from interview)

1. **New concept, not a Subset.** `Subset` (JUNE2 `CONTEXT.md`) is pre-baked at world-build time and never modified during a run — that invariant stays true for every other Venue in the system. Fair attendance gets a new concept: **Catchment rule**.
2. **Catchment rule is fair-scoped**, not venue-scoped: each rule belongs to one `CalendarEvent` (one Fair occurrence × one band), not shared wholesale across every Fair hosted at a venue. This leaves room for per-Fair popularity/road-network differences later.
3. **Two bands per Fair occurrence, each its own `CalendarEvent`/hop** (day-trip, lodging) — "one mechanism, applied twice" rather than a single event encoding two behaviours.
4. **MAY precomputes catchment geometry** (not JUNE2 at load time): future catchment logic may depend on road-network distance or per-fair popularity, neither of which reduces to "radius from a JUNE2-loaded lat/lon," so the geo_unit-set computation must stay in Python/MAY, just done once per venue/band instead of once per feast.
5. **Registry lives in sidecar CSVs, not the `.h5`** — mirrors the existing `CalendarEventLoader` pattern (calendar events are already loaded from a separate CSV, never serialized into the world file). Venue cross-referencing for exploration tooling is done by filtering the registry on `venue_id`, not by adding a reverse-link to `Venue.properties` (JUNE2's loader silently discards list-valued venue properties today — see Risks).
6. **Two constant, reused schedule types** (`Fair_day_trip`, `Fair_lodging`), shared by every Fair forever — not one schedule type per Fair or per duration. Matches ADR 0002's reasoning for `Fair_accommodation` (avoid sprawling the policy-addressable/schedule-type budget).
7. **Duration handled by looping a 1-day schedule `duration_days` times**, not by minting a schedule type per distinct duration (23 distinct `Fair_Duration_Days` values exist today, 1-42 days — an enumeration that breaks on new data). Both bands loop.
8. **Guest-house selection is deterministic, not stored**: `SplitMix64(person_id, calendar_event_id)` picks an index into the hosting geo_unit's guest-house list, same RNG pattern as the existing compliance roll (`calendar_event.cpp:92-94`). No guest-house assignment is ever written to disk.

## Goals

- Reduce the additional `.h5` footprint for fairs from ~18-20GB to effectively zero (registry lives outside the `.h5`; the only `.h5` change is the existing tiny Fair-Venue-per-hosting-geo_unit creation, already cheap).
- Eliminate the MAY-side build-time/memory blowup: catchment computed once per (venue, band), at geo_unit granularity (~1,737 venues × ~428 geo_units ≈ tens of thousands of operations), not once per (feast, person) (~935M operations).
- Make attendee/venue resolution for fairs fully dynamic at JUNE2 runtime, via `WorldState::people_by_geo_unit` (already exists, `world_state.h:212`) — no person ever carries a stored Fair-related `activity_map` entry.
- Keep the `CatchmentRule` schema generalized to N bands (not hardcoded to 2), so future road-network-distance or per-fair-popularity logic is a data change, not a schema change.

## Non-goals

- Implementing road-network-distance or popularity-weighted catchment logic now — the schema must support it later (arbitrary geo_unit sets, fair-scoped), but this PRD ships the existing radius/day-trip/lodging behaviour only.
- Fixing JUNE2's venue-properties list/JSON round-trip bug (`domain_loader_internals.cpp`, silently discards list-valued properties) — real bug, unrelated scope, file separately.
- Per-venue radius configuration (still two global constants, `day_trip_radius_km`/`catchment_radius_km`, matching today's defaults).
- Capacity/date-conflict checking on guest-houses (unchanged from existing behaviour/PRD_fairs.md).

## Design

### Data flow

```
fairs_dates.csv (input, unchanged)
  → fair_assignment.py (rewritten):
      - one Venue per hosting geo_unit (unchanged from PRD_fairs.md)
      - per (hosting_geo_unit, band) catchment computed ONCE, reused for every
        feast hosted there that uses that band's logic
  → calendar_events.csv  (sidecar, alongside the .h5 — extends existing
      CalendarEventLoader schema)
  → catchment_rules.csv  (new sidecar, long-format)
```

`calendar_events.csv` columns: `calendar_event_id, date, schedule_name, venue_id, catchment_rule_id, duration_days, compliance_rate, category`. (`subset_index` from the old schema is dropped — no Subset.) `schedule_name` is one of the two constants (`Fair_day_trip`, `Fair_lodging`).

`catchment_rules.csv` columns (long format, one row per geo_unit membership): `catchment_rule_id, geo_unit_id`.

A Fair occurrence with 2 bands produces 2 rows in `calendar_events.csv` (same `date`, same `venue_id`, different `schedule_name`/`catchment_rule_id`) and 2 rule-id groups of rows in `catchment_rules.csv`.

### JUNE2 runtime resolution

Replaces `CalendarEventManager::attendeesForEvent`'s membership-row scan (`calendar_event.cpp:37-60`) with a geography-driven path for events that carry a `catchment_rule_id`:

1. On trigger day, for each due event: look up its `CatchmentRule`'s geo_unit list, gather attendees via `people_by_geo_unit[gu]` for each geo_unit in the list.
2. For each attendee not already mid-hop (existing collision check, unchanged): roll compliance (existing `SplitMix64(base_seed, person_id, event_id)` pattern, unchanged), then hop onto the event's schedule type and set `hop_repeats_remaining = duration_days` (new field, see below).
3. Venue resolution: `Fair_day_trip` always resolves to the event's `venue_id` directly (no ambiguity — the active event IS the venue). `Fair_lodging` resolves to a guest-house picked by `SplitMix64(person_id, calendar_event_id)` indexing into the hosting geo_unit's (pre-cached at load time, stable-ordered) guest-house list.
4. This is additive to `CalendarEventManager`, not a replacement of the existing membership-field-scan path — fairs are the only current consumer, but the mechanism's docstring states it's meant to stay generic, so the old path stays available for any future non-geographic calendar-event consumer.

Per the earlier runtime-cost estimate: ~428 geo_unit lookups + ~103k person-id copies per event, ~4,656 events total ⇒ low-single-digit seconds of extra CPU across an entire simulation run, negligible next to a multi-day run, and avoids the `.h5` load-time cost of deserializing tens of GB at startup.

### Schedule duration looping (delegate to implementing agent)

Today a hop ends unconditionally once `temp_slot_progress >= flat_slots.size()` (`activity_manager.cpp:162-196`). Needs:
- New `Person::hop_repeats_remaining` (`int16_t`), set from the triggering `CalendarEvent::duration_days` at hop start.
- New `CalendarEvent::duration_days` field, sourced from `Fair_Duration_Days` (or carried on the registry row).
- Hop-completion check changed: on exhausting `flat_slots`, decrement `hop_repeats_remaining`; if still > 0, reset `temp_slot_progress = 0` and stay hopped; only return to `return_schedule_id` once `hop_repeats_remaining` reaches 0.
- Both `Fair_day_trip` and `Fair_lodging` loop identically.

This was explicitly scoped during the interview as an implementation task to hand off, not a design fork to resolve further here.

### Determinism notes (delegate to implementing agent)

- The hosting geo_unit's guest-house candidate list must have a stable, run-independent ordering (e.g. sorted by `venue_id`) so the same `SplitMix64` index always names the same physical guest-house across runs/checkpoints.
- Existing collision handling (`hopped_schedule_id != -1` ⇒ skip, `skipped_collision` stat) is unchanged and already covers a person being in catchment of two different same-day Fairs.

## Implementation surface

- **MAY** (`world_specific_code/MedievalYaml/fair_assignment.py`): rewrite `load_fair_venues` to stop calling `add_to_subset`/`select_guest_house` per person. Instead, per hosting geo_unit, compute the day-trip and lodging geo_unit-id sets once (reusing the existing `cKDTree`/haversine helpers), and for every surviving feast emit 2 rows into `calendar_events.csv` + the corresponding rule rows into `catchment_rules.csv`. `select_guest_house` and its Subset-based logic in `travel_assignment.py` are unaffected (still used for non-Fair travel lodging) — only the Fair-specific call site is removed.
- **JUNE2**:
  - `include/epidemiology/calendar_event.h`/`.cpp`: add `CatchmentRule` struct/loader, `duration_days` on `CalendarEvent`, the geography-driven `attendeesForEvent` path.
  - New loader analogous to `CalendarEventLoader` for `catchment_rules.csv`.
  - `include/core/types.h`: add `Person::hop_repeats_remaining`.
  - `src/activity/activity_manager.cpp`: hop-completion loop-vs-return logic (lines ~162-196).
  - `tests/test_calendar_event_manager.cpp`: extend for geography-driven attendee resolution and multi-day looping.
- **Docs**: `docs/CONTEXT.md` (JUNE2) already updated with the **Catchment rule** term during this interview; its `Fair`/`Relationships` sections still describe the pre-this-PRD design and need a follow-up pass once implementation lands. `docs/PRD_fairs.md` (MedievalYaml) is superseded by this document for storage/resolution mechanics — its Venue/Feast/catchment-radius *language* is unaffected.

## Risks / flagged issues

- JUNE2's venue-properties loader silently discards list-valued properties (`domain_loader_internals.cpp`, rejects strings starting with `[`/`{`). Not blocking this PRD (we avoided depending on it), but worth its own bug ticket.
- `CatchmentRule` row counts stay geo_unit-scale (tens of thousands) even generalized to N bands; if a future popularity model wants per-geo_unit *continuous* weights rather than discrete bands, that's a schema change beyond this PRD's `compliance_rate`-per-band approach.

## Verification

- Run `create_world_medieval_updated.py` end-to-end on the full England geography with fairs enabled; confirm it completes without the build-time/memory blowup, and that `world_state_medieval_with_fairs.h5` size is within noise of a fairs-disabled build.
- Inspect `calendar_events.csv`/`catchment_rules.csv` for a known multi-feast venue (e.g. HARTLEPOOL per `PRD_fairs.md`'s existing spot-check) — expect one `venue_id`, multiple `calendar_event_id`s, each with its own `catchment_rule_id`.
- JUNE2: extend `test_calendar_event_manager.cpp` to assert attendee lists match `people_by_geo_unit` membership for a synthetic catchment rule, and that a multi-day fair correctly loops `hop_repeats_remaining` before returning a person to their original schedule.

## Open questions

- Exact `CatchmentRule`/`calendar_events.csv` column types and the guest-house-list caching mechanism are left to the implementing agent — confirm no further design review is wanted on those before work starts.
- Should `fair_allocations.csv` (the old export named in `config.yaml`'s `fairs.export_file`) be renamed/repointed to `calendar_events.csv`, or kept as an additional human-readable summary alongside it?
- Does any existing JUNE2 policy/override logic (`PolicyManager`) need to target `Fair_day_trip`/`Fair_lodging` specifically (e.g. quarantine suppressing fair attendance) — out of scope unless flagged now?
