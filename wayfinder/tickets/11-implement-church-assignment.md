---
title: Implement church_assignment.py
type: task (AFK)
status: open
assignee:
blocked_by: [12]
---
## Question

Implement per [How do people attend their parish church?](03-church-attendance-by-parish.md): new `church_assignment.py` gives every resident (all ages, all residence types) the `church` activity, subset `visitor`, at the church venue whose `parish_id` matches their geo_unit's parish in `data/parish_churches/settlement_parish_churches.csv`. Accept the extra geo_unit → `parish_id` lookup for `R…` geo_units, `data/parish_churches/minted_geo_unit_parishes.csv` (from [Place religious houses in or beside settlements](05-religious-houses-to-settlements.md)). Skip + log people whose church is not loaded. Wire into `create_world_medieval_updated.py`, remove the `church_distributor.yaml` step from `config.yaml`, add tests. Record attendee count and any geo_unit with no parish.
