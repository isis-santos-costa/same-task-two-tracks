# TODO

_Last updated: 2026-12-09 · Release: v0.2.0+  (with unreleased changes) · Track A effort so far: 148h_


## Latest
   - refactor: display task prompts (currently added as comments)
      - First step: review all the task prompts commented out for full readability.
      - Done when: all tasks display a prompt first thing after their titles, before Raw Data display; task_prompts.py is in Appendix A.

## In progress

**chore(git): add `commit-msg` global hook (Conventional Commits, 50/72)**
   - First step: save `commit-msg` to `<repos>\<username>\hooks` and run `git config --global core.hooksPath <full-path-to-hooks>`.
   - Important: check how to deal with the currently locally active pre-commit
   - Done when: `git commit --allow-empty -m "bad"` is rejected, and a valid message passes.


## Next (in order)

1. **feat(dq): add Uniqueness check**
   - First step: write `get_uniqueness_report(df, key_cols)` and one test table.
   - Done when: the cell records a snippet and output, and the table row shows both pills.


## Parked
- Rename TASK_IDS, make_task_id, meta.task_id → solution_id
- Rename master_task_id → task_id
- `build_report_text`: remove `intro` if confirmed unnecessary due to `task_prompts.py`
- `reconcile_tables`: duplicate target keys, `key_col` parameter, dtype note.
- Snippets-full; Track B (+add it to RECORDED_TRACKS).
- `build_reconciliation_report`: format numbers


## Before recording or publishing
- `DEV.max_rows = 0`, `DEV.chart_dpi = 150`.
- `USE_MAIN_BRANCH = False` with the release tag in the secret.
- `USE_LOCAL_SRC` = False
- Update `CHANGELOG.md`, tag, publish.


## Conventions
- Git hooks live at `<repos>\<username>\hooks` (configured via `core.hooksPath`).
