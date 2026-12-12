---
title: Remap travel and sailing data from TEMP to S ids
type: task (AFK)
status: open
assignee:
blocked_by: [04]
---
## Question

Implement remap per the travel/sailing approach ticket for `data/travel/paths_names_full.json`, `paths_names_ports.json`, `port_manor_map.csv` (and any other TEMP-keyed travel file): each TEMP id → nearest `S…`; the 63 large towns → most populous `S…` within 3 km, wherever they appear; drop consecutive repeat stops. Write a TEMP→S lookup CSV with distances for audit. Check `travel_assignment.py` runs on the remapped files. Record counts of remapped ids, overrides, collapsed stops.
