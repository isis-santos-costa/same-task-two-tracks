# config.py -----------------------------------------------------------------------------------------------

__all__ = (
    'ACTIONS',
    'AGE_NAME_HINTS',
    'AUDIT_ANALYSIS_TEMPLATE',
    'CellSpec',
    'CODE_HEADER',
    'COMPARISON',
    'CORE_DISTRIBUTION',
    'DQ_TESTS_LEGEND',
    'DEV',
    'FIELD_TYPE_RE',
    'FLOAT_NAME_HINTS',
    'IDENTIFIER_SUFFIXES',
    'IMPUTATION_REPORT',
    'INPUT_FILES',
    'IQR_FENCE',
    'KINDS',
    'LLM_ANALYST_PRIORITY',
    'LLM_EXCLUDED_TOKENS',
    'LLM_FAMILIES',
    'LLM_REVIEWER_PRIORITY',
    'LLM_SPECS',
    'LLM_TIER_PRIORITY',
    'LOADERS',
    'LOW_CARD_THRESHOLD',
    'MAX_PLAUSIBLE_AGE',
    'MIDNIGHT_SPIKE_PCT',
    'MILD_SKEW_MAX_RATIO',
    'MODULES',
    'NO_ACTION',
    'NONNEGATIVE_NAME_HINTS',
    'OUTPUT_FILES',
    'PROFILE_ANALYSIS_TEMPLATE',
    'PROFILE_CLASS_ORDER',
    'PROFILE_FMT',
    'PROFILE_LEGEND',
    'PROFILE_RIGHT_COLS',
    'PROFILE_SUBCLASS_ORDER',
    'PROFILE_SUMMARY_TEMPLATE',
    'PROFILE_TABLE_KW',
    'PROGRAMS',
    'RECORDED_TRACKS',
    'RULES_CONFIG',
    'RULES_CONFIG_SERVICE_TICKETS',
    'SKIP_SUMMARY_SUFFIXES',
    'SMOOTH_HR',
    'STAT_ALIASES',
    'SYM_MAX_RATIO',
    'TASKS',
    'TASK_IDS',
    'TASK_TITLES',
    'TEST_LOG_DISPLAY_FILE_FWD_RE',
    'TOOLS',
    'UNIT_TESTS_STATUS_RE',
    'VERSION_NOTES',
    'WIDTHS',
)

# --- libraries: standard ---
import warnings
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import NamedTuple

# --- libraries: third-party ---
import pandas as pd
from openai import OpenAI

# --- libraries: authored ---
from identity import TRACKS


# development flags .......................................................................................

@dataclass
class _DevFlags:
    allow_version_overwrite : bool = True
    chart_dpi               : int  = 150
    export_zip              : bool = True
    max_rows                : int  = 200
    record_version          : bool = False
    render_md               : bool = False

    def apply_mode(self, dev: bool) -> None:
        self.chart_dpi, self.max_rows = (60, 200) if dev else (150, 0)

DEV = _DevFlags()


# unit tests ..............................................................................................

TEST_LOG_DISPLAY_FILE_FWD_RE = r'(?<=\s)\S*?/(?=[^/\s]+::)'

UNIT_TESTS_STATUS_RE = (
    r'^(?P<file>[^\s:]+\.py)::(?P<node>\S+)\s+(?P<outcome>PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b'
)


# overall .................................................................................................

warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

SMOOTH_HR = """
<hr style="border: none; height: 1px; background-color: rgba(150, 150, 150, 0.2); margin: 20px 0;" />
"""

LOADERS = {
    '.csv' : pd.read_csv,
    '.xlsx': pd.read_excel,
    '.xls' : pd.read_excel,
}


# llm .....................................................................................................

class LLMTeam(NamedTuple):
    analyst  : tuple[str, str] | None
    reviewer : tuple[str, str] | None


@dataclass(frozen=True)
class LLMProvider:
    name        : str
    url         : str
    fallback    : str
    api_key     : str = field(default='', repr=False)
    conn        : OpenAI | None = None
    models      : list[str] = field(default_factory=list)
    basic_model : str = ''


GEMINI_SPEC = LLMProvider(
    name='gemini',
    url='https://generativelanguage.googleapis.com/v1beta/openai/',
    fallback='gemini-4-hydrogen',
)

CEREBRAS_SPEC = LLMProvider(
    name='cerebras',
    url='https://api.cerebras.ai/v1',
    fallback='qwen-3.8-27b',
)

GROQ_SPEC = LLMProvider(
    name='groq',
    url='https://api.groq.com/openai/v1',
    fallback='llama-3.1-8b-instant',
)

