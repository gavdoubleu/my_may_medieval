---
title: Swap in updated markets and fairs data
type: task (AFK)
status: closed
assignee: claude
blocked_by: []
---
## Question

Copy `Market_towns.csv` and `fairs_dates.csv` from `~/Documents/Black_Death/Markets` into `data/`. Check that `market_assignment.py` and `fair_assignment.py` still place venues on the right `S…` geo_unit. Both now carry `settlement_id`, so decide whether to key by `S{settlement_id:06d}` directly instead of a nearest-lat/lon lookup. Record the venue counts and any unmatched rows.

## Resolution

- Copied `Market_towns.csv` → `data/Market_towns.csv` and `fairs_dates.csv` → `data/markets_and_fairs/fairs_dates.csv` (now 1348–1352, 11,520 rows, both carry `settlement_id`).
- **Decision:** key hosting geo_unit by `S{settlement_id:06d}` directly. Rows with null `settlement_id` (no Lay Subsidy settlement within 500 m, e.g. untaxed/palatinate places) fall back to nearest loaded geo_unit within the old radius (markets 10 km, fairs 15 km). A `settlement_id` whose geo_unit is not loaded (filtered world) is out-of-region, not snapped to a neighbour.
- Shared logic: `hosting_geo_unit.py` (`HostingGeoUnitResolver`), used by `market_assignment.py` and `fair_assignment.py`. Logs now split counts by settlement_id / nearest. Tests added (14 pass).
- Old nearest lookup agreed with `settlement_id` for 2031/2043 market and 10395/10460 fair rows; every `settlement_id` exists in `data/geography_lay_subsidies`.
- Full-England counts (dry run on real geography, fake people):
  - Markets: 2242 rows → 1896 venues; 2239 allocated (2043 by settlement_id, 196 by nearest).
  - Fairs: 10130/11520 rows have a feast date → 1579 venues, 20260 calendar events; 9225 by settlement_id, 905 by nearest, 0 out-of-region.
- Unmatched: markets LONGTOWN (Herefs, coords 52.83,-4.49 in Irish Sea) and EXMOUTH (Devon, coords 57.16,-3.65 in Scotland) skipped as out-of-region (bad source coords); LOTHINGLAND (Suffolk) has no coords. Fix belongs upstream in `~/Documents/Black_Death/Markets`.
