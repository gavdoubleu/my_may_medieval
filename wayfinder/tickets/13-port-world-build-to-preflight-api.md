---
title: Port create_world_medieval_updated.py to MAY preflight API
type: task (AFK)
status: open
assignee:
blocked_by: []
---
## Question

`create_world_medieval_updated.py` fails at import against MAY `main`: `may.config_loader.setup_geography` was removed by MAY's config-preflight refactor (e1fe183, 2026-12-01). Port it to the new entry pattern in `MAY/create_world.py` (`run_preflight` → `Geography.build`/`VenueManager.build`/`PopulationManager.build`, `WorldSerializer`, `timeline` with steps, including a `residence_allocation` step). Move the `config.yaml` `attributes`/`venue_pipeline` sections into `timeline.steps`; make data paths resolve relative to the config file. Keep the Medieval custom steps (religious, fairs, guest houses, travel, sailing, lords land, markets, church) in the same order. Record whether a small county filter builds end to end.

## Context for the implementer

- Repro: `cd ~/Documents/MAY2/MAY && PYTHONPATH=~/Documents/MAY2/my_may:~/Documents/MAY2/MAY python ../my_may/world_specific_code/MedievalYaml/create_world_medieval_updated.py --config <config>` → `ImportError: cannot import name 'setup_geography'`.
- Preflight findings on the current `config.yaml` (via `may.preflight.preflight_coordinator.check_world_config`):
  - geography/population/venues paths like `../my_may/...` now resolve against the config file's folder, not the cwd;
  - `serialization.config_file` is not set (the current file uses an `output:` block instead);
  - `timeline` is missing, but it must be `enabled: true` with at least one step, including `residence_allocation` when households are enabled.
- Working reference: `MAY/create_world.py` `main()`. The old `PopulationManager(geo, data_dir)` + `load_demographics_from_csv` path is replaced by `PopulationManager.build(context[PopulationManager], geography=geo)`.
- Do not break: `create_religious_residents` must run after household allocation and before fairs; it needs the demography CSV paths (`population.data_dir` + file names) and `religious.min_age` from `config.yaml`. `allocate_priests` runs right after it (needs `priests` config block + male demography path).
- Tests: `python -m pytest tests -q` (23 pass at time of writing).
