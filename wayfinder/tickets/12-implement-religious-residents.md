---
title: Implement religious_residents.py
type: task (AFK)
status: closed
assignee: claude
blocked_by: []
---
## Question

Implement per [How are religious residents created on top of the population?](06-create-religious-residents.md):
- `build_religious_residence_venues.py`: drop houses with 0 total residents before minting R units; rerun (R ids renumbered; hierarchy/coord/`minted_geo_unit_parishes.csv` regenerated).
- New `religious_residents.py`, called in `create_world_medieval_updated.py` right after `World(...)`, before fairs and before church assignment ([Implement church_assignment.py](11-implement-church-assignment.md)). Per loaded monastic_house: create `male_residents` men and `female_residents` women, ages sampled from the national same-sex lay distribution (full demography CSVs) at age ≥ min_age (config, default 10), `properties religious=True` and `monastic_order`; `add_people()`; `residence` activity at the house, subset `resident`. Skip + log houses not loaded.
- Remove step 0 from `allocation_strategy.yaml`.
- Exclude `religious` people from travel, sailing, lords land and workplace attribute steps.
- Add `religious`, `monastic_order` to `serialization_config.yaml` people properties.
- Tests. Record counts created, skipped, and the resulting R unit count.

## Resolution

- `build_religious_residence_venues.py`: drops 19 zero-resident houses → **798 houses** (659 in S units, 139 beside, **138** R units, R000001–R000138). It also writes all-zero R rows into `population_lay_subsidies/demography_{male,female}.csv`, because MAY raises if a loaded geo_unit has no demography row. Rerun is idempotent. Totals unchanged: 11,011 men, 2,936 women.
- New `religious_residents.py` (`create_religious_residents`): one Person per place; ages from the national same-sex distribution ≥ `religious.min_age` (new `config.yaml` block, default 10); `religious=True`, `monastic_order`; `residence`/`resident` in the house; added to the geo_unit and the population. Called in `create_world_medieval_updated.py` right after `World(...)`. Houses outside the filter are never loaded as venues, so no explicit skip is needed.
- Step 0 removed from `allocation_strategy.yaml`.
- Exclusions: `lords_land_assignment.py` skips `religious`; the three workplace attribute yamls get a categorical `exclude: [true]` filter on `religious`. Travel/sailing needed no change: they only draw from `household` venues.
- `serialization_config.yaml`: `religious` and `monastic_order` added to the people properties.
- Tests: `tests/test_religious_residents.py` plus 2 new tests in `tests/test_build_religious_residence_venues.py`; 23/23 pass.
- Integration check (scratch script, Huntingdonshire + Rutland, new MAY API): 151,392 lay + 183 religious in 11 houses (178 male, 5 female, ages 10–84, median 27); the R units R000027/028/073 hold only their religious (10/16/10); all have a monastic_house residence.
- **Found:** `create_world_medieval_updated.py` no longer runs against MAY `main`. MAY's config-preflight refactor (e1fe183, 2026-12-01) removed `setup_geography`, and MAY now requires a `timeline` with steps. Not fixed here → [Port create_world_medieval_updated.py to MAY preflight API](13-port-world-build-to-preflight-api.md).
