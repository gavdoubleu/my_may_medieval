---
title: Allocate one priest per parish church
type: task (AFK)
status: closed
assignee: claude
blocked_by: [02]
---
## Question

Decided: one adult man per parish church, drawn from the church settlement, moves out of his household and lives at the church. This makes `church` a residence (`is_residence`) with a `priest` subset. Implement it and decide when in the pipeline it runs (before households? before church attendance?). Check what happens to the household he leaves, and what to do when the settlement has no eligible man.

## Resolution

- New `priest_allocation.py` (`allocate_priests`), called in `create_world_medieval_updated.py` right after `create_religious_residents`, so after households and before fairs, guest houses, travel, lands and church attendance ([Implement church_assignment.py](11-implement-church-assignment.md)).
- Candidate: household man aged ≥ `priests.min_age` (new `config.yaml` block, default 24, canonical age for ordination since Vienne 1311), not `religious`, not already a priest. Unpartnered men (no `cohabiting_couple`) are preferred; random pick.
- Search order: church settlement → other loaded settlements of the same Parish (`settlement_parish_churches.csv`), nearest first; a man from elsewhere moves geo_unit to the church settlement. None found → new man created on top, age from the national male distribution ≥ min_age.
- Household left: he leaves his subset; empty subsets are dropped; an emptied household venue is removed (`remove_venue`). A partnered priest's `cohabiting_couple` is cleared on both sides.
- Priest: `residence` activity at the church, subset `priest`, `priest=True` (added to `serialization_config.yaml`). `church` is now `is_residence: true` in `venues_config.yaml`. `lords_land_assignment.py` skips priests; travel/sailing need no change (they draw from households).
- Tests: `tests/test_priest_allocation.py` (5); 28/28 pass.
- Integration check (scratch, new MAY API, Huntingdonshire + Rutland, households from a **synthetic** S-keyed household file): 152 churches → 152 priests, all from the church settlement, 0 created; 12 left a partner; 90 single-man households removed (17,913 → 17,823); ages 24–71, median 37; no one without a residence.
- **Found:** `data/households/household_comp_simple.csv` is TEMP-keyed; household allocation raises under S ids ("188 MBD_Temp_ID(s) … have no household data row"). Noted on [Check lords land and household steps under S-ids](08-check-lords-land-households.md).