LLM_SPECS = (GEMINI_SPEC, CEREBRAS_SPEC, GROQ_SPEC)

LLM_EXCLUDED_TOKENS   = (
    'whisper', 'guard', 'tts', 'embed', 'vision', 'audio', 'orpheus', 'safeguard',
    'imagen', 'veo', 'image', 'aqa'
)

LLM_FAMILIES          = ('gemini', 'gpt-oss', 'llama', 'qwen', 'gemma', 'mistral')
LLM_TIER_PRIORITY     = ('flash-lite', 'flash', '8b', '20b', '27b', '-mini', 'small', '70b', '120b')
LLM_ANALYST_PRIORITY  = ('gemini', 'cerebras', 'groq')
LLM_REVIEWER_PRIORITY = ('cerebras', 'groq', 'gemini')


# version registry for authored functions ..................................................................

VERSION_NOTES = {   # function -> {version: (snippet id of the cell that showcases it, note)}
    'get_data_profile': {
        1: ('a_cr_t_1_1_data_profiling', 'baseline: dtype, mean, median, min, max, nulls, null %'),
        2: ('a_cr_t_1_2_data_profiling', 'with a « Core profile » tailored to column field type'),
        3: ('a_cr_j_1_1_data_profiling', 'with an extended « Core profile » monitoring outliers'),
        4: ('a_cr_j_1_1_data_profiling', 'with % uniqueness and a templated analysis, responsive to field stats'),
    },
    'get_dq_tests_result': {
        1: ('a_cr_t_1_1_data_quality_tests', 'baseline: result, affected rows, class, code'),
        2: ('a_cr_t_1_2_data_quality_tests', 'with details and relevance for each rule'),
    },
    '_get_profile_report': {
        1: ('a_cr_t_1_2_data_profiling', 'baseline: report based on a fixed template'),
        2: ('a_cr_j_2_2_data_profiling', 'with dynamic templates, responsive to field stats'),
        3: ('a_cr_j_2_2_data_profiling', 'with LLM interpretation of the `Core profile`'),
    },
    'render_profile_analysis': {
        1: ('a_cr_j_1_1_data_profiling', 'baseline: based on a fixed template'),
        2: ('a_cr_j_2_2_data_profiling', 'with dynamic templates, responsive to field stats'),
    },
}


# toc & comparison ........................................................................................

@dataclass(frozen=True)
class _ProgramSpec:
    code  : str
    title : str
    url   : str


RECORDED_TRACKS = ('a',)

_DQ = 'Data Quality'
_CR_LINK  = 'https://www.coursera.org/specializations/data-quality-analyst-validation-debugging-and-monitoring'
_DK_LINK = 'https://datakitchen.io/certifications/data-observability-and-data-quality-testing/'

PROGRAMS: dict[str, _ProgramSpec] = {   # key used in the Tracks comparison registry -> (full name, link)
    'Coursera'   : _ProgramSpec('cr', f'{_DQ} Specialization · Coursera'                                 , _CR_LINK),
    'DataKitchen': _ProgramSpec('dk', f'Data Observability and {_DQ} Testing Certification · DataKitchen', _DK_LINK),
}

_MODULES_TREE = {
    'Coursera': {
        1: 'Profiling & Tests',
        2: 'Validation & Debugging',
        3: 'Monitoring & Prevention',
    }
}

KINDS = {
    'task': 'Task', 
    'job_task': 'Job Task', 
    'skill_assessment': 'Skill Assessment'
}

class _Act(str, Enum):
    PROFILE           = 'Data Profiling'
    TEST              = f'{_DQ} Tests'
    RECONCILE         = 'Data Reconciliation'
    MISS              = 'Missing Data'
    IMPUTE_CAUTIOUSLY = 'Data Imputation (\u26a0\ufe0e use with caution)'
    DEDUPE            = 'Uniqueness'

_ACTION_TYPES = tuple(a.value for a in _Act)
NO_ACTION    = None

