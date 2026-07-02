# Task: add Venue removal + Subset migration to may.geography

## Problem

`venue.type` is treated as immutable after creation:
- `VenueManager` indexes venues by type at `add_venue()` time (`venue_manager.py:53-66`, dicts `venues_by_type_and_id`, `venues_by_type_and_name`, `venues_by_type`). Mutating `venue.type` later leaves it registered under the stale key.
- `may/venue_distributor/filtering.py:163` hardcodes `res_venue.type != 'household'`.
- `Person.activity_map[activity_name][venue_type] = [Subset, ...]` (`person.py:59-66`) keys subsets by the venue's type at registration time; `Venue.add_to_subset` (`venue.py:164-231`) appends into this dict and has no removal counterpart.
- `GeographicalUnit.venues` (`geographical_unit.py:30,39-41`) is a flat list with no remove method.

Need: create a new Venue of a different type, move an existing Venue's residents into it (subsets + activity_map all consistent), delete the old Venue. No safe way to do this today.

## Requested additions

1. `VenueManager.remove_venue(venue)` — mirror of `add_venue`: remove `venue` from `self.venues`, `self.venues_by_type_and_id[venue.type]`, `self.venues_by_type_and_name[venue.type]`, `self.venues_by_type[venue.type]`, and from `venue.geographical_unit.venues`.

2. `Venue.migrate_subsets_to(self, new_venue)` (or free function `migrate_venue_subsets(old_venue, new_venue)`, placement up to you): for every `(subset_key, subset)` in `old_venue.subsets`: set `subset.venue = new_venue`, insert into `new_venue.subsets[subset_key]`; for every member `person` of `subset` and every `activity_name` in `person.activity_map`, if `subset` is in `activity_map[activity_name].get(old_venue.type, [])`, remove it from there (drop the key if list becomes empty) and append it to `activity_map[activity_name].setdefault(new_venue.type, [])`. Clear `old_venue.subsets` after.

## Tests wanted

- Removing a venue makes it absent from `get_venues_by_type`.
- Migrating subsets: all members' `residence_type`/`activity_map` keys move from old type to new type, no stale entries, no duplicates.
- A person with activities at multiple venues (e.g. resident at venue A, guest at venue B) — migrating A only touches A's entries.
