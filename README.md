# Same Task, Two Tracks

Comparative tracks repository, with code and outputs for each task presented side by side in the companion notebook (_publishing soon_):

- **Track A · From first principles:** Core logic built from scratch in mostly raw `Python`, exploring foundations and functionality.
- **Track B · With off-the-shelf libraries:** Production tools for low-upfront, repeatable pipelines, and less code to review. (_to be built_)

## Workstreams

| Workstream          | Status                               | Companion notebook |
| :------------------ | :----------------------------------- | :----------------- |
| **Data Quality**    | v0.2.0+ unreleased: first test suite | _Publishing soon_  |
| Data Modeling       | Planned                              | —                  |
| Data Stack          | Planned                              | —                  |
| End-to-End Workflow | Planned                              | —                  |

## Repository structure

```text
same-task-two-tracks
├── shared/
│   ├── cell_recorder.py     # Persists notebook code/output
│   ├── id_convention.py     # Convention for IDs (for tasks and solutions)
│   └── views.py             # Side-by-side comparisons
├── data-quality/
│   ├── cfg/
│   │   ├── config.py        # Run & Processing configuration
│   │   ├── helpers.py       # Functions
│   │   └── task_prompts.py  # From the reference courses
│   ├── outputs/             # Persisted outputs from each tracked action
│   ├── snippets/            # Persisted code blocks from each tracked action
│   └── tests/               # `pytest` suite (`test_profile_summary.py`)
├── CHANGELOG.md
└── TODO.md

isis-santos-costa
├── cfg/
│   └── identity.py          # Front-end: Style and CSS definitions
└── hooks/
    ├── commit-msg           # Enforce Conventional Commits
    └── pre-commit           # Ruff settings for staged file review
```

## Engineering discipline

- **Test-first foundation**
  <br>Test-first development for the data-profiling module refactoring onward, with unit tests run via `pytest` (configured in `pytest.ini`, with path/fixture setup in `conftest.py`), and a test report for monitoring convenience (`build_tests_report`).
- **AI-assisted workflow**
  <br>AI tools are applied in _drafting_ code and tests, and for cross-model review. Design and conventions are set thoroughly, with every snippet run, tested, and scrutinized before commit.
- **Commit conventions**
  <br>Conventional Commits with the 50/72 rule configured in `profile-repo/hooks/commit-msg`.
- **Traceable history**
  <br>Protected `main` branch with atomic commits, `CHANGELOG.md`, and `TODO.md` tracking scope and next steps explicitly.
- **Lint & style consistency**
  <br>Enforced via `ruff`.
- **Pinned notebook execution**
  <br>The companion notebook refers to this repository at a pinned release tag.

## WORKSTREAM · Data Quality: Scope & Definition of Done

Core data quality and observability competencies (data profiling, quality tests, data reconciliation, data missingness, data uniqueness) mapped against structured curricula (Coursera's *Data Quality Analyst* specialization and DataKitchen's *Data Observability and Data Quality Testing* course):

- **Track A DoD:** Profile summary and core validation checks implemented from first principles in `pandas`.
- **Track B DoD:** Equivalent checks performed with production tools (SQL / `dbt`).

**v1 ready when:**<br>
At least one end-to-end data quality task is complete across both Track A and Track B, verified by passing tests and a pinned release tag referenced by the notebook.
