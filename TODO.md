# TODO

_Last updated: 2026-12-07 · Release: v0.2.0+  (with unreleased changes) · Track A effort so far: 140h_


## Latest
   - Updated snippets to the new id convention `a_cr_t_1_3_data_reconciliation`
   - Turned imports explicit: 
      - `identity.py`
      - `id_convention.py`
      - `views.py` (notebook only)
      - `config.py`
      - `helpers.py`
   - Added F821 to `pre-commit` checks by Ruff


## In progress

**refactor: display task prompts (currently added as comments)**
   - First step: review all the task prompts commented out for full readability.
   - Done when: all tasks display a prompt first thing after their titles, before Raw Data display.


## Next (in order)

1. **chore(git): add `commit-msg` global hook (Conventional Commits, 50/72)**
   - First step: save `commit-msg` to `username/username/cfg/hooks/` and run `git config --global core.hooksPath <full-path-to-hooks>`.
   - Important: check how to deal with the currently locally active pre-commit
   - Done when: `git commit --allow-empty -m "bad"` is rejected, and a valid message passes.

2. **feat(dq): add Uniqueness check**
   - First step: write `get_uniqueness_report(df, key_cols)` and one test table.
   - Done when: the cell records a snippet and output, and the table row shows both pills.


## Parked.
- `reconcile_tables`: duplicate target keys, `key_col` parameter, dtype note.
- Snippets-full; Track B (+add it to RECORDED_TRACKS).
- `build_reconciliation_report`: format numbers


## Before recording or publishing
- `DEV.max_rows = 0`, `DEV.chart_dpi = 150`.
- `USE_MAIN_BRANCH = False` with the release tag in the secret.
- Update `CHANGELOG.md`, tag, publish.