_TASK_TREE = {
    ('Coursera', 1): {
        'task': [
            (1, 'Profile a dataset and surface quality risks', [_Act.PROFILE, _Act.TEST]),
            (2, 'Run validation checks and flag errors',       [_Act.PROFILE, _Act.TEST]),
            (3, 'Reconcile data across systems',               [_Act.RECONCILE]),
        ],
        'job_task': [
            (1, 'Profile a dataset and surface quality risks', [_Act.PROFILE]),
            (2, 'Run validation checks and flag errors',       [_Act.PROFILE, _Act.TEST]),
            (3, 'Reconcile data across systems',               [_Act.RECONCILE]),
        ],
    },
    ('Coursera', 2): {
        'skill_assessment': [
            (1, 'Profile a dataset and surface quality risks', [_Act.PROFILE]),
        ],
        'job_task': [
            (1, 'Analyze missing data',                        [_Act.PROFILE, _Act.MISS, _Act.IMPUTE_CAUTIOUSLY]),
            (2, 'Ensure data uniqueness',                      [_Act.PROFILE, _Act.DEDUPE]),
        ],
    },
}

TOOLS = {'a': 'pandas', 'b': 'dbt · SQL'}

MODULES = {
    (prog, num): f'{_DQ} · {title}'
    for prog, modules in _MODULES_TREE.items()
    for num, title in modules.items()
}

TASKS = [
    (prog, kind, mod, task, title)
    for (prog, mod), kinds in _TASK_TREE.items()
    for kind, tasks        in kinds.items()
    for task, title, _     in tasks
]

TASK_IDS = [f'{PROGRAMS[p].code}_{k[0]}_{m}_{t}' for p, k, m, t, _ in TASKS]

ACTIONS = {
    (prog, kind, mod, task): actions
    for (prog, mod), kinds in _TASK_TREE.items()
    for kind, tasks in kinds.items()
    for task, _, actions in tasks
}

TASK_TITLES = {(p, k, m, t): title for p, k, m, t, title in TASKS}

# --- files ---

INPUT_FILES = {  # id: filename (ids follow the task ids: program, kind, module, task)
    'cr_t_1_1'        : 'customer_data.csv',
    'cr_t_1_1_rules'  : 'dq_rules.txt',
    'cr_t_1_2'        : 'customer_data.csv',
    'cr_t_1_2_rules'  : 'dq_rules.txt',
    'cr_j_1_1_city'   : 'city_data.xlsx',
    'cr_j_1_1_retail' : 'retail_data.xlsx',
    'cr_j_1_1_inv'    : 'product_inventory.csv',
    'cr_j_1_2'        : 'service_tickets.csv',
    'cr_j_1_2_rules'  : 'service_tickets_rules.txt',
    'cr_j_1_3_source' : 'sales_source.csv',
    'cr_j_1_3_target' : 'sales_target.csv',
    'cr_s_2_1'        : 'sales_performance.csv',
    'cr_j_2_1'        : 'transactions_obt_w_missing_data.csv',
    'cr_j_2_2'        : 'sales_data.csv',
}

OUTPUT_FILES = {
    'cr_t_1_1' : 'dq_audit_report.md',
    'cr_t_1_2' : 'dq_validation_findings.md',
    'cr_s_2_1' : 'actual_vs_profit_data.csv',
}

# --- cell spec ---

@dataclass(frozen=True)
class CellSpec:
    track         : str
    program       : str
    kind          : str
    module        : int
    task          : int
    action        : str = NO_ACTION
    section_label : str | None = None
    table_label   : str | None = None

    def __post_init__(self):
        assert  self.track.lower()         in TRACKS  ,   f'Not in TRACKS registry:  {self.track}'
        assert  self.program               in PROGRAMS, f'Not in PROGRAMS registry:  {self.program}'
        assert  self.kind                  in KINDS   ,    f'Not in KINDS registry:  {self.kind}'
        assert (self.program, self.module) in MODULES ,  f'Not in MODULES registry: {(self.program, self.module)}'
        assert  self.task_key              in ACTIONS ,  f'Not in ACTIONS registry:  {self.task_key}'
        assert  self.action in _ACTION_TYPES or self.action == NO_ACTION, f'Unknown action: {self.action}'

    @property
    def task_key(self) -> tuple[str, str, int, int]:
        return (self.program, self.kind, self.module, self.task)

    @property
    def master_task_id(self) -> str:
        return f'{PROGRAMS[self.program].code}_{self.kind[0]}_{self.module}_{self.task}'

    def file_id(self, suffix: str = '') -> str:
        return f'{self.master_task_id}_{suffix}' if suffix else self.master_task_id    

    @property
    def is_first_action_in_task(self) -> bool:
        task_actions = ACTIONS.get(self.task_key, [])
        return bool(task_actions) and self.action == task_actions[0]

# --- integrity assertions: uniqueness ---

_ids = [(k, m, t) for _, k, m, t, _ in TASKS]
assert len(_ids) == len(set(_ids)), (
    'Cell IDs must be unique across programs: give the newcomer its own kind')

