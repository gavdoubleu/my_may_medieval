---
title: How are religious residents created on top of the population?
type: grilling (HITL)
status: closed
assignee: claude
blocked_by: [05]
---
## Question

Decided: the religious were exempt from the Lay Subsidy, so they are ADDED to the demography, not carved from it. The current mechanism (commit ba445f6, first step of `allocation_strategy.yaml`) allocates existing people aged 12+ into monastic_house slots. Decide:
- how the extra people are created, e.g. adding demography rows/columns before population load, or creating them after;
- their age distribution;
- where `male_residents`/`female_residents` counts come from;
- how isolated `R…` geo_units get a population of only their religious.

Added by [How do people attend their parish church?](03-church-attendance-by-parish.md): every person living in a monastic_house gets a person attribute marking them as religious (e.g. `religious: True`), so they can be filtered later.

## Resolution

- **Create after population**: new `religious_residents.py`, run right after `World(...)` (after households, before fairs). It builds `Person`s per house, `add_people()`, and places them as `residence` / subset `resident` in their monastic_house. Remove step 0 ("Religious residents to monastic houses") from `allocation_strategy.yaml`. Rejected: adding them to the demography CSVs (step 0 would pull random lay people, so the religious would get the lay age profile).
- **Counts**: `male_residents`/`female_residents` from `religious_residences.csv` (Knowles-based `n1348_imputed`); 13,947 in total (11,011 men, 2,936 women).
- **Zero-resident houses dropped** (19, mostly founded after 1348, e.g. London Charterhouse 1371, Mount Grace 1398) in `build_religious_residence_venues.py`; their R units are never minted, R ids are renumbered (~138 remain).
- **Age**: sampled from the national lay age distribution of the same sex, built from the **full** demography CSVs (independent of the filter), ages ≥ **10** (configurable).
- **R units**: no demography rows, so their population is only their religious.
- **Flags**: `properties['religious'] = True` and `properties['monastic_order']` (copied from the venue) on each religious person; both added to `serialization_config.yaml` `people.properties`.
- **Participation**: excluded from travel, sailing, lords land and workplace attributes (filter on `religious`). Included in church, markets, fairs, social networks and social visits.
- **Filter**: a house whose geo_unit isn't loaded is skipped, with a count logged.
- Implementation ticketed: [Implement religious_residents.py](12-implement-religious-residents.md).
