# Same Task, Two Tracks

Comparative tracks repository, with code and outputs for each task presented side by side in the companion notebook:


- **Track A** builds from **first principles**: _full control_ over the outputs and _full transparency_.<br>
- **Track B** uses **production libraries**: _less code_, _faster reviews_.

## Workstreams

| Workstream          | Status                               | Companion notebook |
| :------------------ | :----------------------------------- | :----------------- |
| **Data Quality**    | v0.2.0+ unreleased: first test suite | _soon_             |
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

GitHub profile repository
├── cfg/
│   └── identity.py          # Front-end: Style and CSS definitions
└── hooks/
    ├── commit-msg           # Enforce Conventional Commits
    └── pre-commit           # Ruff settings for staged file review
```

## Engineering discipline

- **Test-first foundation**
  <br>Test-first development for the data-profiling module refactoring onward, with unit tests run via `pytest` (configured in `pytest.ini`, with path/fixture setup in `conftest.py`), and a test report for monitoring convenience (`build_tests_report`).<br>
  
- **AI-assisted TDD workflow**
  <br>Architecture, conventions, and test specifications are human-defined upfront. AI tools generate code for both features and tests, followed by cross-model peer review. Robustness of the test suite is verified via mutation testing (mutmut), and the loop closes with human execution, verification, and scrutiny before each commit: Human-First Test Authoring → AI Model 1 (draft) → AI Model 2 (1st review) → AI Model 3 (2nd review) → Human (code mutation: mutmut) → Human (final review)<br>
  
- **Commit conventions**
  <br>Conventional Commits with the 50/72 rule configured in `profile-repo/hooks/commit-msg`.<br>
  
- **Traceable history**
  <br>Protected `main` branch with atomic commits, `CHANGELOG.md`, and `TODO.md` tracking scope and next steps explicitly.<br>
  
- **Lint & style consistency**
  <br>Enforced via `ruff`.<br>
  
- **Pinned notebook execution**
  <br>The companion notebook refers to this repository at a pinned release tag.<br>

## WORKSTREAM · Data Quality: Scope & Definition of Done (DoD)

Tasks expand on the syllabus of Data Quality training programs:
- The [**Data Quality Specialization**](https://www.coursera.org/specializations/data-quality-analyst-validation-debugging-and-monitoring) by Coursera, and
- The [**Data Observability and Data Quality Testing Certification**](https://datakitchen.io/certifications/data-observability-and-data-quality-testing/) by DataKitchen.

Track A evolves across courses and keeps all versions: e.g., Data Profiling in Task 1.2 > Data Profiling in Task 1.1.

- **Track A DoD**: Data Quality tasks built from first principles in `Python`/`pandas`.<br>
- **Track B DoD**: Equivalent tasks performed with bespoke production tools (e.g. `fg-data-profiling`).

**v1 ready when:**<br>
At least one end-to-end data quality task is complete across both Track A and Track B, verified by passing tests and a pinned release tag referenced by the notebook.
