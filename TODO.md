# TODO

_Last updated: 2026-12-17 · Release: v0.2.0+  (with unreleased changes) · Track A effort so far: 176h_


## Latest
   - refactor: displayed task prompts (currently added as comments)
   - chore(git): added `commit-msg` global hook (Conventional Commits, 50/72)
   - Data Profiling: added `% UNIQUE`
   - **feat(dq): add Uniqueness check**
   - Task Prompt: highlighted style


## In progress

- **Data Profiling Card Enhancements**
   - [X] Add optional `std` support (`include_std: bool = False`) to numerical profile metrics, formatting, and legend (ddof, S/P).
   - [X] Convert top-level quick summary prose into structured bullets (completeness, uniqueness, outliers, formatting).
   - [ ] Replace `Core profile` general help info with specific insights generated from actual column & category metrics.
   - [ ] Add unit tests covering small/empty DataFrames, optional `std`, and generated insight text.

- **Coursera program**
   - First step: resume it.
   - Done when: certificate is issued and all tasks are solved in the notebook.


## Next (in order)

1. Take the DataKitchen course. DoD (v1): Certificate + ONE task solved in the NB.
2. Snippets-full; Track B (+add it to RECORDED_TRACKS).


## Parked
- Turn `config.py` and `helpers.py` into packages, breaking them down into submodules.
- Rename TASK_IDS, make_task_id, meta.task_id → solution_id
- Rename master_task_id → task_id
- `build_report_text`: remove `intro` if confirmed unnecessary due to `task_prompts.py`
- `reconcile_tables`: duplicate target keys, `key_col` parameter, dtype note.
- `build_reconciliation_report`: format numbers
- Data Profiling
   - Explicit schema/contract config over thresholds (low-cardinality cutoff, outlier rule, RCV/quantiles, format strings like 0.0%).
   - Decoupled data vs. rendering: for tests, CLI checks, or different report views.
   - Column-type dispatch & edge-case guards (e.g. all-null columns).
   - Minimal unit tests + docstrings
   - Auto-detect candidate keys (100% unique, 0% null, + column-name heuristics), treat them as category.
- Add one `NULL_VAR` showing non-null string/sentinel variants (e.g., "", "N/A", "null"), or 0 / — .


## Before recording or publishing
- `DEV.max_rows = 0`, `DEV.chart_dpi = 150`.
- `USE_MAIN_BRANCH = False` with the release tag in the secret.
- `USE_LOCAL_SRC` = False
- Update `CHANGELOG.md`, tag, publish.


## Conventions
- Git hooks live at `<repos>\<username>\hooks` (configured via `core.hooksPath`).
