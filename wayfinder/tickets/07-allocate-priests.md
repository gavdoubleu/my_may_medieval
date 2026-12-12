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

- **Revised by user:** priests are created on top of the population rather than taken from households, because the clergy were exempt from the Lay Subsidy (same reasoning as the religious). That removes the household-leaving and no-eligible-man questions. Superseded first version: commit 98785f8.
- `priest_allocation.py` (`create_priests`): one new man per loaded church. His age is sampled from the national lay male distribution ≥ `priests.min_age` (`config.yaml`, default 24, the canonical minimum age for ordination since Vienne 1311). He is placed in the church's geo_unit, has `priest=True`, and has the `residence` activity at the church with subset `priest`. Called in `create_world_medieval_updated.py` right after `create_religious_residents`, so after households.
- `church` is now `is_residence: true` (`venues_config.yaml`). `priest` was added to `serialization_config.yaml`. `lords_land_assignment.py` skips priests. Travel and sailing need no change because they only draw from households.
- Tests: `tests/test_priest_allocation.py` (2); 25/25 pass.
- Integration check (scratch, new MAY API, Huntingdonshire + Rutland, households from a **synthetic** S-keyed file): 152 churches → 152 priests, ages 24–86 (median 36); households unchanged (17,913); no one without a residence.
- **Found:** `data/households/household_comp_simple.csv` is TEMP-keyed, and household allocation raises under S ids. Noted on [Check lords land and household steps under S-ids](08-check-lords-land-households.md).
