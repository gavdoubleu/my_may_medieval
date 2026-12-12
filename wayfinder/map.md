---
label: wayfinder:map
---
# Map: new Medieval world on Lay Subsidy settlements

## Destination

A full-England world `.h5` built by `create_world_medieval_updated.py` from the Lay Subsidy geography/demography (`S…` geo_units). It includes parish churches, updated markets and fairs, rebuilt travel and sailing, religious houses whose religious are added on top of the population, and one priest living at each parish church.

## Notes

- Execution is carried in the map: tickets do the work as well as decide it.
- Tracker is local markdown. Tickets are in `wayfinder/tickets/NN-slug.md`, with frontmatter `type`, `status` (open/closed), `assignee` (claim) and `blocked_by` (ticket numbers). Frontier = open tickets with an empty assignee whose `blocked_by` tickets are all closed. Resolve a ticket by appending `## Resolution`, setting `status: closed` and adding a line below.
- Read `CONTEXT.md` (here, `~/Documents/Black_Death/Churches`, `~/Documents/Black_Death/Markets`) for terms: Settlement, Parish, Parish church, Monastic house.
- `S{settlement_id:06d}` == geo_unit id (e.g. settlement 1632 → `S001632`).
- Sources: `~/Documents/Black_Death/{Churches,Markets,Road_network,Port_network,Demography}`.
- UK English, concise commits (git_commits skill).

## Decisions so far

- Religious residents are added on top of the demography, because the religious were exempt from the Lay Subsidy (charting).
- A religious house outside any settlement gets its own geo_unit, with a minted `R…` id and County taken from the nearest settlement (charting).
- One priest per parish church: a man added on top of the population (clergy exempt from the Lay Subsidy) who lives at the church (charting; revised in [Allocate one priest per parish church](tickets/07-allocate-priests.md)).
- [Swap in updated markets and fairs data](tickets/01-swap-markets-fairs-data.md): markets/fairs keyed by `S{settlement_id:06d}`, nearest-geo_unit fallback for null ids; 1896 market, 1579 fair venues.
- [Rerun or remap travel and sailing data for S-ids?](tickets/04-travel-sailing-rebuild-approach.md): remap TEMP→nearest S, large towns → most populous S within 3 km; no pipeline rerun.
- [Build parish church venues from parish_churches.csv](tickets/02-parish-church-venues.md): `churches.csv` = 9420 venues, one per Parish, at `S{church_settlement_id:06d}`, `parish_id` property; all in hierarchy.
- [How do people attend their parish church?](tickets/03-church-attendance-by-parish.md): custom `church_assignment.py` via geo_unit → `parish_id` → church; everyone attends (incl. religious); `R…` units use nearest settlement's parish; religious get a `religious` attribute.
- [Place religious houses in or beside settlements](tickets/05-religious-houses-to-settlements.md): 1 km threshold; 672 houses in S units, 145 in 144 minted `R…` units (County + parish of nearest S); `build_religious_residence_venues.py`.
- [How are religious residents created on top of the population?](tickets/06-create-religious-residents.md): new people created after households (`religious_residents.py`), ages ≥10 from the national lay profile, `religious` + `monastic_order` props; 0-resident houses dropped; excluded from travel/sailing/lords land/workplace.
- [Implement religious_residents.py](tickets/12-implement-religious-residents.md): 13,947 religious created after households; 798 houses, 138 R units (zero demography rows); world build script stale vs MAY preflight API.
- [Allocate one priest per parish church](tickets/07-allocate-priests.md): `create_priests` after religious: one new man per church, age ≥24 from the national male profile; `church` now a residence, subset `priest`.

## Not yet specified

- Final full-England build: memory and runtime, the `config.yaml` filter, and the serialisation config for new venue/subset types (church residence, priest).
- Whether the old TEMP data (`data/geography`, `data/population`) is deleted or archived once nothing reads it.
- How the minted `R…` geo_units take part in markets, fairs and travel.
- `CONTEXT.md` update for the new terms (priest, R geo_unit).

## Out of scope

- Rerunning Road_network with Lay Subsidy settlements: 215 large towns vs 63, ~13 h; a remodel, not a rekey ([Rerun or remap travel and sailing data for S-ids?](tickets/04-travel-sailing-rebuild-approach.md)).
