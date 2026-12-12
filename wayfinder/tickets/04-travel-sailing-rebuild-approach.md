---
title: Rerun or remap travel and sailing data for S-ids?
type: research (AFK)
status: closed
assignee: claude
blocked_by: []
---
## Question

`data/travel/paths_names_full.json`, `paths_names_ports.json` and `port_manor_map.csv` are keyed by `TEMP…` ids. They were produced by `~/Documents/Black_Death/Road_network` and `~/Documents/Black_Death/Port_network`. Compare two approaches:
(a) rerun those pipelines against the Lay Subsidy settlements;
(b) remap each TEMP id to its nearest `S…` settlement.
For each, give the inputs needed, the effort, the fidelity loss, and how many waypoints would collapse onto the same S-id or exceed X km. Recommend one.

## Resolution

**Recommend (b): remap, don't rerun.** Full findings: `docs/research/travel_sailing_rebuild.md` on branch `research/travel-sailing-rebuild` (commit 68dcce4, unpushed).

- Plain nearest-S: road waypoints median 0.00 km, p95 0.26, max 2.20 km; ports max 0.94 km; `large_geo_units.csv` max 0.57 km. 14 road waypoints collapse onto 7 S ids → 140/3906 paths get consecutive repeat stops; none drop below 2 stops. No port collapses.
- Flaw: Lay Subsidy splits towns, so nearest S is often a suburb (York: nearest 157 people, 9784 at 2.6 km). 16/63 large towns affected. Fix: large towns → most populous S within 3 km (all 63 stay distinct; repeat-stop paths 140 → 18).
- (a) Rerun: road needs new settlement table + regenerated `OD_pairs_names.csv`; 999-person cutoff gives 215 towns (23,005 OD pairs, ~13 h for 20 iterations) vs 63 now — a remodel, separate decision. Port rerun takes seconds but the cutoff also changes major ports.
- `Num_guest_houses` = population ÷ 600 originally; recompute from S populations.
