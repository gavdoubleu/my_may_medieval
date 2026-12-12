---
title: Check lords land and household steps under S-ids
type: task (AFK)
status: open
assignee:
blocked_by: [13]
---
## Question

Run the world build on a small county filter with the new geography and population. Confirm that `lords_land_assignment.py`, household allocation (`data/households/*`) and the venue pipeline have no hidden TEMP or old-geography assumptions. List any breakages found.

## Context

- Known breakage (from [Allocate one priest per parish church](07-allocate-priests.md)): `data/households/household_comp_simple.csv` is TEMP-keyed (19,710 TEMP rows), so `residence_allocation` raises for S and R units. Needs an S-keyed household composition file (and zero/none rows or exclusion for `R…` units). A synthetic one (households ≈ pop/4, national split) is in the scratch check, not the repo.
