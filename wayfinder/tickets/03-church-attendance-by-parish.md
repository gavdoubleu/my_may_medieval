---
title: How do people attend their parish church?
type: grilling (HITL)
status: closed
assignee: claude
blocked_by: [02]
---
## Question

`church_distributor.yaml` currently assigns people to a church in their own geo_unit. Parish churches stand in only one settlement per Parish, so most settlements have none. How should people be mapped to their parish church via `settlement_parish_churches.csv` (settlement → parish_id → church)? Options: a custom assignment script, a distributor that uses a lookup column, or something else. Also decide how isolated religious-house geo_units attend church.
## Resolution

- **Custom script** `church_assignment.py` (pattern of `market_assignment.py`), called from `create_world_medieval_updated.py`; drop `church_distributor.yaml` step from `config.yaml`. Rejected: Parish hierarchy level (parishes cross Lay Subsidy counties; 39 WR settlements in ER parishes), distributor `match_attributes` (9420 categorical rules, still geo-filtered).
- Mapping: geo_unit → `parish_id` (`settlement_parish_churches.csv`) → church venue with that `parish_id` property.
- **Everyone attends**: all ages, all residence types, monastic_house residents included.
- `R…` geo_units: parish of nearest settlement (same rule as County), resolved when minted (ticket 05) and written as a `parish_id` lookup row.
- Church venue not loaded (regional filter): skip person, log count; no nearest-church fallback. Full-England build expected, so moot in practice.
- Keys unchanged: `activity_map_key: church`, `subset_key: visitor`.
- Implementation ticketed: [Implement church_assignment.py](11-implement-church-assignment.md).
