---
title: Rebuild large_geo_units.csv guest-house counts for S-ids
type: task (AFK)
status: open
assignee:
blocked_by: [04, 10]
---
## Question

`data/large_geo_units.csv` (`MBD_Temp_ID`, `Num_guest_houses`) feeds `convert_to_guest_houses`. Rekey it to `S…` ids using the TEMP→S lookup from the remap ticket, then recompute `Num_guest_houses` as S population ÷ 600 (original rule). Also rename the `MBD_Temp_ID` column if the decision calls for it.