assert len(KINDS) == len({k[0] for k in KINDS}), 'KINDS keys must have unique first letters'

assert len(TASK_IDS) == len(set(TASK_IDS)), f'Duplicate TASK_IDS found: {[k for k, v in Counter(TASK_IDS).items() if v > 1]}'

# --- integrity assertions: referential ---

assert len({p.code for p in PROGRAMS.values()}) == len(PROGRAMS), 'Duplicate program codes in PROGRAMS'

_missing_programs_mod = {prog for prog, _ in MODULES} - PROGRAMS.keys()
assert not _missing_programs_mod, f'Programs in MODULES not in the PROGRAMS registry: {_missing_programs_mod}'

_missing_programs_tasks = {prog for prog, *_ in TASKS} - PROGRAMS.keys()
assert not _missing_programs_tasks, f'Programs in TASKS not in the PROGRAMS registry: {_missing_programs_tasks}'

_missing_modules = {(prog, mod) for prog, _, mod, _, _ in TASKS} - MODULES.keys()
assert not _missing_modules, f'(Program, module) pairs in TASKS not listed in the MODULES registry: {_missing_modules}'

_missing_input_id = [tid[0:8] for tid in INPUT_FILES if tid[0:8] not in TASK_IDS]
assert _missing_input_id == [], f'Not in TASK_IDS registry: {_missing_input_id}'

_missing_output_id = [tid[0:8] for tid in OUTPUT_FILES if tid[0:8] not in TASK_IDS]
assert _missing_output_id == [], f'Not in TASK_IDS registry: {_missing_output_id}'

# comparison ..............................................................................................

WIDTHS = {'task': 12, 'action': 10, 'a': 39, 'b': 39}   # preferred share, %
assert sum(WIDTHS.values()) == 100

COMPARISON = [
    (prog, kind, mod, task, action)
    for prog, kind, mod, task, _ in TASKS
    for action in ACTIONS[(prog, kind, mod, task)]
]

# --- integrity assertions: referential ---

_valid_actions = set(_ACTION_TYPES)
_bad_actions = {a for acts in ACTIONS.values() for a in acts} - _valid_actions
assert not _bad_actions, f'Unregistered _ACTION_TYPES used in ACTIONS: {_bad_actions}'

_bad_kinds = {kind for _, kind, _, _, _ in TASKS} - KINDS.keys()
assert not _bad_kinds, f'Unregistered KINDS used in TASKS: {_bad_kinds}'


# code cells ..............................................................................................

CODE_HEADER = """
{anchors}
<div class="bn t-{track}">
<div class='bn-eb'>Track {TRACK}{eyebrow_suffix}</div>
{task_title}
{task_prompt}

{smooth_hr}

{report}

</div>
"""


# Data Profiling ..........................................................................................

@dataclass(frozen=True)
class ProfilingSetting[T]:
    value: T
    description: str


FIELD_TYPE_RE = r'Profile Analysis · Field type:\s*<code>([^<]+)</code>'

CORE_DISTRIBUTION = [0, 0.25, 0.5, 0.75, 1]

STAT_ALIASES = {
    'median': 'q50',
    'min': 'q0',
    'max': 'q100',
}

# =============================================================================
# ProfilingSetting: Cardinality & Distribution Thresholds
# =============================================================================

LOW_CARD_THRESHOLD = ProfilingSetting(
    value=5,
    description='Max distinct values to treat as low-cardinality.',
)

IQR_FENCE = ProfilingSetting(
    value=1.5,
    description='Tukey fence: outliers lie beyond Q1 - k*IQR or Q3 + k*IQR.',
)

SYM_MAX_RATIO = ProfilingSetting(
    value=0.05,
    description='Max |mean - median| / scale treated as symmetrical.',
)

MILD_SKEW_MAX_RATIO = ProfilingSetting(
    value=0.25,
    description='Max |mean - median| / scale treated as mild/slight skew.',
)

MIDNIGHT_SPIKE_PCT = ProfilingSetting(
    value=20.0,
    description='Share of timestamps at exactly 00:00:00 above which granularity looks mixed.',
)

MAX_PLAUSIBLE_AGE = ProfilingSetting(
    value=120,
    description='Ages above this are implausible.',
)


# =============================================================================
# ProfilingSetting: Naming & Semantic Hints
# =============================================================================

IDENTIFIER_SUFFIXES = ProfilingSetting(
    value=('_id', '_key', '_uuid', '_guid'),
    description='Name endings of identifiers: expected unique.',
)

