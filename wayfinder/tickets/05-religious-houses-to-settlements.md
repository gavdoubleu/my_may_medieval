---
title: Place religious houses in or beside settlements
type: task (HITL)
status: closed
assignee: claude
blocked_by: []
---
## Question

Match each house in `~/Documents/Black_Death/Churches/output/religious_residences.csv` (still TEMP-keyed; source `MonasticHousesPlotted.csv`, notebook `Religious_residences.ipynb`) to its nearest Lay Subsidy settlement. Within a threshold the house sits in that settlement. Beyond it the house gets its own geo_unit: minted id `R000001…`, County taken from the nearest settlement, and added to `hierarchy.csv` and `coord_mbd_temp_id.csv`. Show the human the distance distribution and agree the threshold. Output a new `data/venues/religious_residences.csv` and the geography rows.

Added by [How do people attend their parish church?](03-church-attendance-by-parish.md): each minted `R…` geo_unit also takes the `parish_id` of its nearest settlement; output it as a geo_unit → `parish_id` lookup row alongside `settlement_parish_churches.csv`, for church attendance.

## Resolution

- Threshold **1 km** (human-agreed). Distance to nearest settlement: 452 houses within 10 m, 220 at 10 m–1 km, 145 at 1–4.7 km (max Henes 4.7 km); median settlement spacing 1.27 km.
- Script `build_religious_residence_venues.py` (tests `tests/test_build_religious_residence_venues.py`), reads TEMP-keyed source from `~/Documents/Black_Death/Churches/output/religious_residences.csv`.
- Result: 817 houses → 672 in `S…` geo_units, 145 in **144** minted `R000001…R000144` (coincident houses share one: Farne/Farne Island).
- Outputs: `data/venues/religious_residences.csv` (S/R-keyed); R rows appended to `geography_lay_subsidies/hierarchy.csv` + `coord_mbd_temp_id.csv` (20739 rows; rerun replaces R rows, idempotent); `data/parish_churches/minted_geo_unit_parishes.csv` (`geo_unit,parish_id,nearest_geo_unit`). All R units have County + parish_id.
- Source quirk, not fixed: some distinct houses share coords (Esholt/Swine, Studley/Littlemore, St Veep/St Carrok) — geocoding in source.
