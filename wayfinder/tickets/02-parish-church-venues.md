---
title: Build parish church venues from parish_churches.csv
type: task (AFK)
status: closed
assignee: claude
blocked_by: []
---
## Question

Regenerate `data/venues/churches.csv` (old file is TEMP-keyed, one per geo_unit) from `data/parish_churches/parish_churches.csv`: one venue per Parish, `geo_unit = S{church_settlement_id:06d}`, name, lat/lon, `parish_id`. Confirm `data/parish_churches/` matches `~/Documents/Black_Death/Churches/output`. Record the venue count and any church settlement missing from the hierarchy.
## Resolution

- `data/parish_churches/` byte-identical to `~/Documents/Black_Death/Churches/output` (parish_churches, settlement_parish_churches, homonym_review).
- New `build_parish_church_venues.py` regenerates `data/venues/churches.csv` (old TEMP-keyed file, 20,158 rows, replaced; still in git history).
- Columns: `geo_unit` (`S{church_settlement_id:06d}`), `name` (parish name), `latitude`, `longitude`, `parish_id`. VenueManager keeps extra columns as properties, so `parish_id` is a venue property. Existing `church` entry in `venues_config.yaml` unchanged.
- **9420 venues**, one per Parish (8091 `name_match`, 1329 `max_taxpayers`). 0 church settlements missing from `hierarchy.csv`; no geo_unit hosts >1 church. Script raises if any go missing.
- For ticket 03: `settlement_parish_churches.csv` maps all 20,595 settlements to exactly one `parish_id` (no nulls).