SKIP_SUMMARY_SUFFIXES = ProfilingSetting(
    value=('_id', '_code'),
    description='Name endings of identifiers/codes: numeric summaries do not apply.',
)

FLOAT_NAME_HINTS = ProfilingSetting(
    value=(
        'price', 'revenue', 'spend', 'amount', 'cost', 'total', 'sales',
        'rate', 'fee', 'balance', 'salary', 'profit', 'margin', 'discount',
        'tax',
    ),
    description=(
        'Name words of continuous measures (money, rates): whole-number '
        # 'columns carrying them are profiled as float.'
    ),
)

NONNEGATIVE_NAME_HINTS = ProfilingSetting(
    value=('age', 'count', 'qty', 'quantity', 'units', 'sold', 'visits', 'items'),
    description='Name words of fields that cannot be negative.',
)

AGE_NAME_HINTS = ProfilingSetting(
    value=('age',),
    description='Name words of age fields.',
)


# =============================================================================
# ProfilingSetting: Sentinels & Missing-Value Candidates
# =============================================================================

INT_SENTINEL_CANDIDATES = ProfilingSetting(
    value=(-99999, -9999, -999, -99, -1, 99, 999, 9999, 99999),
    description='Integers often used as placeholders; flagged only when they are the min or max.',
)

SENTINEL_DATE_CANDIDATES = ProfilingSetting(
    value=frozenset({
        date(1900, 1, 1),
        date(1970, 1, 1),
        date(1999, 12, 31),
        date(2099, 12, 31),
        date(9999, 12, 31),
    }),
    description='Dates often used as placeholders for missing values; candidates only.',
)

HIDDEN_NULL_LABELS = ProfilingSetting(
    value=('', 'nan', 'null', 'none', 'n/a', 'na', '-', '--', '?', 'missing'),
    description='Text labels that stand in for missing values.',
)

PROFILE_LEGEND = {
    'STD': 'standard deviation (sample, ddof=1)',
    'RCV': 'robust coefficient of variation <a href="#ref-3">[1]</a>',
    'Unique': '% uniqueness', 'Null': '% null', 'nNulls': 'non-null count',
    'num': 'numerical', 'cat': 'categorical', 'dtype': 'data type'
}

PROFILE_FMT = {'Unique': '{:.0%}', 'Null': '{:.1%}', 'nNulls': '{:,}'}
PROFILE_RIGHT_COLS = ('Null', 'nNulls') if DEV.record_version else ('Core profile', 'Null', 'nNulls')

PROFILE_CLASS_ORDER    = ['num', 'cat']
PROFILE_SUBCLASS_ORDER = ['integer', 'float', 'date', 'low-cardinality', 'high-cardinality']

PROFILE_TABLE_KW = {
    'right_cols'  : PROFILE_RIGHT_COLS,
    'nowrap_cols' : ('Core profile',),
    'formats'     : PROFILE_FMT,
}

PROFILE_SUMMARY_TEMPLATE = """
<br>

**Completeness & Quality**

The dataset—totaling **{total_records:,} records**—was profiled for completeness and quality:

{profile_summary_bullets}
"""

NUM_BULLET = (
    "- For **numerical** fields ({cols}), it informs on central tendency and dispersion via core distribution\n"
    "(min/max: q0/100, median: q50, interquartile ends: q25/75), average, and—for **non-date fields**—outliers range and count,\n"
    "plus, in the Data Profiling v3+, a robust coefficient of variation [[1]](#ref-3)."
)

LOW_CARD_BULLET = (
    "- For **low-cardinality** fields ({cols})—with up to {thresh} categories—\n"
    "it breaks down the values count for each category, shedding light onto consistency, distribution, and balance."
)

HIGH_CARD_BULLET = (
    "- For **high-cardinality** fields ({cols}), the `Core profile` is given by uniqueness,\n"
    "as a measure of distinctiveness across entities and of identifier integrity.\n"
    "Primary identifiers (IDs) are expected to be 100% unique. Business identifiers may tolerate a limited % of reuse, e.g.,\n"
    "phone number. There are also high-cardinality fields for which uniqueness is expected to be lower, like state."
)

PROFILE_ANALYSIS_TEMPLATE = """

`Core profile` boils down field information by class:

{class_bullets}

The `Core profile` supports anomaly detection such as out-of-bound values or invalid ages or dates.
Numerical field distributions (in v3+) complement this.

<br>
"""

PROFILE_ANALYSIS_SUBCLASSES = {
    'integer': (
        'Whole numbers: position, spread, skewness, implicit IDs, sentinels, '
        'and unexpected counts, ages, or quantities.'
    ),
    'float': (
        'Decimal numbers: position, spread, skewness, special values '
        '(inf, -inf, or NaN); excessive skewness may indicate mixed units '
        '(e.g., cents and dollars).'
    ),
    'date': (
        'Dates and timestamps: observed range and sentinel dates; spikes at '
        '00:00:00 may indicate mixed granularity.'
    ),
    'low-cardinality': (
        f'Up to {LOW_CARD_THRESHOLD.value} distinct values: full value counts, '
        "label consistency, and hidden nulls (e.g., str('NaN'))."
    ),
    'high-cardinality': (
        f'More than {LOW_CARD_THRESHOLD.value} distinct values: uniqueness '
        'versus what the field is expected to have; length anomalies.'
    ),
}

_POSITION_SKEW = {
    'balanced'   : 'Positioned at **avg. {mean}** with its median at **{median}**, `{col_lower}` is **symmetrical**.',
    'sym_left'   : 'Positioned at **avg. {mean}** with its median at **{median}**, `{col_lower}` is quite symmetrical, **slightly left-skewed**.',
    'sym_right'  : 'Positioned at **avg. {mean}** with its median at **{median}**, `{col_lower}` is quite symmetrical, **slightly right-skewed**.',
    'skew_left'  : 'Positioned at **avg. {mean}** with its median at **{median}**, `{col_lower}` is **strongly left-skewed**.',
    'skew_right' : 'Positioned at **avg. {mean}** with its median at **{median}**, `{col_lower}` is **strongly right-skewed**.',
}
_RANGE_CHECK = {
    'credible' : 'Observed values **are all within a credible range**, between **{min_val}** and **{max_val}**.',
    'unusual'  : 'Observed values **present unusual values**, between **{min_val}** and **{max_val}**.',
}

PROFILE_ANALYSIS_TEMPLATES = {
    'integer': {
        'position_skew' : _POSITION_SKEW,
        'range_check'   : {
            **_RANGE_CHECK,
            'negative'       : 'Observed values **include negatives** (min **{min_val}**), which `{col_lower}` should not have.',
            'implausible_age': 'Observed values **exceed a plausible age** (max **{max_val}**).',
        },
        'implicit_id'   : 'Values are unique and form an unbroken sequence from **{min_val}** to **{max_val}**: `{col_lower}` looks like an **implicit identifier**, not a measure.',
        'sentinels'     : 'Possible sentinel value at an extreme: **{sentinel_examples}** ({sentinel_occurrences}).',
        'id_code_skip'  : 'Identifier/code naming ({suffix}): summary statistics omitted.',
    },
    'float': {
        'position_skew' : {
            **_POSITION_SKEW,
            'skew_left'  : _POSITION_SKEW['skew_left']  + ' Excessive skewness may indicate mixed units (e.g., cents and dollars).',
            'skew_right' : _POSITION_SKEW['skew_right'] + ' Excessive skewness may indicate mixed units (e.g., cents and dollars).',
        },
        'range_check'    : _RANGE_CHECK,
        'special_values' : 'Special values found: **{inf_count}** infinite (`inf` / `-inf`), left out of the statistics above.',
    },
    'date': {
        'range'     : 'Dates span **{min_date}** to **{max_date}** ({span_days}).',
        'sentinels' : {
            'present' : 'Possible sentinel dates found: **{sentinel_examples}** ({sentinel_occurrences}).',
            'none'    : 'No sentinel date candidates found.',
        },
        'midnight'  : 'Granularity may be mixed: **{midnight_pct}%** of timestamps sit exactly at 00:00:00.',
    },
    'low-cardinality': {
        'value_counts' : 'Value counts: {value_counts_summary}.',
        'consistency'  : {
            'consistent'   : 'Category labels are consistent across {unique_count} values.',
            'inconsistent' : 'Casing/whitespace variants detected ({variant_examples}).',
        },
        'hidden_nulls' : 'Hidden nulls found (placeholders standing in for missing values): **{hidden_null_examples}**.',
    },
    'high-cardinality': {
        'uniqueness': {
            'expected'       : 'Uniqueness is {unique_pct}% ({unique_count}/{non_null_count}), as expected for an identifier.',
            'below_expected' : 'Warning: uniqueness is {unique_pct}% ({unique_count}/{non_null_count}), below the {expected_pct}% expected for an identifier.',
            'not_identifier' : 'Uniqueness is {unique_pct}% ({unique_count}/{non_null_count}); not named like an identifier, so reuse is plausible.',
        },
        'length': {
            'uniform' : 'All values have **{len_mode}** characters.',
            'varied'  : 'Lengths vary from **{len_min}** to **{len_max}** characters; **{len_off_mode}** values differ from the most common length ({len_mode}).',
        },
    },
    '*': {
        'completeness': {
            'with_uniques' : '{nulls} ({null_pct}% of rows), {uniques} ({unique_pct}% of non-null values).',
            'nulls_only'   : '{nulls} ({null_pct}% of rows).',
        },
        'all_null': 'All values are null ({nulls}); nothing to profile.',
    },
}


# Data Quality Tests ......................................................................................

DQ_TESTS_LEGEND  = {'Affected': 'rows affected', '%': 'share of rows affected'}

AUDIT_ANALYSIS_TEMPLATE = """
<br>
    
**Data Quality validation checks** were performed against **{total_tests} rules**, assessing overall _accuracy_, 
_completeness_, and _plausibility_ of data according to defined domains. {class_context}   

Each test actively monitors critical quality risks, such as **entity integrity** for cross-table joins, 
**boundary constraints** for numerical metrics, and **structural validity** for categorical domains. 
Resolving these any failures found ensures that downstream summaries, segmentation models, 
and P&L calculations reflect true operational reality.

{status_str}

<br>
    """

# --- task 1.1 ---

_MIN_AGE =  18
_MAX_AGE = 120

_STATE_DOMAIN = [
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA',
    'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD',
    'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
    'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC',
    'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY'
]

_TIER_DOMAIN = [
      'Bronze'
    , 'Silver'
    , 'Gold'
    , 'Platinum'
]

RULES_CONFIG = [
    {
          'key'       : 'r01'
        , 'dim'       : 'Completeness'
        , 'field'     : 'customer_id'
        , 'rule'      : 'Non-nullable'
        , 'relevance' : 'Entity integrity is crucial for cross-table analyses (JOIN).'
        , 'class'     : 'NULL'
        , 'noun'      : 'NULL value'
        , 'eval_fn'   : lambda df: df.loc[df['customer_id'].isna(), 'customer_id'].tolist()
        
    },
    {
          'key'       : 'r02'
        , 'dim'       : 'Uniqueness'
        , 'field'     : 'customer_id'
        , 'rule'      : 'Index'
        , 'relevance' : 'Entity integrity is crucial for cross-table analyses (JOIN).'
        , 'class'     : 'UNIQUE'
        , 'noun'      : 'duplicate ID'
        , 'eval_fn'   : lambda df: df[df['customer_id'].duplicated()]['customer_id'].tolist()
    },
    {
          'key'       : 'r03'
        , 'dim'       : 'Validity'
        , 'field'     : 'age'
        , 'rule'      : f'[{_MIN_AGE}, {_MAX_AGE}]'
        , 'relevance' : ('Non-valid values can distort non-robust summarizing metrics, like'
                       ' the mean.')
        , 'class'     : 'RANGE'
        , 'noun'      : 'out-of-range age'
        , 'eval_fn'   : lambda df: df.loc[df['age'] < _MIN_AGE, 'age'].tolist() + df.loc[df['age'] > _MAX_AGE, 'age'].tolist()
    },
    {
          'key'       : 'r04'
        , 'dim'       : 'Validity'
        , 'field'     : 'email'
        , 'rule'      : 'Must have an "@"'
        , 'relevance' : 'Email without an @ is not directly actionable via machine.'
        , 'class'     : 'FORMAT'
        , 'noun'      : 'invalid email'
        , 'eval_fn'   : lambda df: df.loc[~df['email'].str.contains('@', na=False), 'email'].tolist()
    },
    {
          'key'       : 'r05'
        , 'dim'       : 'Validity'
        , 'field'     : 'state'
        , 'rule'      : 'Must be within domain'
        , 'relevance' : 'Valid category options are essential for accurate group reporting.'
        , 'class'     : 'DOMAIN'
        , 'noun'      : 'invalid state'
        , 'eval_fn'   : lambda df: df.loc[~df['state'].isin(_STATE_DOMAIN), 'state'].tolist()
    },
    {
          'key'       : 'r06'
        , 'dim'       : 'Validity'
        , 'field'     : 'purchase_amount'
        , 'rule'      : 'Must be ≥ 0'
        , 'relevance' : 'Non-negative purchases are required for P&L accuracy.'
        , 'class'     : 'RANGE'
        , 'noun'      : 'negative purchase'
        , 'eval_fn'   : lambda df: df.loc[df['purchase_amount'] < 0, 'purchase_amount'].tolist()
    },
    {
          'key'       : 'r07'
        , 'dim'       : 'Validity'
        , 'field'     : 'loyalty_tier'
        , 'rule'      : 'Must be within domain'
        , 'relevance' : 'Valid category options are essential for accurate group reporting.'
        , 'class'     : 'DOMAIN'
        , 'noun'      : 'invalid loyalty tier'
        , 'eval_fn'   : lambda df: df.loc[~df['loyalty_tier'].isin(_TIER_DOMAIN), 'loyalty_tier'].tolist()
    },
]

# --- job task 1.2 ---

RULES_CONFIG_SERVICE_TICKETS = [
    {
          'key'       : 'r01'
        , 'dim'       : 'Validity'
        , 'field'     : 'ticket_id'
        , 'rule'      : 'Must start with "T-" followed by four digits (e.g., T-1234).'
        , 'relevance' : 'Valid IDs are crucial for cross-table analyses (JOIN).'
        , 'class'     : 'FORMAT'
        , 'noun'      : 'invalid ticket_id'
        , 'eval_fn'   : lambda df: df.loc[~df['ticket_id'].str.contains(r'^T-\d{4}$', regex=True, na=False), 'ticket_id'].tolist()
        
    },
    {
          'key'       : 'r02'
        , 'dim'       : 'Validity'
        , 'field'     : 'priority'
        , 'rule'      : 'Must be integer [1, 5]'
        , 'relevance' : 'Valid category options are essential for accurate group reporting.'
        , 'class'     : 'RANGE'
        , 'noun'      : 'invalid priority value'
        , 'eval_fn'   : lambda df: (pd.to_numeric(df['priority'], errors='coerce').pipe(lambda s: df.loc[~(s.between(1, 5) & (s % 1 == 0)), 'priority'].tolist()))
    },
    {
          'key'       : 'r03'
        , 'dim'       : 'Validity'
        , 'field'     : 'status'
        , 'rule'      : 'Is one of "Open", "In Progress", "Closed"'
        , 'relevance' : 'Valid category options are essential for accurate group reporting.'
        , 'class'     : 'DOMAIN'
        , 'noun'      : 'invalid status value'
        , 'eval_fn'   : lambda df: df.loc[~df['status'].isin(['Open', 'In Progress', 'Closed']), 'status'].tolist()
    },
    {
          'key'       : 'r04'
        , 'dim'       : 'Completeness'
        , 'field'     : 'agent_id'
        , 'rule'      : 'Non-nullable'
        , 'relevance' : 'Tickets with NULL agent_id would keep open and unassigned.'
        , 'class'     : 'NULL'
        , 'noun'      : 'null agent_id'
        , 'eval_fn'   : lambda df: df.loc[df['agent_id'].isna(), 'agent_id'].tolist()
    },
]

# --- assertions ---

_DQ_TESTS_CLASSES = {'NULL', 'UNIQUE', 'RANGE', 'DOMAIN', 'FORMAT'}

for _rules in (RULES_CONFIG, RULES_CONFIG_SERVICE_TICKETS):
    _bad = {r['class'] for r in _rules} - _DQ_TESTS_CLASSES
    assert not _bad, f'Unregistered rule classes: {_bad}'


# Data Imputation .........................................................................................

IMPUTATION_REPORT = """
<div class='qa'>
<b>Question for you</b><span><span class='qa-icon'>👉</span> &nbsp;
What are your thoughts on data imputation?</span></div><br>

<div class='qa'><b>My take</b><span>This was part of the course syllabus. 
I'd mostly avoid it, exclude it from analyses, and use it only to meet legacy non-null enforcement, 
flagged with <code>is_&lt;column&gt;_imputed</code>.</span></div><br>

<div class='sh'>Proportional <em>vs.</em> mode method</div>

<div class='note'>
Proportional to <code>{group_col}</code> · largest group gap before imputation ({max_group_shift:.1f} pp)
</div>

{kpis}

{imputation_summary_table}

<div class='sh'>Proportional method · before <em>vs.</em> after</div>

{imputation_proportional}

<div class='sh'>Naive method (mode) · before <em>vs.</em> after</div>

{imputation_naive_mode}

{audit_table}

<br>{SMOOTH_HR}

<div class='sh'>Proportional method breakdown · Conditioner selection</div>
<div class='note'><strong>Dominant gap</strong>:
largest category shift (in pp) between a group and the overall value</div>

{dist_table}
"""
