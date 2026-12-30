# helpers.py ----------------------------------------------------------------------------------------------

from __future__ import annotations

__all__ = (
    'build_dq_tests_labels',
    'build_missing_rates',
    'build_reconciliation_report',
    'build_report_text',
    'check_snippets',
    'display_unit_tests_report',
    'extract_outlier_thresholds',
    'finish_cell',
    'fmt_signed_usd',
    'get_cell_meta',
    'get_commit_label',
    'get_core_profile_stat',
    'get_dq_tests',
    'get_imputation_report',
    'get_iso_date',
    'get_llm_info',
    'get_metric_shift',
    'get_missing_rates',
    'get_missing_summary',
    'get_rules_from_file',
    'load_input',
    'parse_us_address',
    'reconcile_tables',
    'record_zip',
    'style_table',
    'use',
)

# --- libraries • standard ---
import base64
import inspect
import io
import math
import os
import re
import subprocess
import sys
import warnings
import zipfile
from collections import defaultdict
from dataclasses import dataclass, replace
from functools import cache
from html import escape
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, NamedTuple, Sequence

# --- libraries • third-party ---
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import HTML, display_markdown

# optional: colored pytest log (falls back to plain text)
try:
    from ansi2html import Ansi2HTMLConverter
except ImportError:
    Ansi2HTMLConverter = None

from matplotlib.ticker import FuncFormatter
from openai import OpenAI, OpenAIError
from pandas.api.types import CategoricalDtype
from pandas.api.types import is_bool_dtype as is_bool
from pandas.api.types import is_float_dtype as is_float
from pandas.api.types import is_integer_dtype as is_int
from pandas.api.types import is_numeric_dtype as is_num
from rich.console import Console
from rich.markdown import Markdown
from strip_ansi import strip_ansi

# --- libraries • authored ---
import config as cfg
from id_convention import make_snippet_id, make_task_id, parse_action, slugify
from identity import FONT, THEMES, TRACK_CSS
from task_prompts import TASK_PROMPTS


# authored functions versioning ...........................................................................

_REGISTRY = {}


def use(name, version=None):
    versions = _REGISTRY[name]
    return versions[max(versions) if version is None else version]


def _versioned(name, version):
    def wrap(fn):
        versions = _REGISTRY.setdefault(name, {})
        assert cfg.DEV.allow_version_overwrite or version not in versions, f'{name} v{version} already registered'
        assert version in cfg.VERSION_NOTES.get(name, {}), (
            f"{name} v{version} has no entry in VERSION_NOTES")
        versions[version] = fn
        fn.__version__ = version
        return fn
    return wrap


def _build_see_also(name, current, function_title):
    versions = cfg.VERSION_NOTES[name]
    latest = max(versions)
    if current == latest:
        return ''
    anchor, note = versions[latest]
    return f'<p class="legend"><strong>See also · <a href="#{anchor}">{function_title} v{latest}</a></strong>, {note}.</p>'


# tests ...................................................................................................

def display_unit_tests_report(test_dir_candidates: list[Path, Path]):
    seen: set[Path] = set()
    for label, tests_dir in test_dir_candidates:
        resolved = tests_dir.resolve()
        if resolved in seen or not tests_dir.is_dir():
            continue
        if not any(tests_dir.rglob('test_*.py')):
            continue
        seen.add(resolved)

        if len(test_dir_candidates) > 1:
            display_markdown(f'**Unit tests · {label}**', raw=True)
        display_markdown(_build_unit_tests_report('n', tests_dir), raw=True)


def _build_unit_tests_report(track: str, tests_dir: Path, timeout: int = 120) -> str:
    """Run pytest in a subprocess and return a themed, collapsible report. Never raises."""
    _ANSI = Ansi2HTMLConverter(inline=True, scheme='xterm', dark_bg=True) if Ansi2HTMLConverter else None
    if not Path(tests_dir).is_dir():
        return f'<div class="t-{track.lower()} card">No tests found in <code>{escape(tests_dir)}</code>.</div>'
    try:
        r = subprocess.run(
            [sys.executable, '-m', 'pytest', '-v', '--tb=short', '--color=yes',
             '-p', 'no:cacheprovider', tests_dir],
            env={**os.environ, 'PY_COLORS': '1', 'PYTHONPATH': os.environ['SRC_PATHS']},
            capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return f'<div class="t-{track.lower()} card">✗ Tests timed out after {timeout}s.</div>'

    uncolored = re.sub(r'\x1b\[[0-9;]*m', '', r.stdout)
    lines     = [l for l in uncolored.splitlines() if l.strip()]
    summary   = lines[-1].strip('= ') if lines else 'no output'
    status    = ('ok', '🗸')  if r.returncode == 0 else ('fail', '✗')
    raw_txt   = r.stdout + (f'\n{r.stderr}' if r.stderr.strip() else '')
    clean_txt = format_test_id(cfg, raw_txt)
    file_rows = _summarize_unit_test_by_file(uncolored, r.stderr)
    summary_block = ''.join(
        f'<div class="qa"><span style="color:var(--mfg); flex:none;"> &nbsp; • &nbsp; {escape(fname)}</span>'
        f'<span class="unit-tests-{cls}"; flex:none;>{escape(msg)}</span></div>'
        for cls, fname, msg in file_rows
    )

    grouped_lines: list[str] = []
    prev_file: str | None = None
    for line in clean_txt.splitlines():
        m = re.compile(cfg.UNIT_TESTS_STATUS_RE).match(re.sub(r'\x1b\[[0-9;]*m', '', line).strip())
        cur_file = Path(m.group('file')).name if m else prev_file
        if prev_file and cur_file and cur_file != prev_file:
            grouped_lines.append('')
        grouped_lines.append(line)
        if m:
            prev_file = cur_file
    grouped_txt = '\n'.join(grouped_lines)

    log = _ANSI.convert(grouped_txt, full=False) if _ANSI else escape(strip_ansi(grouped_txt))
    return (
        f'<div class="t-{track.lower()} card">'
        f'<div class="qa"><b>Unit Tests</b>'
        f'<span class=unit-tests-{status[0]}>{status[1]} &nbsp;{escape(summary)}</span></div>'
        f'<details><summary>Full <code>pytest</code> output</summary>'
        f'<div class="unit-tests-file-summary">{summary_block}</div>'
        f'<div class="unit-tests-log">{log}</div></details>'
        f'</div>'
    )


def _summarize_unit_test_by_file(uncolored: str, stderr_txt: str) -> list[tuple[str, str, str]]:
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    order: list[str] = []
    for line in uncolored.splitlines():
        m = re.compile(cfg.UNIT_TESTS_STATUS_RE).match(line.strip())
        if not m:
            continue
        f = Path(m.group('file')).name
        if f not in counts:
            order.append(f)
        counts[f][m.group('outcome')] += 1

    warn_files = defaultdict(int)
    for wline in stderr_txt.splitlines():
        wm = re.search(r'([^\s/]+\.py):\d+:.*Warning', wline)
        if wm:
            warn_files[wm.group(1)] += 1

    rows = []
    for f in order:
        c = counts[f]
        failed = c['FAILED'] + c['ERROR']
        parts = []
        if failed:
            parts.append(f'{failed} failed')
        if c['PASSED']:
            parts.append(f'{c["PASSED"]} passed')
        if c['SKIPPED']:
            parts.append(f'{c["SKIPPED"]} skipped')
        if c['XFAIL']:
            parts.append(f'{c["XFAIL"]} xfailed')
        if warn_files[f]:
            parts.append(f'{warn_files[f]} warnings')
        cls, glyph = ('fail', '✗') if failed else ('ok', '🗸')
        rows.append((cls, f, f'{glyph}  ' + (', '.join(parts) or 'no tests')))
    return rows


def format_test_id(cfg, line: str) -> str:
    return re.sub(cfg.TEST_LOG_DISPLAY_FILE_FWD_RE, '', line)


# overall .................................................................................................

def check_snippets(snippet_dir, strict):
    """Check recorded snippet files against registry entries.

    Args:
        snippet_dir: Directory containing `.py` snippet files.
        strict: Raise AssertionError if missing or orphan snippets exist;
            otherwise print a warning.
    """
    expected = {
        make_snippet_id(make_task_id(trk, cfg.PROGRAMS[prog].code, kind, mod, task), action)
        for prog, kind, mod, task, action in cfg.COMPARISON for trk in cfg.RECORDED_TRACKS
    }
    on_disk = {p.stem for p in Path(snippet_dir).glob('*.py')}
    missing = '\n'.join(sorted(expected - on_disk))
    orphans = '\n'.join(sorted(f for f in on_disk - expected if f[0] in cfg.RECORDED_TRACKS))
    msg = []
    if missing: msg.append(f'Registered, non-recorded snippets: \n{missing}')
    if orphans: msg.append(f'Recorded, not in registry (stale?): \n{orphans}')
    if msg:
        if strict: raise AssertionError('\n'.join(msg))
        print('WARNING\n\n' + '\n\n'.join(msg))


def build_report_text(spec, df=None, act_res=None, artifact=None, intro=None, insights=None, **style_kw):
    """
    Render a track-themed HTML report block in one of three modes:
    - Raw    :       `df` provided -> styles the raw DataFrame.
    - Action :  `act_res` provided -> styles `act_res.table` and appends action footers.
    - Rules  : `artifact` provided -> embeds a pre-rendered HTML block directly.
    """
    
    assert any(x is not None for x in (df, act_res, artifact)), (
        'build_report_text requires at least one of: df, act_res, or artifact')

    act_kw   =     getattr(act_res, 'table_kw', None) or {}
    formats  = {**(getattr(act_res, 'formats' , None) or {}), **act_kw.get('formats', {}), **style_kw.pop('formats', {})}
    style_kw = {**act_kw, **style_kw, **({'formats': formats} if formats else {})}
    
    if formats:
        style_kw['formats'] = formats
    
    name, note  = parse_action(spec.action)
    action_html = escape(name) + (f' <span class="pill">{escape(note)}</span>' if note else '')

    section_label = spec.section_label or action_html or 'Raw Data'
    target_df     = act_res.table if act_res is not None else df

    label     = f'`{spec.table_label or slugify(section_label)}`' if target_df is not None else ''
    styled_df = style_table(target_df, spec.track, **style_kw)    if target_df is not None else ''

    closing = ()
    if act_res is not None:
        closing = (act_res.legend, act_res.see_also, act_res.report,
                   act_res.report_help, act_res.distributions or '')

    return '\n\n'.join(part or '' for part in [
        f'<div class="t-{spec.track.lower()}">',
        f'\n### {section_label}',
        intro or '', label, styled_df, artifact or '', *closing, insights or '',
        '</div>',
    ])


def style_table(
    df, track, caption=None, min_width='44rem', max_height='360px', sticky_first_col=True, bold_first_col=False, 
    index=False, hide_cols=None, right_cols=(), nowrap_cols=(), formats=None, cell_styles=None, row_styles=None, 
    max_rows=None):
    """
    Track-themed DataFrame -> HTML. 
    Always fits: wraps text, scales the font, scrolls as a last resort.
    """

    if max_rows is None:
        max_rows = cfg.DEV.max_rows

    total = len(df)
    if max_rows and total > max_rows:
        df = df.sample(max_rows, random_state=42).sort_index()
        caption = f'Random sample of {max_rows:,} of {total:,} rows' + (f' · {caption}' if caption else '')

    t = THEMES[track.lower()]

    styler = df.style
    if not index:
        styler = styler.hide(axis='index')
    if hide_cols:
        styler = styler.hide(subset=hide_cols, axis='columns')
    if caption:
        styler = styler.set_caption(caption)
    if formats:
        styler = styler.format(formats)
    for col, fn in (cell_styles or {}).items():
        styler = styler.map(fn, subset=[col])
    for fn in (row_styles or ()):
        styler = styler.apply(fn, axis=1)

    fit   = [('overflow-wrap', 'break-word'), ('white-space', 'normal')]
    body  =  ('tbody td'                   , 'tbody th'                   )
    zebra =  ('tbody tr:nth-child(even) td', 'tbody tr:nth-child(even) th')
    hover =  ('tbody tr:hover td'          , 'tbody tr:hover th'          )
    base  = [('border-collapse', 'separate'), ('border-spacing', '0'), ('width', '100%'),
            ('table-layout', 'auto'), ('font-family', FONT), ('font-size', 'clamp(10px, 2.4cqw, 13px)')]
    
    if min_width:
        base.append(('min-width', min_width))

    styles = [
        {'selector': '', 'props': base},
        {'selector': 'caption', 'props': [('caption-side', 'top'), ('text-align', 'left'), ('padding', '0 0 .6em'),
                                          ('color', t['head_fg']), ('font-weight', '600')]},
        {'selector': 'thead th', 'props': [('background-color', t['head_bg']), ('color', t['head_fg']),
                                           ('position', 'sticky'), ('top', '0'), ('z-index', '2'),
                                           ('font-size', '.85em'), ('font-weight', '600'),
                                           ('letter-spacing', '.08em'), ('text-transform', 'uppercase'),
                                           ('text-align', 'left'), ('padding', '.8em .9em'),
                                           ('border-bottom', f"2px solid {t['rule']}")] + fit},
    ]
    styles += [{'selector': s, 'props': [('background-color', t['body_bg']), ('color', t['body_fg']),
                                         ('padding', '.6em .9em'), ('border-bottom', f"1px solid {t['line']}"),
                                         ('font-variant-numeric', 'tabular-nums')] + fit} for s in body]
    styles += [{'selector': s, 'props': [('background-color', t['zebra'])]} for s in zebra]
    styles += [{'selector': s, 'props': [('background-color', t['hover'])]} for s in hover]

    if sticky_first_col:
        styles += [
            {'selector': 'tbody td:first-child', 'props': [('position', 'sticky'), ('left', '0'), ('z-index', '1'),
                                                           ('max-width', '11rem'), ('box-shadow', f"1px 0 0 {t['line']}")]},
            {'selector': 'thead th:first-child', 'props': [('left', '0'), ('z-index', '4')]},
        ]

    if bold_first_col:
        styles += [{'selector': 'tbody td:first-child, tbody th:first-child', 'props': [('font-weight', '600')]}]

    offset  = 1 if index else 0
    visible = list(df.columns)

    right = {c for c in df.columns if is_num(df[c]) and df[c].dtype != bool}
    right |= set(right_cols)
    
    for name in right:
        n = visible.index(name) + 1 + offset
        styles += [
            {'selector': f'thead th:nth-child({n})', 'props': [('text-align', 'right')]},
            {'selector': f'tbody td:nth-child({n})', 'props': [('text-align', 'right')]},
        ]

    for name in nowrap_cols:
        n = visible.index(name) + 1 + offset
        styles += [{'selector': f'tbody td:nth-child({n})',
                    'props': [('white-space', 'nowrap'), ('overflow-wrap', 'normal')]}]

    box  = f'max-height:{max_height}; ' if max_height else ''
    html = re.sub(r'\n\s*\n', '\n', styler.set_table_styles(styles).to_html())
    
    outer, shadow, bg = t['outer'], t['shadow'], t['body_bg']
    return (f'<div style="container-type:inline-size; overflow:auto; max-width:100%; {box}'
            f'border:1px solid {outer}; border-radius:8px; box-shadow:{shadow}; background:{bg};">{html}</div>')


def _fig_to_img_html(fig, alt, dpi=None, transparent=True, width=None, fill=False, tight=False):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', transparent=transparent, dpi=dpi or cfg.DEV.chart_dpi, 
                bbox_inches='tight' if tight else None,
                facecolor='none' if transparent else fig.get_facecolor())
    plt.close(fig)
    img = base64.b64encode(buf.getvalue()).decode('utf-8')
    width = f'width:{width};' if width else 'max-width:100%;'
    return f'<img src="data:image/png;base64,{img}" alt="{alt}" style="{width}height:auto" />'


def _get_code_from_eval(eval_fn):
  """
  Extract the code string from an eval function or lambda.
  Cleans up dictionary keys and multiline wrappers.
  """
  try:
    lines, _ = inspect.getsourcelines(eval_fn)
    full_source = ''.join(lines).strip()

    lambda_idx = full_source.find('lambda')
    if lambda_idx != -1:
      colon_idx = full_source.find(':', lambda_idx)
      if colon_idx != -1:
        expr = full_source[colon_idx + 1 :]
        return expr.strip().rstrip(',')

    return full_source
  except (TypeError, OSError):
    return 'lambda'


def _display_txt_as_md(file_path):
    console = Console()
    try:
        text_content   = _read_from_md(file_path)
        formatted_text = re.sub(r"(?=R\d{2}_)", "\n", text_content)
        formatted_text = formatted_text.lstrip("\n")
        
        md = Markdown(formatted_text)
        console.print(md)
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found.")


def _read_from_md(file_path):
  """Reads and returns the report content from the markdown file."""
  with open(file_path, "r", encoding="utf-8") as f:
    return f.read()


def _save_to_md(content, file_path):
    """
    Saves the compiled report string to a markdown file,
    automatically creating parent directories if they don't exist.
    """
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    return file_path


def _is_date(df_col):
    
    if pd.api.types.is_datetime64_any_dtype(df_col):
        return True
    if pd.api.types.is_numeric_dtype(df_col):
        return False
    non_nulls = df_col.dropna()
    if non_nulls.empty:
        return False
    
    # Looks for standard separators like 2023-01-01, 12/31/2025, or 15.08.2024:
    date_pattern = re.compile(r'^\d{2,4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}')    
    sample = non_nulls.astype(str).head(100)
    matches_pattern = sample.apply(lambda x: bool(date_pattern.search(x))).mean() > 0.5
    
    if matches_pattern:
        try:
            parsed = pd.to_datetime(sample, errors='coerce')
            return parsed.notnull().mean() > 0.5
        except (TypeError, ValueError, AttributeError):
            return False
            
    return False


def _to_dt(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, format='mixed')


def record_zip(path, name='recorded.zip', folders=('snippets', 'outputs')):
    base = Path(path).resolve()
    out, tmp = (base / name).resolve(), (base / f'{name}.tmp').resolve()
    skipped = 0

    try:
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for folder in folders:
                src = base / folder
                if not src.is_dir():
                    continue
                for p in sorted(src.rglob('*')):
                    if not p.is_file():
                        continue
                    try:
                        z.write(p, p.relative_to(base).as_posix())
                    except OSError:
                        skipped += 1
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)

    try:
        href = out.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        href = out.as_posix()

    html = f'<a href="{escape(href)}" download="{escape(name)}">{escape(name)}</a>'
    if skipped:
        html = f'<p class="warn">Warning: {skipped} file(s) skipped during zip.</p>' + html

    return HTML(html)


def _build_legend(items):
    """items: {term: meaning} -> one themed legend line."""
    body = ' · '.join(f'<b>{k}</b>: {v}' for k, v in items.items())
    return f'<p class="legend"><b>Legend</b> · {body}</p>'


def get_commit_label(repo_dir):
    """'v0.2.0' on an exact tag, else the short SHA (plus '+' if ahead of the last tag)."""
    def git(*args):
        r = subprocess.run(['git', '-C', str(repo_dir), *args], check=False, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ''
    sha = git('rev-parse', '--short', 'HEAD')
    tag = git('describe', '--tags', '--exact-match')
    if tag:
        return f'{tag} · {sha}'
    last = git('describe', '--tags', '--abbrev=0')
    return f'{last}+ · {sha}' if last else sha


def _sort_cat(col_name, cat_order):
    """Sort categorical"""
    return lambda df: df[col_name].astype(CategoricalDtype(categories=cat_order, ordered=True))


def get_metric_shift(raw_series, proc_series, func):
    """Compute raw value, processed value, and % change (processed vs raw)."""
    raw_val, proc_val = func(raw_series), func(proc_series)
    return raw_val, proc_val, proc_val / raw_val - 1
    

def get_iso_date(df, date_col_name):
    """
    Replace mixed date values with ISO format.
    Raises ValueError if any unparsed values or nulls are detected.
    """
    out = df.copy()
    new_col_name = date_col_name + '_iso'
    
    parsed_dates = pd.to_datetime(
        out[date_col_name], 
        format='mixed', 
        errors='coerce'
    )

    unparsed_sample = out.loc[parsed_dates.isna(), date_col_name].unique()[:5]
    
    nat_count = parsed_dates.isna().sum()
    if nat_count > 0:
        raise ValueError(
            f"Date parsing error: Found {nat_count} unparsed or missing entry(ies) "
            f"in column '{date_col_name}'. First 5: {unparsed_sample}"
        )
    
    out[new_col_name] = parsed_dates.dt.strftime('%Y-%m-%d')
    out = out.drop(columns=date_col_name)
    
    return out


def load_input(path_in_files: dict, spec: cfg.CellSpec, suffix: str = '', **kwargs) -> pd.DataFrame:
    """Resolve file_id from spec and dispatch to the matching pandas reader."""
    
    assert isinstance(path_in_files, dict), f'Expected PATH_IN_FILES dict, got {type(path_in_files).__name__}'

    fid     = spec.file_id(suffix)
    base    = spec.file_id()
    matches = sorted(k for k in path_in_files if k == base or k.startswith(f'{base}_'))

    assert fid in path_in_files, (
        f'File ID not found in PATH_IN_FILES: {fid!r}. \n'
        f'Available for {base!r}: {matches or list(path_in_files)}'
    )

    path = Path(path_in_files[fid])
    ext  = path.suffix.lower()
    assert ext in cfg.LOADERS, f'Unsupported file extension {ext!r} for {path.name}'

    return cfg.LOADERS[ext](path, **kwargs)


def fmt_signed_usd(val: float) -> str:
    return f'{"+" if val > 0 else "-" if val < 0 else ''}${abs(val):,.2f}'


def fmt_floor_pct(v: float) -> str:
    return f'{math.floor(v * 1000) / 10:.1f}%'


def print_identifiers(namespace: dict | None) -> None:
    ns = namespace if namespace is not None else globals()
    skip = frozenset({'In', 'Out', 'exit', 'quit', 'get_ipython', 'print_identifiers'})
    names = sorted(
        (
            k for k in ns if
            not k.startswith('_') and
            k not in skip and
            not isinstance(ns[k], ModuleType) and
            not callable(ns[k])
        ),
        key=lambda s: s.encode('utf-8'),
    )
    print('Constants and variables in namespace:')
    for name in names:
        print(f'- {name}')
    print()
    return None


# code cells ..............................................................................................

class _CellMeta(NamedTuple):
    task_id     : str
    task_title  : str
    task_prompt : str
    path_out    : Path | None


def get_cell_meta(path_out_reports, spec: cfg.CellSpec, show_title=False):
    """Get cell metadata from the registry: task_id, task_title, path_out. Fails loudly on unregistered input."""
    assert spec.action == cfg.NO_ACTION or spec.action in cfg.ACTIONS[spec.task_key], (
        f'{spec.action!r} is not registered for {spec.program} {spec.kind} {spec.module}.{spec.task}'
    )
    tid = make_task_id(spec.track, cfg.PROGRAMS[spec.program].code, spec.kind, spec.module, spec.task)
    title = (f'<h3 class="tt">{cfg.KINDS[spec.kind]} {spec.module}.{spec.task} · '
             f'{cfg.TASK_TITLES[spec.task_key]}</h3>') if show_title else ''
    text   = TASK_PROMPTS.get(spec.master_task_id, '')
    prompt = _render_task_prompt(text, show_title)
    return _CellMeta(tid, title, prompt, path_out_reports.get(tid))


def _render_task_prompt(text: str, show_title: bool = True) -> str:
    if not (show_title and text):
        return ''
    return (
        f'<div class="prompt">\n\n'
            f'<div class="prompt-title">Task Prompt</div>\n\n'
                f'{text}\n\n'
        f'</div>'
    )


def finish_cell(spec: cfg.CellSpec, meta: _CellMeta, report_text, dev_render_md=None):
    """Close a task cell: show the report, save it, and (in dev mode) read it back."""
    if dev_render_md is None:
        dev_render_md = cfg.DEV.render_md
    _render_cell(spec, meta, report_text)
    if not meta.path_out:
        return
    _save_to_md(report_text, meta.path_out)
    if dev_render_md:
        _display_txt_as_md(meta.path_out)
    return


def _render_cell(spec: cfg.CellSpec, meta: _CellMeta, report_text):
    anchors = f"<a id='{meta.task_id}'></a>" if spec.is_first_action_in_task else ''
    if spec.action != cfg.NO_ACTION:
        anchors += f"<a id='{make_snippet_id(meta.task_id, spec.action)}'></a>"
    eyebrow_suffix = f' · {cfg.KINDS[spec.kind]} {spec.module}.{spec.task}' if not meta.task_title else ''
    title_html  = f'{meta.task_title}'
    prompt_html = f'{meta.task_prompt}'
    display_markdown(cfg.CODE_HEADER.format(
        anchors=anchors, track=spec.track.lower(), TRACK=spec.track.upper(), eyebrow_suffix=eyebrow_suffix,
        task_title=title_html, task_prompt=prompt_html, smooth_hr=cfg.SMOOTH_HR, report=report_text), raw=True)


# --- LLM • (Analyst, Reviewer) selection ---

@cache
def get_llm_info(keys: tuple) -> tuple[dict[str, cfg.LLMProvider], cfg.LLMTeam]:
    """Populate providers once; failures degrade to conn=None. Never raises."""
    providers = _populate_llm_providers(cfg.LLM_SPECS, dict(keys))
    return providers, _select_llm_team(providers)


def _select_llm_team(by_name: dict[str, cfg.LLMProvider]) -> cfg.LLMTeam:
    """Select `(analyst, reviewer)` using configured priority queues."""
    analyst  = _pick_llm_model(by_name, cfg.LLM_ANALYST_PRIORITY)
    reviewer = _pick_llm_model(by_name, cfg.LLM_REVIEWER_PRIORITY, exclude=analyst)
    return cfg.LLMTeam(analyst, reviewer)


def _pick_llm_model(
    providers_by_name: dict[str, cfg.LLMProvider],
    priority: tuple[str, ...],
    exclude: tuple[str, str] | None = None,
) -> tuple[str, str] | None:
    """
    Return `(provider_name, model_id)` for the first usable provider in `priority`.
    With `exclude`, skip every model of the same family. Returns `None` if nothing fits.
    """
    banned = _family(exclude[1]) if exclude else None
    for name in priority:
        provider = providers_by_name.get(name)
        if provider is None or provider.conn is None:
            continue

        for model_id in _provider_candidates(provider):
            if banned is None or _family(model_id) != banned:
                return name, model_id
                
        return None


def _provider_candidates(provider: cfg.LLMProvider) -> list[str]:
    """Chat-capable models, best-ranked first; the fallback only if the list is empty."""
    candidates = (
        _rank_chat_models(provider.models) or
        ([provider.fallback] if provider.fallback else [])
    )
    return candidates


def _family(model_id: str) -> str:
    low = model_id.lower()
    return next((f for f in cfg.LLM_FAMILIES if f in low), low)


# --- LLM • initialization ---

def _populate_llm_providers(
    providers: tuple[cfg.LLMProvider, ...],
    api_keys: dict[str, str],
) -> dict[str, cfg.LLMProvider]:
    return {p.name: _populate_llm_provider(p, api_keys.get(p.name, '')) for p in providers}

def _populate_llm_provider(provider: cfg.LLMProvider, api_key: str) -> cfg.LLMProvider:
    keyed = replace(provider, api_key=api_key)
    if not api_key:
        print(f'WARNING: no API key for {provider.name}; skipped')
        return keyed
    try:
        conn   = _connect_llm_provider(keyed)
        models = _get_llm_models(conn)
    except OpenAIError as e:
        print(f'WARNING: {provider.name} unavailable ({type(e).__name__})')
        return keyed
    basic_model = _get_basic_llm_model(models, keyed.fallback)
    return replace(
        keyed,
        conn=conn,
        models=models,
        basic_model=basic_model,
    )


def _connect_llm_provider(provider: cfg.LLMProvider) -> OpenAI:
    return OpenAI(
        base_url=provider.url,
        api_key=provider.api_key,
    )


def _get_llm_models(llm_conn: OpenAI) -> list:
    return sorted(m.id for m in llm_conn.models.list())


def _get_basic_llm_model(models: list[str], fallback: str) -> str:
    """Return the top-ranked chat model, or `fallback`."""
    ranked = _rank_chat_models(models)
    return ranked[0] if ranked else fallback


def _rank_llm_models(model_id: str) -> tuple[int, int, str]:
    low = model_id.lower()
    tier = next(
        (idx for idx, tok in enumerate(cfg.LLM_TIER_PRIORITY) if tok in low),
        len(cfg.LLM_TIER_PRIORITY),
    )
    is_preview = int('preview' in low or 'exp' in low)
    return (tier, is_preview, model_id)


def _rank_chat_models(models: list[str]) -> list[str]:
    """Drop non-chat models, then sort best-ranked first."""
    kept = [m for m in models if not any(t in m.lower() for t in cfg.LLM_EXCLUDED_TOKENS)]
    return sorted(kept, key=_rank_llm_models)


# Data Profiling ..............................................................................

class _ProfileResult(NamedTuple):
    table         : object
    legend        : str    = ''
    analysis      : str    = ''
    report        : str    = ''
    report_help   : str    = ''
    see_also      : str    = ''
    formats       : dict   | None = None
    styled        : object | None = None
    distributions : object | None = None
    table_kw      : dict   | None = None

    def sections(self, show_help=False):
        parts = [
            self.styled,
            self.legend,
            self.see_also,
            self.analysis,
            self.report,
            self.report_help if show_help else '',
            self.distributions
        ]
        return [p for p in parts if p]


# --- Data Profiling • versions ---

@_versioned('get_data_profile', 1)
def _get_data_profile(df):

    total_rows = len(df)
    
    column_name  = list(df.columns)
    non_null_cnt = [df[col].notnull().sum() for col in df]
    null_pct     = [f"{(1 - cnt / total_rows):.1%}" if total_rows > 0 else '0.0%' for cnt in non_null_cnt]
    data_type    = [str(df[col].dtype) for col in df]

    p_mean   = [f'{df[col].mean():.1f}'   if (is_num(df[col]) and not is_bool(df[col])) else '---' for col in df]
    p_median = [f'{df[col].median():.1f}' if (is_num(df[col]) and not is_bool(df[col])) else '---' for col in df]
    p_min    = [f'{df[col].min():.1f}'    if (is_num(df[col]) and not is_bool(df[col])) else '---' for col in df]
    p_max    = [f'{df[col].max():.1f}'    if (is_num(df[col]) and not is_bool(df[col])) else '---' for col in df]
    
    profile_data = (
        pd.DataFrame(
            zip(
                column_name,
                data_type,
                null_pct,
                non_null_cnt,
                p_mean,
                p_median,
                p_min,
                p_max,
            ),
            columns=[
                'column_name',
                'data_type',
                'null_pct',
                'non_null_cnt',
                'mean',
                'median',
                'min',
                'max',
            ],
        )
        .sort_values(
            by=['data_type', 'column_name'],
            ascending=True,
        )
        .reset_index(drop=True)
    )
    
    profile_df = profile_data.rename(
        columns={
              'column_name'    : 'Column'
            , 'dtype'          : 'dType'
            , 'null_pct'       : 'Null'
            , 'non_null_cnt'   : 'nNulls'
            , 'mean'           : 'Mean'
            , 'median'         : 'Median'
            , 'min'            : 'Min'
            , 'max'            : 'Max'
        }
    )

    profile_see_also = _build_see_also('get_data_profile', 1, 'Data Profiling')

    return _ProfileResult(
        table    = profile_df, 
        see_also = profile_see_also
    )


@_versioned('get_data_profile', 2)
def _get_data_profile(df):

    
    def _fmt_value(x, kind, is_pct=False):
        if is_pct:
            return f'{x:.0%}'
        if kind == 'date':
            return x.date().isoformat()
        if kind == 'date':
            return x.date().isoformat()
        x = float(x)
        if kind == 'int':
            return int(x) if x.is_integer() else round(x, 1)
        return round(x, 2)
        

    p = {
        'column_name'    : [],
        'core_profile'   : [],
        'non_null_cnt'   : [],
        'null_pct'       : [],
        'field_subclass' : [],
        'field_class'    : [],
        'data_type'      : [],
    }
    
    for c in df:
        
        non_null_cnt = df[c].notnull().sum()
        
        p['column_name']   .append(c)
        p['non_null_cnt']  .append(non_null_cnt)
        p['null_pct']      .append(f"{(1 - non_null_cnt / len(df)):.1%}")
        p['field_subclass'].append(_get_field_subclass(df[c]))
        p['field_class']   .append(_get_field_class(df[c]))
        p['data_type']     .append(str(df[c].dtype))    
   
    for col, f_class, f_subclass in zip(df.columns, p['field_class'], p['field_subclass']):
        
        txt = ''
        
        if f_class == 'num':
            
            is_dt  = _is_date(df[col])
            kind   = 'date' if is_dt else ('int' if is_int(df[col]) else 'float')
            series = _to_dt(df[col]) if is_dt else df[col]

            prefix = ('[rcv]-' if not is_dt else '') + '[mean]-[q0-25-50-75-100]]⸺'
            
            try:
                mean_val  =  _fmt_value(series.mean(), kind)
                quantiles = [_fmt_value(q, kind) for q in series.quantile(cfg.CORE_DISTRIBUTION)]

                if is_dt:
                    payload = [[mean_val], quantiles]
                    
                else:
                    iqr     = quantiles[3] - quantiles[1]
                    median  = quantiles[2]
                    rcv     = _fmt_value(3/4 * iqr / median, kind, is_pct=True)
                    payload = [[rcv], [mean_val], quantiles]

                txt = prefix + str(payload).replace("'", "")
            
            except (TypeError, ValueError, AttributeError) as e:
                txt += f'error ({type(e).__name__})'
                
        else:
            if f_subclass == 'high-cardinality':
                pct_unique = int(100.0 * df[col].nunique() / len(df[col]))
                txt += f'% unique: {pct_unique}'
                
            elif f_subclass == 'low-cardinality':
                freq_pct = (df[col].value_counts() / df[col].notnull().sum()).map(lambda x: f"{x:.0%}")
                txt += str(freq_pct.to_dict()).replace("'", "")
                
            else:
                txt += 'error'

        p['core_profile'].append(txt)
    
    profile_data = (
        pd.DataFrame(p)
        .sort_values(
            by=['field_class', 'field_subclass'],
            ascending=False,
        )
        .assign(
            field_class   =_sort_cat('field_class'   , cfg.PROFILE_CLASS_ORDER   ),
            field_subclass=_sort_cat('field_subclass', cfg.PROFILE_SUBCLASS_ORDER),
        )
        .reset_index(drop=True)
    )
    
    profile_df = profile_data.rename(
        columns={
              'column_name'    : 'Column'
            , 'core_profile'   : 'Core profile'
            , 'non_null_cnt'   : 'nNulls'
            , 'null_pct'       : 'Null'
            , 'field_subclass' : 'Subclass'
            , 'field_class'    : 'Class'
            , 'data_type'      : 'dType'
        }
    )

    profile_legend_items = _get_profile_legend_items(cfg.PROFILE_LEGEND, profile_df)
    profile_legend = _build_legend(profile_legend_items)
    profile_report, profile_report_help = use('_get_profile_report', 1)(cfg, profile_data)

    profile_see_also = _build_see_also('get_data_profile', 2, 'Data Profiling')

    return _ProfileResult(
        table       = profile_df, 
        legend      = profile_legend, 
        report      = profile_report,
        report_help = profile_report_help,
        see_also    = profile_see_also,
    )


@_versioned('get_data_profile', 3)
def _get_data_profile(df, track):

    warnings.filterwarnings('ignore', message='.*Parsing dates.*', category=UserWarning)

    def _fmt_value(x, kind):
        if kind == 'date':
            return x.date().isoformat()
        x = float(x)
        if kind == 'int':
            return f'{int(x):,}' if x.is_integer() else f'{x:,.1f}'
        return f'{x:,.2f}'


    p = {
        'column_name'    : [],
        'core_profile'   : [],
        'non_null_cnt'   : [],
        'null_pct'       : [],
        'field_subclass' : [],
        'field_class'    : [],
        'data_type'      : [],
        'outlier_cnt'    : [],
    }
    
    for c in df:
        
        non_null_cnt = df[c].notnull().sum()
        
        p['column_name']   .append(c)
        p['non_null_cnt']  .append(non_null_cnt)
        p['null_pct']      .append(1 - int(non_null_cnt) / len(df))
        p['field_subclass'].append(_get_field_subclass(df[c]))
        p['field_class']   .append(_get_field_class(df[c]))
        p['data_type']     .append(str(df[c].dtype))
    
    date_fmt_warn_cols = []
   
    for col, f_class, f_subclass in zip(df.columns, p['field_class'], p['field_subclass']):
        
        txt, n_out = '', 0
        
        if f_class == 'num':
            
            is_dt  = _is_date(df[col])
            kind   = 'date' if is_dt else ('int' if is_int(df[col]) else 'float')

            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter('always')
                series = _to_dt(df[col]) if is_dt else df[col]
            
            if is_dt:
                parsing_warnings = [str(warn.message) for warn in w if 'Parsing dates' in str(warn.message)]
                if parsing_warnings:
                    date_fmt_warn_cols.append(f'{col}: {parsing_warnings}')

            try:
                q     = series.quantile(cfg.CORE_DISTRIBUTION)
                parts = [('mean', _fmt_value(series.mean(), kind)),
                         ('q0-25-50-75-100', ', '.join(str(_fmt_value(v, kind)) for v in q))]

                if not is_dt:
                    q1, med, q3 = q.iloc[1], q.iloc[2], q.iloc[3]
                    iqr    = q3 - q1
                    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                    n_lo, n_hi = int((series < lo).sum()), int((series > hi).sum())
                    n_out = n_lo + n_hi
                    out = ', '.join(s for s in (
                        f'<{_fmt_value(lo, kind)}: {n_lo:,}' if n_lo else '',
                        f'>{_fmt_value(hi, kind)}: {n_hi:,}' if n_hi else '') if s) or 'none'
                    parts.insert(0, ('out', out))
                    parts.insert(0, ('rcv', f'{0.75 * iqr / med:,.0%}' if med else 'n/a'))

                txt = ( '-'.join(f'[{n}]' for n, _ in parts) + '⸺['
                     + ', '.join(f'[{v}]' for _, v in parts) + ']')

            except (TypeError, ValueError, AttributeError) as e:
                txt = f'error ({type(e).__name__})'
                
        else:
            if f_subclass == 'high-cardinality':
                pct_unique = int(100.0 * df[col].nunique() / len(df[col]))
                txt += f'% unique: {pct_unique}'
                
            elif f_subclass == 'low-cardinality':
                freq_pct = (df[col].value_counts() / df[col].notnull().sum()).map(lambda x: f"{x:.0%}")
                txt += str(freq_pct.to_dict()).replace("'", "")
                
            else:
                txt += 'error'
                    
        p['core_profile'].append(txt)
        p['outlier_cnt'] .append(n_out)

    if date_fmt_warn_cols:
        date_assessment = (f'**Date format** warnings found, further inspection recommended (columns: {date_fmt_warn_cols}).')
    else:
        date_assessment = '**Date format** was confirmed consistent for the entire dataset.'
    
    profile_data = (
        pd.DataFrame(p)
        .sort_values(
            by=['field_class', 'field_subclass'],
            ascending=False,
        )
        .assign(
            field_class   =_sort_cat('field_class'   , cfg.PROFILE_CLASS_ORDER   ),
            field_subclass=_sort_cat('field_subclass', cfg.PROFILE_SUBCLASS_ORDER),
        )
        .reset_index(drop=True)
    )
    
    profile_df = profile_data.drop(columns='outlier_cnt').rename(
        columns={
              'column_name'    : 'Column'
            , 'core_profile'   : 'Core profile'
            , 'non_null_cnt'   : 'nNulls'
            , 'null_pct'       : 'Null'
            , 'field_subclass' : 'Subclass'
            , 'field_class'    : 'Class'
            , 'data_type'      : 'dType'
        }
    )

    profile_legend_items = _get_profile_legend_items(cfg.PROFILE_LEGEND, profile_df)
    profile_legend = _build_legend(profile_legend_items)
    profile_report, profile_report_help = use('_get_profile_report', 1)(cfg, profile_data, date_assessment)
    profile_distributions = _get_distributions_html(df, track, show_box_plot=True)

    profile_styled = _style_profile_table(profile_df, track)

    profile_see_also = _build_see_also('get_data_profile', 3, 'Data Profiling')

    return _ProfileResult(
        table         = profile_df,
        legend        = profile_legend,
        report        = profile_report,
        report_help   = profile_report_help,
        distributions = profile_distributions,
        styled        = profile_styled,
        see_also      = profile_see_also,
        formats       = cfg.PROFILE_FMT,
        table_kw      = cfg.PROFILE_TABLE_KW,
    )


@_versioned('get_data_profile', 4)   # current
def _get_data_profile(df: pd.DataFrame, track, show_std: bool = False):
    warnings.filterwarnings('ignore', message='.*Parsing dates.*', category=UserWarning)

    stats_list = field_stats_from_frame(df)
    n_rows     = max(len(df), 1)

    core_profiles = {
        st.name: _get_core_profile(
            cfg, df, st.name,
            'num' if st.subclass in {'integer', 'float', 'date'} else 'cat',
            st.subclass, show_std=show_std,
        )[0]
        for st in stats_list
    }

    rows = [
        {
            'column_name'    : st.name,
            'core_profile'   : core_profiles[st.name],
            'unique_pct'     : st.unique_count / n_rows,
            'null_pct'       : st.null_count / n_rows,
            'non_null_cnt'   : st.non_null_count,
            'field_subclass' : st.subclass,
            'field_class'    : 'num' if st.subclass in {'integer', 'float', 'date'} else 'cat',
            'data_type'      : str(df[st.name].dtype),
        }
        for st in stats_list
    ]

    profile_data = (
        pd.DataFrame(rows)
        .sort_values(by=['field_class', 'field_subclass'], ascending=False)
        .assign(
            field_class    = _sort_cat('field_class'   , cfg.PROFILE_CLASS_ORDER   ),
            field_subclass = _sort_cat('field_subclass', cfg.PROFILE_SUBCLASS_ORDER),
        )
        .reset_index(drop=True)
    )

    profile_df = profile_data.rename(columns={
        'column_name': 'Column', 'core_profile': 'Core profile', 'unique_pct': 'Unique', 'null_pct': 'Null',
        'non_null_cnt': 'nNulls', 'field_subclass': 'Subclass', 'field_class': 'Class', 'data_type': 'dType',
    })

    duplicate_row_cnt = int(df.duplicated().sum())
    date_assessment   = '**Date format** was confirmed consistent for the entire dataset.'

    profile_legend_items  = _get_profile_legend_items(cfg.PROFILE_LEGEND, profile_df)
    profile_legend        = _build_legend(profile_legend_items)
    profile_report        = use('_get_profile_report', 2)(cfg, stats_list, date_assessment, duplicate_row_cnt)
    profile_distributions = _get_distributions_html(df, track, show_box_plot=True)
    profile_styled        = _style_profile_table(profile_df, track)
    profile_see_also      = _build_see_also('get_data_profile', 4, 'Data Profiling')

    return _ProfileResult(
        table         = profile_df,
        legend        = profile_legend,
        report        = profile_report,
        distributions = profile_distributions,
        styled        = profile_styled,
        see_also      = profile_see_also,
        formats       = cfg.PROFILE_FMT,
        table_kw      = cfg.PROFILE_TABLE_KW,
    )


# --- facts ---

def coerce_dates(s: pd.Series) -> pd.Series:
    return _to_dt(s) if _is_date(s) else s


@dataclass(frozen=True)
class FieldStats:
    """Everything the renderers need about one field, computed once from the data (no text parsing)."""
    name         : str
    subclass     : str
    row_count    : int
    null_count   : int
    unique_count : int
    min_val      : Any = None
    max_val      : Any = None
    mean         : float | None = None
    median       : float | None = None
    q1           : float | None = None
    q3           : float | None = None
    mode         : Any = None
    mode_count   : int = 0
    outlier_count   : int = 0
    value_counts    : tuple[tuple[str, int], ...] = ()   # (label, count), most frequent first
    label_variants  : tuple[str, ...] = ()               # labels that collide after strip + casefold
    sentinel_hits   : tuple[tuple[str, int], ...] = ()   # (ISO date, occurrences)

    @property
    def non_null_count(self) -> int:
        return self.row_count - self.null_count

    @property
    def null_pct(self) -> float:
        return 100 * self.null_count / self.row_count if self.row_count else 0.0

    @property
    def unique_pct(self) -> float:
        return 100 * self.unique_count / self.non_null_count if self.non_null_count else 0.0

    @property
    def iqr(self) -> float | None:
        return None if self.q1 is None else self.q3 - self.q1

    @classmethod
    def from_series(cls, s: pd.Series, low_card_threshold: int = cfg.LOW_CARD_THRESHOLD.value) -> FieldStats:
        s        = coerce_dates(s)
        clean    = s.dropna()
        subclass = classify_series(s, low_card_threshold)
        extra = {
            'integer'         : _numeric_facts,
            'float'           : _numeric_facts,
            'date'            : _date_facts,
            'low-cardinality' : _label_facts,
        }.get(subclass, lambda _: {})(clean)
        return cls(
            name=str(s.name), subclass=subclass, row_count=len(s),
            null_count=int(s.isna().sum()), unique_count=int(clean.nunique()), **extra,
        )


def field_stats_from_frame(df: pd.DataFrame) -> list[FieldStats]:
    return [FieldStats.from_series(df[c]) for c in df.columns]


def classify_series(s: pd.Series, low_card_threshold: int = cfg.LOW_CARD_THRESHOLD.value) -> str:
    if pd.api.types.is_bool_dtype(s):
        return 'low-cardinality'
    if pd.api.types.is_datetime64_any_dtype(s):
        return 'date'
    if pd.api.types.is_numeric_dtype(s):
        if pd.api.types.is_integer_dtype(s):
            return 'integer'
        clean = s.dropna()   # integers read as float because of NaN still count as integers
        return 'integer' if len(clean) and (clean % 1 == 0).all() else 'float'
    return 'low-cardinality' if s.nunique() <= low_card_threshold else 'high-cardinality'


def _numeric_facts(clean: pd.Series) -> dict:
    if clean.empty:
        return {}
    x = clean.astype(float)
    q1, median, q3 = (float(v) for v in x.quantile([0.25, 0.5, 0.75]))
    low, high = q1 - cfg.IQR_FENCE * (q3 - q1), q3 + cfg.IQR_FENCE * (q3 - q1)
    mode = clean.mode().iloc[0]   # ties: the smallest value
    return dict(
        min_val=float(x.min()), max_val=float(x.max()), mean=float(x.mean()), median=median, q1=q1, q3=q3,
        mode=mode, mode_count=int((clean == mode).sum()),
        outlier_count=int(((x < low) | (x > high)).sum()),
    )


def _date_facts(clean: pd.Series) -> dict:
    if clean.empty:
        return {}
    days = clean.dt.normalize().dt.date
    hits = days[days.isin(cfg.SENTINEL_DATES)].value_counts().sort_index()
    return dict(
        min_val=clean.min(), max_val=clean.max(),
        sentinel_hits=tuple((d.isoformat(), int(n)) for d, n in hits.items()),
    )


def _label_facts(clean: pd.Series) -> dict:
    counts = clean.astype(str).value_counts()
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    groups = defaultdict(set)
    for label in counts.index:
        groups[label.strip().casefold()].add(label)
    variants = sorted(label for g in groups.values() if len(g) > 1 for label in g)
    return dict(value_counts=tuple((k, int(v)) for k, v in ordered), label_variants=tuple(variants))


# --- templates ---

def get_template(subclass: str, slot: str, variant: str | None = None, **context: object) -> str:
    """Look the template up by subclass, fall back to '*', pick the variant, fill the placeholders."""
    template = cfg.PROFILE_ANALYSIS_TEMPLATES.get(subclass, {}).get(slot)
    if template is None:
        template = cfg.PROFILE_ANALYSIS_TEMPLATES['*'][slot]   # KeyError: unknown slot
    if isinstance(template, dict):
        template = template[variant]
    return template.format(**context)


def _context(st: FieldStats) -> dict[str, object]:
    hits    = st.sentinel_hits
    is_date = st.subclass == 'date' and st.min_val is not None
    return {
        'min_val': 'n/a' if is_date else _fmt_num(st.min_val), 'max_val': 'n/a' if is_date else _fmt_num(st.max_val),
        'mean': _fmt_num(st.mean), 'median': _fmt_num(st.median), 'iqr': _fmt_num(st.iqr),
        'mode_val': _fmt_num(st.mode) if st.mode is not None else 'n/a',
        'mode_count': _plural(st.mode_count, 'occurrence'),
        'suffix': _matched_suffix(st.name, cfg.SKIP_SUMMARY_SUFFIXES.value) or '',
        'outliers': _plural(st.outlier_count, 'value'),
        'min_date': str(st.min_val.date()) if is_date else 'n/a',
        'max_date': str(st.max_val.date()) if is_date else 'n/a',
        'span_days': _plural(1 + (st.max_val.normalize() - st.min_val.normalize()).days, 'day') if is_date else '',
        'sentinel_occurrences': _plural(sum(n for _, n in hits), 'occurrence'),
        'sentinel_examples': ', '.join(d for d, _ in hits),
        'value_counts_summary': ', '.join(f'{k} ({v:,})' for k, v in st.value_counts),
        'variant_examples': ', '.join(repr(v) for v in st.label_variants),
        'unique_count': st.unique_count, 'non_null_count': st.non_null_count,
        'unique_pct': _fmt_pct(st.unique_pct), 'null_pct': _fmt_pct(st.null_pct), 'expected_pct': '100',
        'nulls': _plural(st.null_count, 'null'), 'uniques': _plural(st.unique_count, 'unique'),
        'col_lower':            getattr(st, 'col_lower', None) or (st.name.lower() if getattr(st, 'name', None) else ''),
        'len_mode':             getattr(st, 'len_mode', ''),
        'len_min':              getattr(st, 'len_min', ''),
        'len_max':              getattr(st, 'len_max', ''),
        'len_off_mode':         getattr(st, 'len_off_mode', ''),
        'inf_count':            getattr(st, 'inf_count', 0),
        'midnight_pct':         getattr(st, 'midnight_pct', 0.0),
        'hidden_null_examples': getattr(st, 'hidden_null_examples', ''),
    }


def _fmt_num(x: object) -> str:
    if x is None or pd.isna(x):
        return 'n/a'
    x = float(x)
    if x.is_integer():
        return f'{int(x):,}'
    text = f'{x:,.2f}' if abs(x) >= 1 else f'{x:.4g}'
    return text.rstrip('0').rstrip('.') if '.' in text else text


def _fmt_pct(x: float) -> str:
    return f'{x:.1f}'.rstrip('0').rstrip('.')


def _plural(n: int, word: str) -> str:
    return f'{n:,} {word}' + ('' if n == 1 else 's')


def _matched_suffix(name: str, suffixes: Sequence[str]) -> str | None:
    low = name.lower()
    return next((sfx for sfx in suffixes if low.endswith(sfx) or low == sfx.lstrip('_')), None)


# --- renderers: one per field subclass ---

def _line(st: FieldStats, slot: str, variant: str | None = None) -> str:
    return get_template(st.subclass, slot, variant, **_context(st))


def _bullet(st: FieldStats, sentences: list[str]) -> str:
    return f'- `{st.name}`<br>' + ' '.join(sentences)


def _completeness(st: FieldStats, variant: str = 'with_uniques') -> str:
    return _line(st, 'completeness', variant)


def _renderer(fn: Callable[[FieldStats], list[str]]) -> Callable[[FieldStats], str]:
    """Shared wrapper: all-null fields get one line; everything else gets the renderer's sentences."""
    def wrapped(st: FieldStats) -> str:
        sentences = fn(st) if st.non_null_count else [_line(st, 'all_null')]
        return _bullet(st, sentences)
    wrapped.__name__ = fn.__name__
    return wrapped


def _skew_variant(st: FieldStats) -> str:
    scale = st.iqr or (st.max_val - st.min_val) or 1.0
    ratio = (st.mean - st.median) / scale
    if abs(ratio) < cfg.SYM_MAX_RATIO.value:
        return 'balanced'
    direction = 'left' if ratio < 0 else 'right'
    strength = 'sym' if abs(ratio) < cfg.MILD_SKEW_MAX_RATIO.value else 'skew'
    return f'{strength}_{direction}'


@_renderer
def _render_profile_analysis_integer(st: FieldStats) -> list[str]:
    if _matched_suffix(st.name, cfg.SKIP_SUMMARY_SUFFIXES.value):
        return [_line(st, 'id_code_skip'), _line(st, 'minmax'), _line(st, 'mode'), _completeness(st)]
    range_var = 'unusual' if st.outlier_count else 'credible'
    return [
        _line(st, 'position_skew', _skew_variant(st)),
        _line(st, 'range_check', range_var),
        _completeness(st),
    ]


@_renderer
def _render_profile_analysis_float(st: FieldStats) -> list[str]:
    return [
        _line(st, 'position_spread'), _line(st, 'minmax'),
        _line(st, 'outliers', 'present' if st.outlier_count else 'none'), _completeness(st),
    ]


@_renderer
def _render_profile_analysis_date(st: FieldStats) -> list[str]:
    return [_line(st, 'range'), _line(st, 'sentinels', 'present' if st.sentinel_hits else 'none'), _completeness(st)]


@_renderer
def _render_profile_analysis_low_card(st: FieldStats) -> list[str]:
    return [
        _line(st, 'value_counts'),
        _line(st, 'consistency', 'inconsistent' if st.label_variants else 'consistent'),
        _completeness(st),
    ]


@_renderer
def _render_profile_analysis_high_card(st: FieldStats) -> list[str]:
    if not _matched_suffix(st.name, cfg.IDENTIFIER_SUFFIXES.value):
        variant = 'not_identifier'
    else:
        variant = 'expected' if st.unique_count == st.non_null_count else 'below_expected'
    return [_line(st, 'uniqueness', variant), _completeness(st, 'nulls_only')]


_renderers = {
    'integer'          : _render_profile_analysis_integer,
    'float'            : _render_profile_analysis_float,
    'date'             : _render_profile_analysis_date,
    'low-cardinality'  : _render_profile_analysis_low_card,
    'high-cardinality' : _render_profile_analysis_high_card,
}
assert set(_renderers) == set(cfg.PROFILE_ANALYSIS_SUBCLASSES), 'every registered subclass needs a renderer'


# --- Data Profiling • Table Legend ---

def _get_profile_legend_items(
    legend: dict[str, str],
    profile_df: pd.DataFrame,
) -> dict[str, str]:
    tokens = {c.lower() for c in profile_df.columns}                  # Null, Unique, dType...
    tokens |= {str(v).lower() for v in profile_df['Class'].unique()}  # num, cat
    for s in profile_df['Core profile'].astype(str):                  # rcv, out, mean...
        if '⸺' in s:
            tokens.update(k.lower() for k in re.findall(r'\[([^\[\]]+)\]', s.split('⸺')[0]))
    return {k: v for k, v in legend.items() if k.lower() in tokens}


# --- Data Profiling • Profile Analysis ---

@_versioned('_get_profile_report', 1)
def _get_profile_report(
    cfg: ModuleType,
    df: pd.DataFrame,
    date_assessment: str = '',
    duplicate_row_cnt: int | None = None,
) -> tuple[str, str]:
    total_records = int(df['non_null_cnt'].max())
    profile_summary_bullets = _build_profile_summary_bullets(
        df, total_records, duplicate_row_cnt, date_assessment
    )
    profile_summary = cfg.PROFILE_SUMMARY_TEMPLATE.format(
        total_records=total_records,
        profile_summary_bullets=profile_summary_bullets,
    ).strip()
    profile_analysis = use('render_profile_analysis', 1)(df, cfg).strip()
    return profile_summary, profile_analysis


@_versioned('_get_profile_report', 2)
def _get_profile_report(
    cfg: ModuleType,
    stats_list: Sequence[FieldStats],
    date_assessment: str = '',
    duplicate_row_cnt: int | None = None,
) -> str:
    total_records = max((s.row_count for s in stats_list), default=0)
    profile_summary_bullets = _build_profile_summary_bullets(
        stats_list, total_records, duplicate_row_cnt, date_assessment
    )
    profile_summary = cfg.PROFILE_SUMMARY_TEMPLATE.format(
        total_records=total_records,
        profile_summary_bullets=profile_summary_bullets,
    ).strip()
    profile_analysis = use('render_profile_analysis', 2)(stats_list).strip()
    return f'{profile_summary}\n\n{profile_analysis}'.strip()


# --- Data Profiling • Core Profile ---

def _get_core_profile(
    cfg: ModuleType,
    df: pd.DataFrame,
    col: str,
    f_class: str,
    f_subclass: str,
    show_std: bool = False,
) -> tuple[str, int]:


    def _fmt_value(x, kind):
        if kind == 'date':
            return x.date().isoformat()
        x = float(x)
        if kind == 'int':
            return f'{int(x):,}' if x.is_integer() else f'{x:,.1f}'
        return f'{x:,.2f}'


    txt, n_out = '', 0
    date_fmt_warn_cols = []

    if f_class == 'num':

        is_dt  = _is_date(df[col])
        kind   = 'date' if is_dt else ('int' if is_int(df[col]) else 'float')

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter('always')
            series = _to_dt(df[col]) if is_dt else df[col]

        if is_dt:
            parsing_warnings = [str(warn.message) for warn in w if 'Parsing dates' in str(warn.message)]
            if parsing_warnings:
                date_fmt_warn_cols.append(f'{col}: {parsing_warnings}')

        try:
            q     = series.quantile(cfg.CORE_DISTRIBUTION)
            parts = [('mean', _fmt_value(series.mean(), kind)),
                     ('q0-25-50-75-100', ', '.join(str(_fmt_value(v, kind)) for v in q))]

            if not is_dt:
                q1, med, q3 = q.iloc[1], q.iloc[2], q.iloc[3]
                iqr    = q3 - q1
                lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                n_lo, n_hi = int((series < lo).sum()), int((series > hi).sum())
                n_out = n_lo + n_hi
                out = ', '.join(s for s in (
                    f'<{_fmt_value(lo, kind)}: {n_lo:,}' if n_lo else '',
                    f'>{_fmt_value(hi, kind)}: {n_hi:,}' if n_hi else '') if s) or 'none'
                parts.insert(0, ('out', out))
                parts.insert(0, ('rcv', f'{0.75 * iqr / med:,.0%}' if med else 'n/a'))
                if show_std:
                    parts.insert(0, ('std', f'{_fmt_value(series.std(), kind)}'))

            txt = ( '-'.join(f'[{n}]' for n, _ in parts) + '⸺['
                 + ', '.join(f'[{v}]' for _, v in parts) + ']')

        except (TypeError, ValueError, AttributeError) as e:
            txt = f'error ({type(e).__name__})'

    else:
        if f_subclass == 'high-cardinality':
            pct_unique = int(100.0 * df[col].nunique() / len(df[col]))
            txt += f'% unique: {pct_unique}'

        elif f_subclass == 'low-cardinality':
            freq_pct = (df[col].value_counts() / df[col].notnull().sum()).map(lambda x: f"{x:.0%}")
            txt += str(freq_pct.to_dict()).replace("'", "")

        else:
            txt += 'error'

    return txt, n_out


# --- TDD • Data Profiling: Profile Summary ---

def _build_profile_summary_bullets(
    data: pd.DataFrame | Sequence[FieldStats],
    total_records: int,
    duplicate_row_cnt: int | None,
    date_assessment: str = '',
) -> str:
    bullets = [
        _build_completeness_note(data, total_records),
        _build_uniqueness_note(duplicate_row_cnt),
        _build_outlier_note(data),
        date_assessment,
    ]
    return '\n'.join(f'- {b}' for b in bullets if b)


def _build_completeness_note(
    data: pd.DataFrame | Sequence[FieldStats], total_records: int
) -> str:
    """Return columns with missing values."""
    if isinstance(data, pd.DataFrame):
        incomplete_cols = list(
            data.loc[data['non_null_cnt'] < total_records, 'column_name']
        )
    else:
        incomplete_cols = [
            s.name for s in data if (s.row_count - s.null_count) < total_records
        ]
    if not incomplete_cols:
        return '**No missing values** were found across any of the fields.'
    cols_fmt = ', '.join(f'`{c}`' for c in incomplete_cols)
    return f'**Missing values** were detected in: {cols_fmt}.'


def _build_uniqueness_note(duplicate_row_cnt: int | None) -> str:
    if duplicate_row_cnt is None:
        return ''
    if duplicate_row_cnt == 0:
        return (
            '**No duplicate values** were found across the combination of all fields: '
            '100% uniqueness verified.'
        )
    plural = '' if duplicate_row_cnt == 1 else 's'
    return (
        f'<span class="warn">'
        f'<strong>Duplicates found</strong>: '
        f'{duplicate_row_cnt:,} duplicate row{plural}'
        f'</span>'
    )


def _build_outlier_note(data: pd.DataFrame | Sequence[FieldStats]) -> str:
    if isinstance(data, pd.DataFrame):
        if 'outlier_cnt' not in data.columns:
            return '**No outliers** were found.'
        out_cols = list(data.loc[data['outlier_cnt'] > 0, 'column_name'])
    else:
        out_cols = [s.name for s in data if s.outlier_count > 0]
    if not out_cols:
        return '**No outliers** were found.'
    cols_fmt = ', '.join(f'`{c}`' for c in out_cols)
    return (
        '**Outliers** (beyond 1.5×IQR from the quartiles) were flagged in: '
        f'{cols_fmt}.'
    )


# --- Data Profiling • Helpers ---

def _get_field_subclass(df_col):
    try:
        if _get_field_class(df_col)=='cat':
            if df_col.nunique()<=cfg.LOW_CARD_THRESHOLD.value:
                field_subclass = 'low-cardinality'
            else:
                field_subclass = 'high-cardinality'
        elif _is_date (df_col): field_subclass = 'date'
        elif is_int  (df_col): field_subclass = 'integer'
        elif is_float(df_col): field_subclass = 'float'
        else: return 'unknown'
        return field_subclass
    except NameError:
        return 'unknown field_class'


def _get_field_class(df_col):
    if (not is_num(df_col) and not _is_date(df_col)) or df_col.dtype=='bool':
        field_class = 'cat'
    else:
        field_class = 'num'
    return field_class
    
    
def _get_distributions_html(df, track, show_box_plot=False, max_per_row=6):
    """Histogram per numerical field, plus box plots below them if show_box_plot."""
    
    t = THEMES[track.lower()]
    title_color = t['muted_fg']
    cols = [c for c, s in df.items() if is_num(s) and not pd.api.types.is_bool_dtype(s)]

    def _compact(x, _):
        a = abs(x)
        if a >= 1e6: return f'{x/1e6:g}M'
        if a >= 1e3: return f'{x/1e3:g}k'
        return f'{x:g}'

    def draw_hist(ax, data):
        ax.hist(data, bins=20, color=t['rule'], edgecolor=t['body_bg'])

    def draw_box(ax, data):
        ax.boxplot(data, vert=False, widths=0.6, patch_artist=True,
                   boxprops={'facecolor': t['rule'], 'edgecolor': t['body_fg']},
                   medianprops={'color': t['body_bg'], 'linewidth': 2},
                   whiskerprops={'color': t['body_fg']}, capprops={'color': t['body_fg']},
                   flierprops={
                       'marker': 'o',
                       'markerfacecolor': t['body_fg'],
                       'markeredgecolor': t['body_fg'],
                       'markersize': 4,}
                  )
        ax.set_yticks([])

    def make_img(col):
        data = df[col].dropna()
        rows = 2 if show_box_plot else 1
        fig, axes = plt.subplots(rows, 1, figsize=(3, 2.4 if rows == 1 else 3.2), sharex=True,
                                 gridspec_kw={'height_ratios': [3, 1][:rows], 'hspace': 0.08})
        axes = np.atleast_1d(axes)
        draw_hist(axes[0], data)
        if show_box_plot:
            draw_box(axes[1], data)
        axes[ 0].set_title(col, fontsize=18, color=title_color)
        axes[-1].xaxis.set_major_formatter(FuncFormatter(_compact))
        axes[ 0].yaxis.set_major_formatter(FuncFormatter(_compact))
        for ax in axes:
            ax.tick_params(colors=title_color, labelsize=14)
            ax.spines[['top', 'right']].set_visible(False)
            for s in ('left', 'bottom'):
                ax.spines[s].set_color(t['line'])
            ax.patch.set_alpha(0)
        fig.subplots_adjust(left=0.2, right=0.96, bottom=0.14, top=0.86)
        fig.patch.set_alpha(0)
        return _fig_to_img_html(fig, col)


    def make_rows(items):
        n_rows = math.ceil(len(items) / max_per_row)
        base, extra = divmod(len(items), n_rows)
        rows, start = [], 0
        for i in range(n_rows):
            end = start + base + (1 if i < extra else 0)
            cells = ''.join(f'<div>{x}</div>' for x in items[start:end])
            rows.append(f'<div class="dist-row" style="--n:{max_per_row}">{cells}</div>')
            start = end
        return ''.join(rows)

    if not cols:
        return ''
    items = [make_img(c) for c in cols]
    html  = cfg.SMOOTH_HR + make_rows(items)
    return html


def get_missing_summary(df, target_col, group_col, top_n=cfg.LOW_CARD_THRESHOLD.value):
    """Compute sorted missingness percentage for a dimension as a dictionary."""
    summary = (
        df[target_col]
        .isna()
        .groupby(df[group_col])
        .mean()
        .mul(100)
        .round(2)
        .sort_values(ascending=False)
    )
    if top_n:
        summary = summary.head(top_n)
    return _get_clean_dict(summary.to_dict())


def _get_clean_dict(d):
    """Return a dictionary without string quotation marks on keys."""
    content = ", ".join(f"{k}: {v}" for k, v in d.items())
    return f"{{{content}}}"


def extract_outlier_thresholds(profile: _ProfileResult | pd.DataFrame, col: str) -> tuple[float | None, float | None]:
    """Parse lower and upper Tukey fence thresholds from a column's Core Profile."""
    
    out_val = get_core_profile_stat(profile, col, 'out')

    if out_val is None:
        return None, None

    assert isinstance(out_val, str), f'Unexpected non-string outlier value for {col!r}: {out_val!r}'

    lo_match = re.search(r'<(-?[\d,]+(?:\.\d+)?)', out_val)
    hi_match = re.search  (r'>([\d,]+(?:\.\d+)?)', out_val)

    lo = float(lo_match.group(1).replace(',', '')) if lo_match else None
    hi = float(hi_match.group(1).replace(',', '')) if hi_match else None
    assert lo is not None or hi is not None, f'Could not parse thresholds from {out_val!r}'
    
    return lo, hi


def get_core_profile_stat(
    profile: _ProfileResult | pd.DataFrame,
    column: str,
    *elements: str,
) -> float | str | None | tuple[float | str | None, ...]:
    """Retrieve one or more parsed Core profile metrics for `column`."""
    assert elements, 'Provide at least one element name'
    tbl = profile.table if hasattr(profile, 'table') else profile
    row = tbl.loc[tbl['Column'] == column, 'Core profile']
    assert not row.empty, f'Column {column!r} not found. Available: {tbl["Column"].tolist()}'
    stats = _parse_core_profile(row.iloc[0])

    def _resolve(el: str) -> float | str | None:
        key = el if el in stats else cfg.STAT_ALIASES.get(el, el)
        assert key in stats, f'Element {el!r} not in {column!r} profile. Available: {list(stats)}'
        return stats[key]

    values = tuple(_resolve(el) for el in elements)
    return values[0] if len(values) == 1 else values


def _parse_core_profile(core_str: str) -> dict[str, float | str | None]:
    """Parse '[k1]-[k2]⸺[[v1], [v2]]' into a flat dict with typed numeric values."""
    assert '⸺' in core_str, f'Invalid Core profile format: {core_str!r}'
    schema_part, values_part = core_str.split('⸺', 1)

    keys = re.findall(r'\[([^\]]+)\]', schema_part)
    inner = values_part.strip()[1:-1]
    raw_blocks = re.findall(r'\[([^\]]*)\]', inner)
    assert len(keys) == len(raw_blocks), f'Schema/value count mismatch in {core_str!r}'

    def _coerce(tok: str) -> float | str | None:
        tok = tok.strip()
        if not tok or tok.lower() == 'none':
            return None
        try:
            return float(tok.replace(',', ''))
        except ValueError:
            return tok

    parsed: dict[str, float | str | None] = {}
    for k, val_str in zip(keys, raw_blocks):
        if k.startswith('q') and '-' in k:
            q_labels = [f'q{p}' for p in k[1:].split('-')]
            q_vals = [_coerce(v) for v in re.split(r',\s+', val_str.strip())]
            assert len(q_labels) == len(q_vals), f'Quantile mismatch for {k!r}: {val_str!r}'
            parsed.update(zip(q_labels, q_vals))
        else:
            parsed[k] = _coerce(val_str)
    return parsed


def _style_profile_table(table, track, **kw):
    defaults = {
        'right_cols' : cfg.PROFILE_RIGHT_COLS,
        'nowrap_cols': ('Core profile',),
        'formats'    : cfg.PROFILE_FMT,
    }
    return style_table(table, track, **{**defaults, **kw})

@_versioned('render_profile_analysis', 1)
def render_profile_analysis(
    table: pd.DataFrame,
    cfg: ModuleType,
    fmt_cols=lambda cols: ', '.join(cols),
) -> str:
    assert {'field_class', 'field_subclass', 'column_name'} <= set(table.columns), (
        f'Expected internal profile columns, got {list(table.columns)}')
    num_cols         = table.loc[table['field_class'] == 'num', 'column_name'].tolist()
    low_cardin_cols  = table.loc[table['field_subclass'] == 'low-cardinality', 'column_name'].tolist()
    high_cardin_cols = table.loc[
        (table['field_class'] == 'cat') & (table['field_subclass'] != 'low-cardinality'),
        'column_name',
    ].tolist()
    bullets: list[str] = []
    if num_cols:
        bullets.append(cfg.NUM_BULLET.format(cols=fmt_cols(num_cols)))
    if low_cardin_cols:
        bullets.append(
            cfg.LOW_CARD_BULLET.format(
                cols=fmt_cols(low_cardin_cols),
                thresh=cfg.LOW_CARD_THRESHOLD.value,
            )
        )
    if high_cardin_cols:
        bullets.append(cfg.HIGH_CARD_BULLET.format(cols=fmt_cols(high_cardin_cols)))

    class_bullets = '\n'.join(bullets) if bullets else '- *No profiled fields in this table.*'
    return cfg.PROFILE_ANALYSIS_TEMPLATE.format(class_bullets=class_bullets)


# helpers.py -- profile analysis part --------------------------------------------------------------------

# --- facts ---

@dataclass(frozen=True)
class FieldStats:
    """Everything the renderers need about one field, computed once from the data (no text parsing)."""
    name           : str
    subclass       : str
    row_count      : int
    null_count     : int
    unique_count   : int
    min_val        : int | float | pd.Timestamp | None = None
    max_val        : int | float | pd.Timestamp | None = None
    mean           : float | None = None
    median         : float | None = None
    q1             : float | None = None
    q3             : float | None = None
    mode           : int | float | None = None
    mode_count     : int = 0
    outlier_count  : int = 0
    inf_count      : int = 0                                 # numeric: +/-inf, left out of the statistics
    negative_count : int = 0
    implicit_id    : bool = False                            # integers: unique and an unbroken sequence
    sentinel_hits  : tuple[tuple[str, int], ...] = ()        # dates: (ISO date, n); integers: (value, n) at an extreme
    midnight_pct   : float | None = None                     # dates: % of timestamps at exactly 00:00:00
    value_counts   : tuple[tuple[str, int], ...] = ()        # low-card: (label, count), most frequent first
    label_variants : tuple[str, ...] = ()                    # low-card: labels that collide after strip + casefold
    hidden_nulls   : tuple[tuple[str, int], ...] = ()        # low-card: placeholder labels such as 'NaN'
    len_min        : int | None = None                       # high-card: text length
    len_max        : int | None = None
    len_mode       : int | None = None
    len_off_mode   : int = 0

    @property
    def non_null_count(self) -> int:
        return self.row_count - self.null_count

    @property
    def null_pct(self) -> float:
        return 100 * self.null_count / self.row_count if self.row_count else 0.0

    @property
    def unique_pct(self) -> float:
        return 100 * self.unique_count / self.non_null_count if self.non_null_count else 0.0

    @property
    def iqr(self) -> float | None:
        return None if self.q1 is None else self.q3 - self.q1

    @classmethod
    def from_series(cls, s: pd.Series, low_card_threshold: int | None = None) -> FieldStats:
        s        = coerce_dates(s)
        clean    = s.dropna()
        subclass = classify_series(s, low_card_threshold)
        extra = {
            'integer'          : _numeric_facts,
            'float'            : _numeric_facts,
            'date'             : _date_facts,
            'low-cardinality'  : _label_facts,
            'high-cardinality' : _text_facts,
        }[subclass](clean)
        return cls(
            name=str(s.name), subclass=subclass, row_count=len(s),
            null_count=int(s.isna().sum()), unique_count=int(clean.nunique()), **extra,
        )


def field_stats_from_frame(df: pd.DataFrame) -> list[FieldStats]:
    return [FieldStats.from_series(df[c]) for c in df.columns]


def coerce_dates(s: pd.Series) -> pd.Series:
    """Text columns whose every non-null value parses as a date are dates (numbers-as-text are not)."""
    # TODO in helpers: `return _to_dt(s) if _is_date(s) else s`
    if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s) or pd.api.types.is_bool_dtype(s):
        return s
    clean = s.dropna()
    if clean.empty or pd.to_numeric(clean, errors='coerce').notna().all():
        return s
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        parsed = pd.to_datetime(clean, errors='coerce')
    return pd.to_datetime(s, errors='coerce') if parsed.notna().all() else s


def classify_series(s: pd.Series, low_card_threshold: int | None = None) -> str:
    threshold = cfg.LOW_CARD_THRESHOLD.value if low_card_threshold is None else low_card_threshold
    if pd.api.types.is_bool_dtype(s):
        return 'low-cardinality'
    if pd.api.types.is_datetime64_any_dtype(s):
        return 'date'
    if pd.api.types.is_numeric_dtype(s):
        clean = s.dropna()   # integers read as float because of NaN still count as integers
        is_whole = pd.api.types.is_integer_dtype(s) or (len(clean) > 0 and bool((clean % 1 == 0).all()))
        if is_whole and _is_measure_name(str(s.name)):
            return 'float'   # money and rates stored as whole numbers are still continuous measures
        return 'integer' if is_whole else 'float'
    return 'low-cardinality' if s.nunique() <= threshold else 'high-cardinality'


def _is_measure_name(name: str) -> bool:
    return bool(_name_words(name) & set(cfg.FLOAT_NAME_HINTS.value)) and not _matched_suffix(name, cfg.IDENTIFIER_SUFFIXES.value)


def _name_words(name: str) -> set[str]:
    """'Marketing_Spend' / 'marketingSpend' -> {'marketing', 'spend'}"""
    return set(re.findall(r'[a-z0-9]+', re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', str(name)).lower()))


def _numeric_facts(clean: pd.Series) -> dict:
    if clean.empty:
        return {}
    every = clean.astype(float)
    inf_count = int(np.isinf(every).sum())
    x = every[np.isfinite(every)]
    if x.empty:
        return dict(inf_count=inf_count)
    q1, median, q3 = (float(v) for v in x.quantile([0.25, 0.5, 0.75]))
    low, high = q1 - cfg.IQR_FENCE.value * (q3 - q1), q3 + cfg.IQR_FENCE.value * (q3 - q1)
    mode = x.mode().iloc[0]   # ties: the smallest value
    return dict(
        min_val=float(x.min()), max_val=float(x.max()), mean=float(x.mean()), median=median, q1=q1, q3=q3,
        mode=float(mode), mode_count=int((x == mode).sum()),
        outlier_count=int(((x < low) | (x > high)).sum()), inf_count=inf_count, negative_count=int((x < 0).sum()),
        implicit_id=bool(len(x) >= 3 and x.is_unique and (x % 1 == 0).all() and x.max() - x.min() + 1 == len(x)),
        sentinel_hits=tuple(
            (_fmt_num(c), int((x == c).sum()))
            for c in cfg.INT_SENTINEL_CANDIDATES.value if c in (x.min(), x.max())
        ),
    )


def _date_facts(clean: pd.Series) -> dict:
    if clean.empty:
        return {}
    days = clean.dt.normalize().dt.date
    hits = days[days.isin(cfg.SENTINEL_DATE_CANDIDATES.value)].value_counts().sort_index()
    return dict(
        min_val=clean.min(), max_val=clean.max(),
        sentinel_hits=tuple((d.isoformat(), int(n)) for d, n in hits.items()),
        midnight_pct=float(100 * (clean == clean.dt.normalize()).mean()),
    )


def _label_facts(clean: pd.Series) -> dict:
    counts = clean.astype(str).value_counts()
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    groups = defaultdict(set)
    for label in counts.index:
        groups[label.strip().casefold()].add(label)
    variants = sorted(label for g in groups.values() if len(g) > 1 for label in g)
    hidden = tuple((k, int(v)) for k, v in ordered if k.strip().casefold() in cfg.HIDDEN_NULL_LABELS.value)
    return dict(value_counts=tuple((k, int(v)) for k, v in ordered), label_variants=tuple(variants), hidden_nulls=hidden)


def _text_facts(clean: pd.Series) -> dict:
    if clean.empty:
        return {}
    lengths = clean.astype(str).str.len()
    mode = int(lengths.mode().iloc[0])
    return dict(len_min=int(lengths.min()), len_max=int(lengths.max()), len_mode=mode, len_off_mode=int((lengths != mode).sum()))


# --- templates ---

def render_profile_analysis_template(subclass: str, slot: str, variant: str | None = None, **context: object) -> str:
    """Look the template up by subclass, fall back to '*', pick the variant, fill the placeholders."""
    template = cfg.PROFILE_ANALYSIS_TEMPLATES.get(subclass, {}).get(slot)
    if template is None:
        template = cfg.PROFILE_ANALYSIS_TEMPLATES['*'][slot]   # KeyError: unknown slot
    if isinstance(template, dict):
        template = template[variant]
    return template.format(**context)


def _template_context(st: FieldStats) -> dict[str, object]:
    hits    = st.sentinel_hits
    is_date = st.subclass == 'date' and st.min_val is not None
    return {
        'col_lower': st.name.lower(),
        'min_val': 'n/a' if is_date else _fmt_num(st.min_val), 'max_val': 'n/a' if is_date else _fmt_num(st.max_val),
        'mean': _fmt_num(st.mean), 'median': _fmt_num(st.median),
        'suffix': _matched_suffix(st.name, cfg.SKIP_SUMMARY_SUFFIXES.value) or '',
        'inf_count': f'{st.inf_count:,}',
        'min_date': str(st.min_val.date()) if is_date else 'n/a',
        'max_date': str(st.max_val.date()) if is_date else 'n/a',
        'span_days': _plural(1 + (st.max_val.normalize() - st.min_val.normalize()).days, 'day') if is_date else '',
        'midnight_pct': _fmt_pct(st.midnight_pct or 0.0),
        'sentinel_occurrences': _plural(sum(n for _, n in hits), 'occurrence'),
        'sentinel_examples': ', '.join(label for label, _ in hits),
        'value_counts_summary': ', '.join(f'{k} ({v:,})' for k, v in st.value_counts),
        'variant_examples': ', '.join(repr(v) for v in st.label_variants),
        'hidden_null_examples': ', '.join(f'{k!r} ({v:,})' for k, v in st.hidden_nulls),
        'len_min': st.len_min, 'len_max': st.len_max, 'len_mode': st.len_mode, 'len_off_mode': f'{st.len_off_mode:,}',
        'unique_count': st.unique_count, 'non_null_count': st.non_null_count,
        'unique_pct': _fmt_pct(st.unique_pct), 'null_pct': _fmt_pct(st.null_pct), 'expected_pct': '100',
        'nulls': _plural(st.null_count, 'null'), 'uniques': _plural(st.unique_count, 'unique'),
    }


def _fmt_num(x: object) -> str:
    if x is None or pd.isna(x):
        return 'n/a'
    x = float(x)
    if x.is_integer():
        return f'{int(x):,}'
    text = f'{x:,.2f}' if abs(x) >= 1 else f'{x:.4g}'
    return text.rstrip('0').rstrip('.') if '.' in text else text


def _fmt_pct(x: float) -> str:
    return f'{x:.1f}'.rstrip('0').rstrip('.')


def _plural(n: int, word: str) -> str:
    return f'{n:,} {word}' + ('' if n == 1 else 's')


def _matched_suffix(name: str, suffixes: Sequence[str]) -> str | None:
    low = name.lower()
    return next((sfx for sfx in suffixes if low.endswith(sfx) or low == sfx.lstrip('_')), None)


# --- variants ---

def _skew_variant(st: FieldStats) -> str:
    scale = st.iqr or (st.max_val - st.min_val) or 1.0
    ratio = (st.mean - st.median) / scale
    if abs(ratio) < cfg.SYM_MAX_RATIO.value:
        return 'balanced'
    direction = 'left' if ratio < 0 else 'right'
    strength  = 'sym' if abs(ratio) < cfg.MILD_SKEW_MAX_RATIO.value else 'skew'
    return f'{strength}_{direction}'


def _integer_range_variant(st: FieldStats) -> str:
    words = _name_words(st.name)
    if st.negative_count and words & set(cfg.NONNEGATIVE_NAME_HINTS.value):
        return 'negative'
    if words & set(cfg.AGE_NAME_HINTS.value) and st.max_val > cfg.MAX_PLAUSIBLE_AGE.value:
        return 'implausible_age'
    return 'unusual' if st.outlier_count else 'credible'


# --- renderers: one per field subclass ---

def _line(st: FieldStats, slot: str, variant: str | None = None) -> str:
    return render_profile_analysis_template(st.subclass, slot, variant, **_template_context(st))


def _bullet(st: FieldStats, sentences: list[str]) -> str:
    return f'- `{st.name}`<br>' + ' '.join(sentences)


def _renderer(fn: Callable[[FieldStats], list[str]]) -> Callable[[FieldStats], str]:
    """Shared wrapper: all-null fields get one line; everything else gets the renderer's sentences."""
    def wrapped(st: FieldStats) -> str:
        sentences = fn(st) if st.non_null_count else [_line(st, 'all_null')]
        return _bullet(st, sentences)
    wrapped.__name__ = fn.__name__
    return wrapped


@_renderer
def _render_profile_analysis_integer(st: FieldStats) -> list[str]:
    if _matched_suffix(st.name, cfg.SKIP_SUMMARY_SUFFIXES.value):   # identifiers and codes are not measures
        return [_line(st, 'id_code_skip')]
    if st.median is None:   # only infinite values
        return []
    sentences = [_line(st, 'position_skew', _skew_variant(st)), _line(st, 'range_check', _integer_range_variant(st))]
    if st.implicit_id:
        sentences.append(_line(st, 'implicit_id'))
    if st.sentinel_hits:
        sentences.append(_line(st, 'sentinels'))
    return sentences


@_renderer
def _render_profile_analysis_float(st: FieldStats) -> list[str]:
    sentences = []
    if st.median is not None:   # None: only infinite values
        sentences += [_line(st, 'position_skew', _skew_variant(st)),
                      _line(st, 'range_check', 'unusual' if st.outlier_count else 'credible')]
    if st.inf_count:
        sentences.append(_line(st, 'special_values'))
    return sentences


@_renderer
def _render_profile_analysis_date(st: FieldStats) -> list[str]:
    sentences = [_line(st, 'range'), _line(st, 'sentinels', 'present' if st.sentinel_hits else 'none')]
    if cfg.MIDNIGHT_SPIKE_PCT.value <= (st.midnight_pct or 0.0) < 100:
        sentences.append(_line(st, 'midnight'))
    return sentences


@_renderer
def _render_profile_analysis_low_card(st: FieldStats) -> list[str]:
    sentences = [_line(st, 'value_counts'), _line(st, 'consistency', 'inconsistent' if st.label_variants else 'consistent')]
    if st.hidden_nulls:
        sentences.append(_line(st, 'hidden_nulls'))
    return sentences


@_renderer
def _render_profile_analysis_high_card(st: FieldStats) -> list[str]:
    if not _matched_suffix(st.name, cfg.IDENTIFIER_SUFFIXES.value):
        return [_line(st, 'uniqueness', 'not_identifier')]
    return [
        _line(st, 'uniqueness', 'expected' if st.unique_count == st.non_null_count else 'below_expected'),
        _line(st, 'length', 'uniform' if st.len_min == st.len_max else 'varied'),
        _completeness(st, 'nulls_only')
    ]


_renderers = {
    'integer'          : _render_profile_analysis_integer,
    'float'            : _render_profile_analysis_float,
    'date'             : _render_profile_analysis_date,
    'low-cardinality'  : _render_profile_analysis_low_card,
    'high-cardinality' : _render_profile_analysis_high_card,
}
assert set(_renderers) == set(cfg.PROFILE_ANALYSIS_SUBCLASSES), 'every registered subclass needs a renderer'


# --- the report ---

@_versioned('render_profile_analysis', 2)  # current
def render_profile_analysis(fields: Sequence[FieldStats]) -> str:
    unknown = {f.subclass for f in fields} - set(cfg.PROFILE_ANALYSIS_SUBCLASSES)
    assert not unknown, f'Non-registered PROFILE_ANALYSIS_SUBCLASSES found: {sorted(unknown)}'

    sections = []
    for subclass, analytical_focus in cfg.PROFILE_ANALYSIS_SUBCLASSES.items():
        group = [f for f in fields if f.subclass == subclass]
        if group:
            bullets = '\n'.join(_renderers[subclass](f) for f in group)
            prefix = cfg.SMOOTH_HR + '<strong>Profile Analysis</strong>' if not sections else ''
            sections.append(
                f'{prefix}'
                f'\n\nField type: <code>{subclass}</code>'
                f'\n\n_{analytical_focus}_'
                f'\n\n{bullets}'
            )

    return '\n\n'.join(sections)


# Data Quality Tests ..........................................................................

class _TestsResult(NamedTuple):
    table         : object
    legend        : str  = ''
    report        : str  = ''
    report_help   : str  = ''
    see_also      : str  = ''
    distributions : None = None   # pure alignment to other actions name tuples
    

# --- rules ---

def get_rules_from_file(file_path, track='a', header_shift=3):
  """
  Reads the Rules Markdown file, normalizes headings, restores rule-level line breaks,
  and wraps it in a card themed by the track.
  """
  text_content   = _read_from_md(file_path)
  formatted_text = re.sub(r'(?=\bR\d{2}_)', '\n', text_content)

  def shift_header(match):
    return '#' * (len(match.group(1)) + header_shift) + match.group(2)

  normalized_text = re.sub(r'^(#{1,6})( .+$)', shift_header, formatted_text, flags=re.MULTILINE)

  return f'{TRACK_CSS}\n\n<div class="t-{track.lower()} card">\n\n{normalized_text.strip()}\n\n</div>\n'


# --- orchestrator ---

def get_dq_tests(df, rules_config, version=None):
    """Entry point: run the rules with the chosen version and package the result."""
    name      = 'get_dq_tests_result'
    rows      = use(name, version)(df, rules_config)
    shown     = version or max(_REGISTRY[name])
    table     = pd.DataFrame(rows).set_index(['ID', 'Dimension', 'Field', 'Rule'])
    return _TestsResult(
        table    = table,
        legend   = _build_legend(cfg.DQ_TESTS_LEGEND),
        report   = _get_dq_tests_report(table),
        see_also = _build_see_also(name, shown, 'Data Quality Tests'),
    )


# --- versions ---

@_versioned('get_dq_tests_result', 1)
def _get_dq_tests_result(df, rules_config):
    """Evaluate df against Data Quality rules."""
    dq_test_data = []
    for i, rule in enumerate(rules_config, start=1):
        failed_dq_test_rows = rule['eval_fn'](df)
        cnt = len(failed_dq_test_rows)
        dq_test_data.append({
              'ID'        : f"Rule {i:02d}"
            , 'Dimension' : rule['dim']
            , 'Field'     : rule['field']
            , 'Rule'      : rule['rule']
            , 'Result'    : '✅&nbsp;Passed' if cnt == 0 else '❌&nbsp;Failed'
            , 'Affected'  : rule
            , '%'         : f'{cnt / len(df):.1%}'
            , 'Class'     : rule['class']
            , 'Code' : _get_code_from_eval(rule['eval_fn'])
        })
    return dq_test_data


@_versioned('get_dq_tests_result', 2)
def _get_dq_tests_result(df, rules_config):
    """
    Evaluate df against Data Quality rules.
    v2 Adds 'Details' and 'Relevance'
    """
    dq_test_data = []
    for i, rule in enumerate(rules_config, start=1):
        bad_items = rule['eval_fn'](df)
        cnt, msg  = _get_dq_test_findings(bad_items, rule['noun'])
        dq_test_data.append({
              'ID'        : f"Rule {i:02d}"
            , 'Dimension' : rule['dim']
            , 'Field'     : rule['field']
            , 'Rule'      : rule['rule']
            , 'Result'    : '✅&nbsp;Passed' if cnt == 0 else '❌&nbsp;Failed'
            , 'Affected'  : cnt
            , '%'         : f'{cnt / len(df):.1%}'
            , 'Class'     : rule['class']
            , 'Code' : _get_code_from_eval(rule['eval_fn'])
            , 'Details'   : msg
            , 'Relevance' : rule['relevance']
        })
    return dq_test_data
    

# --- report ---

def _get_dq_tests_report(dq_tests_df):
    """
    Generates a dynamic narrative summary from the Data Quality tests DataFrame,
    evaluating overall accuracy, completeness, plausibility, and test outcomes.
    """

    df_eval     = dq_tests_df.reset_index()
    res_col   = _find_col(df_eval, 'result')
    class_col = _find_col(df_eval, 'class')
    total_tests = len(df_eval)
    
    failed_mask = df_eval[res_col].astype(str).str.contains("Fail", case=False, na=False)
    failed_cnt  = failed_mask.sum()
    passed_cnt  = total_tests - failed_cnt
    
    if failed_cnt == 0:
        status_str = f"**✅ All {total_tests} tests passed successfully.**"
    elif passed_cnt == 0:
        status_str = f"""
**❌ All {total_tests} tests failed (Total: {total_tests}).**  
The overall quality of raw data is low, and warrants ample review.
        """
    else:
        status_str = f"""
**❌ Failed tests: {failed_cnt}**, ✅ Passed: {passed_cnt} (Total: {total_tests}).  
The overall quality of raw data is mixed, and some fields require cleaning.
        """
    try:
        classes_found = df_eval[class_col].unique().tolist()
        class_str = ", ".join(str(c).strip() for c in classes_found)
        class_context = f"The test covers checks for the following classes: {class_str}."
    except (AttributeError, TypeError, ValueError):
       class_context = "Tests span completeness, uniqueness, and validity dimensions."
    
    report_paragraph = cfg.AUDIT_ANALYSIS_TEMPLATE.format(
        total_tests   = total_tests,
        class_context = class_context,
        status_str    = status_str,
    ).strip()
    
    return report_paragraph


# --- helpers ---

def _get_dq_test_findings(items, noun='value'):
    """
    For each Data Quality test:
    Calculates count and returns a clean, pluralized detail string.
    """
    
    cnt    = len(items)
    plural = 's' if cnt > 1 else ''
    msg    = f"{cnt} {noun}{plural} found: {items}" if cnt > 0 else 'All clean.'
    
    return cnt, msg
    

def _find_col(df, keyword):
    """
    Find a column matching a specific keyword.
    StopIteration if missing: loud on purpose.
    """
    return next(c for c in df.columns if keyword in c.lower())


def build_dq_tests_labels(df):
    """Combine index fields for UI convenience."""
    cols = ['ID', 'Dimension', 'Field', 'Rule']
    out = df.reset_index()
    out.insert(
        0, 'Test', out[cols].astype(str).agg(' · '.join, axis=1)
    )
    return out.drop(columns=cols)


# Data Reconciliation .........................................................................

class _ReconcileResult(NamedTuple):
    reconciled : bool
    notes      : list
    mismatches : object = None


def build_reconciliation_report(result, track):
    status = '<br>✅ **Reconciled**' if result.reconciled else '<br>❌ **Not reconciled**'
    notes  = '\n'.join(f'* {n}' for n in result.notes)
    parts  = [status, notes]
    if result.mismatches is not None:
        parts.append(style_table(result.mismatches, track,
                                 min_width='30rem', max_height='360px'))
    return '\n\n'.join(p for p in parts if p)
    

def reconcile_tables(source_df, target_df):
    """
    Assess whether a source and a target table identically macht.
    Return:
    • reconciled (bool)
    • notes (str list)
    • mismatches matrix (df)
    """
    
    if target_df.equals(source_df):
        reconciled = True
        notes = 'Reconciled: Target is identical to source.'
        mismatch_df = None
        return _ReconcileResult(reconciled, notes, mismatch_df)

    reconciled = False
    notes = []
    
    if source_df.shape != target_df.shape:
        notes.append(f'Shape mismatch -> Source: {source_df.shape}, Target: {target_df.shape}<br>')
    
    key_col = source_df.columns[0]
    is_key_unique = source_df[key_col].is_unique
    
    if is_key_unique:
        src_indexed = source_df.set_index(key_col)
        tgt_indexed = target_df.set_index(key_col)
        tgt_aligned = tgt_indexed.reindex(src_indexed.index).reset_index()
        src_aligned = src_indexed.reset_index()
    else:
        src_aligned = source_df.copy().reset_index(drop=True)
        tgt_aligned = target_df.copy().reset_index(drop=True)
        
        if len(tgt_aligned) < len(src_aligned):
            padding = pd.DataFrame(
                np.nan, 
                index=range(len(src_aligned) - len(tgt_aligned)), 
                columns=tgt_aligned.columns
            )
            tgt_aligned = pd.concat([tgt_aligned, padding], ignore_index=True)
    
    if is_key_unique:
        missing_keys = set(src_indexed.index) - set(tgt_indexed.index)
        extra_keys   = set(tgt_indexed.index) - set(src_indexed.index)
        if missing_keys:
            notes.append(f'Missing rows in target (Keys: {list(missing_keys)})')
        if extra_keys:
            notes.append(f'Extra rows in target (Keys: {list(extra_keys)})')
    
    common_cols = [c for c in source_df.columns if c in target_df.columns and c != key_col]

    mismatch_df_rows = []
    for col in common_cols:
        s_col = src_aligned[col]
        t_col = tgt_aligned[col]
        
        diff_mask = (t_col != s_col) | (t_col.isna() ^ s_col.isna())
        
        if diff_mask.any():
            row_df = pd.DataFrame({
                'row_id': src_aligned.loc[diff_mask, key_col],
                'column': col,
                'target_value': t_col[diff_mask].fillna('empty'),
                'source_value': s_col[diff_mask].fillna('empty'),
            })
            mismatch_df_rows.append(row_df)

    mismatch_df = pd.DataFrame()
    
    if mismatch_df_rows:
        mismatch_df = (
            pd.concat(mismatch_df_rows, ignore_index=True)
            .sort_values(by='row_id', key=lambda s: s.astype(str))
            .set_index('row_id', drop=True)
        )

    total = len(mismatch_df)
    if total > 200:
        mismatch_df = mismatch_df.head(200)
        notes.append(f'Differences found (showing 200 of {total}):')
    else:
        notes.append('Differences found:<br><br>')
    
    return _ReconcileResult(reconciled, notes, mismatch_df)


# Missing Data ................................................................................

def build_missing_rates(target, rates, overall, observations, track, min_effect=0.10):
    """
    Render results from get_missing_rates:
    • target       : str   : Target column, focus of missingness
    • rates        : df    : Rate by column group
    • overall      : float : Overall missingess of target
    • observations : str   : Analyst observations
    • track        : str   : A/B
    • min_effect   : float : Minimal lift to highlight
    """

    rate_col_name = rates.columns[3]

    flagged = rates[rates['lift'] > 0].sort_values('lift', ascending=False).copy()
    flagged['display'] = flagged['group'] + ' (' + flagged['lift'].map('{:+.0%}'.format) + ')'

    summary_df = (
        flagged.groupby('column', as_index=False, sort=False)
        .agg(
            positive_lift_groups=('display', list),
            max_lift=('lift', 'max'),
        )
        .sort_values('max_lift', ascending=False)
        .drop(columns='max_lift')
        .reset_index(drop=True)
    )

    missingness_summary_table = style_table(summary_df, track)
    missingness_summary_chart = _get_missing_rates_chart(rates, overall, target, track, min_effect)

    num_fmt = {
            'n'           : '{:,}',
            rate_col_name : '{:.2%}',
            'lift'        : '{:.2%}',
        }

    full_missingness_table = style_table(
        rates, track,
        formats=num_fmt,
        row_styles=[_make_lift_row_style(track, min_effect)],
        max_height='360px',
    )

    t = THEMES[track.lower()]
    alt = f"`{target}` missingness"
    cols = rates['column'].unique()
    fig, axes = plt.subplots(len(cols), 1, figsize=(6, 1.1 * len(cols)), sharex=True)

    fig.subplots_adjust(left=0.3)

    for ax, col in zip(np.atleast_1d(axes), cols):
        r = rates[rates['column'] == col].sort_values(by=rate_col_name)

        colors = [
            t['warn'] if v >= min_effect else (t['ok'] if v <= -min_effect else '#aaa')
            for v in r['lift']
        ]

        ax.barh(r['group'], r[rate_col_name], color=colors)
        ax.axvline(overall, color=t['body_fg'], ls='--', lw=1)
        ax.set_ylabel(col, color=t['muted_fg'], rotation=0, ha='right')
        ax.tick_params(colors=t['muted_fg'], labelsize=9)

        for spine in ax.spines.values():
            spine.set_edgecolor(t['muted_fg'])

    plt.xlabel(f'% {target} missing (dashed = overall {overall:.0%})', color=t['muted_fg'])
    full_missingness_chart = _fig_to_img_html(fig, alt, dpi=max(cfg.DEV.chart_dpi, 100), fill=True, tight=True)

    missing_rates = f"""
Overall missing `{target}`: **{overall:.1%}**<br><br>
**Core findings: Missing `{target}` rates above the overall value were found for the following groups:**  
{missingness_summary_table}
{observations}<br>
{missingness_summary_chart}<br><br>
**Details: Full missing `{target}` group ranking by column:**
{full_missingness_table}<br>
{full_missingness_chart}
"""
    return missing_rates


def _make_lift_row_style(track, min_effect, col='lift'):
    t = THEMES[track.lower()]
    def fn(row):
        v = row[col]
        if pd.isna(v) or abs(v) < min_effect:
            return [''] * len(row)
        c, bg = (t['warn'], t['warn_bg']) if v >= min_effect else ((t['ok'], t['ok_bg']) if v <= -min_effect else ('', ''))
        css = f'color: {c} !important; background-color: {bg} !important; font-weight: 600 !important;'
        return [css] * len(row)
    return fn


def _get_missing_rates_chart(rates, overall, target, track, min_effect=0.10, top=15, min_n=100):
    t = THEMES[track.lower()]
    d = rates[rates['n'] >= min_n]
    d = d.loc[d['lift'].abs().sort_values(ascending=False).index].head(top).sort_values('lift')
    if d.empty:
        return ''
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(d) + 1))
    ax.barh(d['column'] + ' · ' + d['group'], d['lift'] * 100,
            color=[t['warn'] if v >= min_effect else (t['ok'] if v <= -min_effect else '#aaa') for v in d['lift']])
    ax.axvline(0, color=t['body_fg'], lw=1)
    ax.set_xlabel(f'% vs overall missing {target} ({overall:.1%}) · Top {top} lift magnitude', color=t['muted_fg'], fontsize=10)
    ax.tick_params(colors=t['muted_fg'], labelsize=9)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    for s in ('left', 'bottom'):
        ax.spines[s].set_color(t['line'])
    fig.patch.set_alpha(0); ax.patch.set_alpha(0)
    return _fig_to_img_html(fig, f'Missing {target} by group', dpi=max(cfg.DEV.chart_dpi, 100), fill=True, tight=True)


def get_missing_rates(df, target, n_buckets=5):
    """
    Missing rate of `target` per group, for every other column.
    Numbers -> quantile buckets, dates -> months, categories as they are.
    """

    from pandas.api.types import is_datetime64_any_dtype as is_dt
    from pandas.api.types import is_integer_dtype as is_int
    from pandas.api.types import is_numeric_dtype as is_num

    miss    = df[target].isna()
    overall = miss.mean()
    rows    = []

    for col in df.columns.drop(target):
        s = df[col]
        if not is_dt(s) and not is_num(s) and s.dtype == 'object':
            parsed = pd.to_datetime(s, format='%Y-%m-%d', errors='coerce')
            if s.notna().sum() > 0 and (parsed.notna().sum() / s.notna().sum()) > 0.90:
                s = parsed
        if is_dt(s):
            groups  = s.dt.to_period('M').astype(str)
        elif is_num(s) and (s.nunique() > n_buckets):
            cats = pd.qcut(s, q=n_buckets, duplicates='drop')
            if is_int(s):
                cats = cats.cat.rename_categories([
                f'[{int(c.left) + 1}, {int(c.right)}]'
                for c in cats.cat.categories
                ])
            else:
                cats = cats.cat.rename_categories([
                f'[{c.left:,.2f}, {c.right:,.2f}]'
                for c in cats.cat.categories
                ])
            groups = cats.astype(str)
        else:
            groups = s.astype(str)

        if not is_num(s):
            top    = groups.value_counts().index[:n_buckets-1]
            groups = groups.where(groups.isin(top), 'other')

        g = miss.groupby(groups.where(s.notna(), 'missing')).agg(rate='mean', n='size')

        g['column']  = col
        g['group']   = g.index
        g['lift']    = g['rate'] / overall - 1
        rows.append(g.reset_index(drop=True))

    rate_col_name = 'missing_' + target.lower()
    out = (
        pd.concat(rows, ignore_index=True)
        .rename(columns={'rate': rate_col_name})
        .sort_values('lift', ascending=False)
        .reset_index(drop=True)
    )
    return out[['column', 'group', 'n', rate_col_name, 'lift']], overall


# Data Imputation (⚠ use with caution) .......................................................

def get_imputation_report(
    df: pd.DataFrame,
    spec: cfg.CellSpec,
    target_col: str,
    min_group_gap: float = 0.05,
    min_effect: float = 0.03,
) -> str:

    # --- data imputation (⚠ use with caution) ---
    
    dist_df, _ = _get_missing_col_distribution_by_other_cols_group(df, target_col)
    
    group_col, max_group_shift = _select_conditioner_col(dist_df, min_group_gap)
    
    imputed_dfs = {}
    imputed_dfs['prop'] = _impute_by_group_dist(df, target_col, dist_df, group_col=group_col)
    imputed_dfs['mode'] = _impute_by_mode      (df, target_col)
    
    raw_dist, prop_dist, mode_dist = [
        _get_ratio_dist(d, target_col) for d in (df, *imputed_dfs.values())]
    
    raw_miss_cnt, remaining_miss_cnt = (_get_missing_cnt(d, target_col) for d in (df, imputed_dfs['prop']))
    
    imputation_summary_table = _build_imputation_summary_table(
        target_col, raw_dist, prop_dist, mode_dist, spec.track, min_effect)
    
    imputation_proportional, imputation_naive_mode = [_build_imputation_before_after(
        df, df_imputed, target_col, spec.track, group_col=group_col) for df_imputed in imputed_dfs.values()]
    
    audit_df, cat_cols = _build_full_imputation_audit(df, imputed_dfs['prop'], imputed_dfs['mode'], target_col)
    cats               = raw_dist.index
    
    audit_table = _build_imputation_audit_table(audit_df, cat_cols, target_col, spec.track, min_effect)
    dist_table  = _build_imputation_dist_table ( dist_df,     cats, target_col, spec.track, min_effect)
    
    # --- imputation analysis ---
    
    prop_drift = _calc_max_drift(prop_dist, raw_dist)
    mode_drift = _calc_max_drift(mode_dist, raw_dist)
    
    kpis = _build_kpi_strip([
        ('Remaining missing',                           f'{remaining_miss_cnt:,}', f'from {raw_miss_cnt:,}'),
        ('Max overall drift · proportional imputation', f'{prop_drift:.2%}',       'vs observed'),
        ('Max overall drift · mode imputation',         f'{mode_drift:.2%}',       'vs observed'),
    ])
    
    imputation_report = cfg.IMPUTATION_REPORT.format(
        group_col                = group_col,
        max_group_shift          = 100 * max_group_shift,
        kpis                     = kpis,
        imputation_summary_table = imputation_summary_table,
        imputation_proportional  = imputation_proportional,
        imputation_naive_mode    = imputation_naive_mode,
        audit_table              = audit_table,
        SMOOTH_HR                = cfg.SMOOTH_HR,
        dist_table               = dist_table,
    )

    return imputation_report


def _build_imputation_audit_table(df, cat_cols, target_col, track, min_effect) -> str:
    fmt = {'n (before)': '{:,.0f}', 'n (after)': '{:,.0f}', 'imputation_drift': '{:.2%}', 'naive_imputation_drift': '{:.2%}'}
    for c in cat_cols:
        fmt[f'{c} (before)'] = '{:.1%}'
        fmt[f'{c} (after)']  = '{:.1%}'
    caption = f'Full cross-column imputation distribution audit · {target_col}'
    cell_styles={'naive_imputation_drift': _make_lift_style(track, min_effect)}
    return style_table(
        df          = df,
        track       = track,
        caption     = caption,
        formats     = fmt,
        cell_styles = cell_styles,
        max_height  = '420px',
        )


def _make_lift_style(track, min_effect=0.25):
        t = THEMES[track.lower()]
        def fn(v):
            if pd.isna(v) or abs(v) < min_effect:
                return ''
            c, bg = (t['warn'], t['warn_bg']) if v > 0 else (t['ok'], t['ok_bg'])
            return f'color:{c} !important;background-color:{bg} !important;font-weight:600;'
        return fn

    
def _build_imputation_dist_table(df, cats, target_col, track, min_effect) -> str:
    fmt = {'n': '{:,}', **{c: '{:.1%}' for c in cats}}
    caption = f'Pre-imputation distributions · {target_col}'
    row_styles=[_make_lift_row_style(track, min_effect, col='max_group_gap')]
    right_cols=['dominant_gap']
    hide_cols=['max_group_gap']
    return style_table(
        df          = df,
        track       = track,
        caption     = caption,
        formats     = fmt,
        row_styles  = row_styles,
        max_height  = '420px',
        right_cols  = right_cols,
        hide_cols   = hide_cols,
        )


def _impute_by_mode(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    mode_val = df[target_col].mode().iloc[0]
    return df.assign(**{target_col: df[target_col].fillna(mode_val)})


def _get_ratio_dist(df: pd.DataFrame, col: str) -> pd.Series:
    return df[col].value_counts(normalize=True)


def _get_missing_cnt(df: pd.DataFrame, col: str) -> int:
    return df[col].isna().sum()

def _select_conditioner_col(df, min_gap) -> tuple[str | None, float]:
    groups_df       = df[df['column'] != 'OVERALL']
    top_row         = groups_df.iloc[0]
    group_col       = top_row['column'] if top_row['max_group_gap'] >= min_gap else None
    max_group_shift = top_row['max_group_gap']
    return group_col, max_group_shift


def _calc_max_drift(imputed_dist, raw_dist) -> float:
    return float((imputed_dist.reindex(raw_dist.index, fill_value=0) - raw_dist).abs().max())


def _build_full_imputation_audit(df_before, df_after, df_mode, target, n_buckets=5, max_cats=5):
    """
    Compare observed vs. post-imputation `target` distributions across EVERY column and group,
    alongside Naive Mode drift as a baseline reference.
    """
    before_dist, _ = _get_missing_col_distribution_by_other_cols_group(df_before, target, n_buckets, max_cats)
    after_dist, _  = _get_missing_col_distribution_by_other_cols_group(df_after,  target, n_buckets, max_cats)
    mode_dist, _   = _get_missing_col_distribution_by_other_cols_group(df_mode,   target, n_buckets, max_cats)

    cat_cols = [
        c for c in before_dist.columns
        if c not in ('column', 'group', 'n', 'max_group_gap', 'dominant_gap')
    ]

    merged = (
        before_dist[['column', 'group', 'n'] + cat_cols]
        .merge(
            after_dist[['column', 'group', 'n'] + cat_cols],
            on=['column', 'group'],
            suffixes=(' (before)', ' (after)'),
            how='outer',
        )
        .merge(
            mode_dist[['column', 'group'] + cat_cols].rename(
                columns={c: f'{c} (mode)' for c in cat_cols}
            ),
            on=['column', 'group'],
            how='outer',
        )
    )

    merged['imputation_drift'] = np.column_stack([
        (merged[f'{c} (after)'] - merged[f'{c} (before)']).abs().fillna(0.0)
        for c in cat_cols
    ]).max(axis=1)

    merged['naive_imputation_drift'] = np.column_stack([
        (merged[f'{c} (mode)'] - merged[f'{c} (before)']).abs().fillna(0.0)
        for c in cat_cols
    ]).max(axis=1)

    merged = merged.drop(columns=[f'{c} (mode)' for c in cat_cols])

    overall_row = merged[merged['column'] == 'OVERALL']
    group_rows  = merged[merged['column'] != 'OVERALL'].sort_values('naive_imputation_drift', ascending=False)
    out = pd.concat([overall_row, group_rows], ignore_index=True)

    return out, cat_cols


def _get_missing_col_distribution_by_other_cols_group(df, target, n_buckets=5, max_cats=5):
    """ distribution of `target` per group across every other column."""
    from pandas.api.types import is_datetime64_any_dtype as is_dt
    from pandas.api.types import is_integer_dtype as is_int
    from pandas.api.types import is_numeric_dtype as is_num

    obs = df[target].notna()
    y   = df.loc[obs, target]
    overall = y.value_counts(normalize=True)
    cats_order = overall.index.tolist()

    rows = [
        pd.DataFrame([{
            'column': 'OVERALL',
            'group': 'ALL OBSERVED',
            'n': int(obs.sum()),
            **overall.to_dict(),
            'max_group_gap': 0.0,
            'dominant_gap': '—',
        }])
    ]

    for col in df.columns.drop(target):
        s = df[col]
        if not is_dt(s) and not is_num(s) and s.dtype == 'object':
            parsed = pd.to_datetime(s, format='%Y-%m-%d', errors='coerce')
            if s.notna().sum() > 0 and (parsed.notna().sum() / s.notna().sum()) > 0.90:
                s = parsed

        if is_dt(s):
            groups = s.dt.to_period('M').astype(str)
        elif is_num(s) and (s.nunique() > max_cats):
            cats = pd.qcut(s, q=n_buckets, duplicates='drop')
            if is_int(s):
                cats = cats.cat.rename_categories([
                    f"[{int(c.left) + 1}, {int(c.right)}]" for c in cats.cat.categories
                ])
            else:
                cats = cats.cat.rename_categories([
                    f"[{c.left:,.2f}, {c.right:,.2f}]" for c in cats.cat.categories
                ])
            groups = cats.astype(str)
        else:
            groups = s.astype(str)

        if not is_num(s):
            top = groups.value_counts().index[:max_cats - 1]
            groups = groups.where(groups.isin(top), 'other')

        g_obs = groups.where(s.notna(), 'missing')[obs]

        ct = pd.crosstab(g_obs, y, normalize='index').reindex(columns=cats_order, fill_value=0.0)
        counts = g_obs.value_counts().reindex(ct.index)

        deltas = ct - overall
        top_cat   = deltas.idxmax(axis=1)
        top_delta = deltas.max(axis=1)

        g = ct.copy()
        g.insert(0, 'column', col)
        g.insert(1, 'group', ct.index)
        g.insert(2, 'n', counts.values)
        g['max_group_gap'] = deltas.abs().max(axis=1).values
        g[ 'dominant_gap'] = [
            f"{100*d:+.1f} pp {cat}" if abs(d) >= 0.005 else 'balanced'
            for cat, d in zip(top_cat, top_delta)
        ]
        rows.append(g.reset_index(drop=True))

    out = pd.concat(rows, ignore_index=True)
    overall_row = out.iloc[:1]
    group_rows  = out.iloc[1:].sort_values('max_group_gap', ascending=False)
    out         = pd.concat([overall_row, group_rows], ignore_index=True)

    return out, overall


def _build_imputation_before_after(
    df_before, df_after, target, track, group_col=None, n_buckets=5, max_cats=5
):
    """
    Side-by-side 100% stacked horizontal bar chart comparing `target` distribution
    Before (observed only) vs. After imputation, with OVERALL pinned at the top.
    """
    t = THEMES[track.lower()]

    def _build_panel_df(df):
        obs = df[target].notna()
        y   = df.loc[obs, target]
        overall = y.value_counts(normalize=True)
        cats_order = overall.index.tolist()

        top = pd.DataFrame([overall.to_dict()], index=['OVERALL'])
        if group_col is None or group_col == 'OVERALL':
            return top, cats_order

        groups = _make_groups(df[group_col], n_buckets=n_buckets, max_cats=max_cats)[obs]
        ct = pd.crosstab(groups, y, normalize='index').reindex(columns=cats_order, fill_value=0.0)
        ct = ct.sort_values(by=cats_order[0], ascending=True)
        return pd.concat([top, ct]), cats_order

    before_df, cats = _build_panel_df(df_before)
    after_df, _     = _build_panel_df(df_after)
    after_df        = after_df.reindex(index=before_df.index, columns=cats, fill_value=0.0)

    palette = [t['head_fg'], t['ok'], t['warn'], '#8da0cb', '#e78ac3', '#a6d854']

    n_rows = len(before_df)
    fg     = t['muted_fg']
    fig, axes = plt.subplots(1, 2, figsize=(7, 0.42 * n_rows + 1.2), sharey=True, sharex=True)

    panels = [
        (axes[0], before_df, f'Observed · N={df_before[target].notna().sum():,}'),
        (axes[1], after_df,  f'After · N={len(df_after):,}'),
    ]
    for ax, pdf, title in panels:
        y_pos, left = np.arange(n_rows), np.zeros(n_rows)
        for i, cat in enumerate(cats):
            vals = pdf[cat].to_numpy()
            bars = ax.barh(y_pos, vals, left=left, height=0.62, label=str(cat),
                           color=palette[i % len(palette)], edgecolor=t['body_bg'], linewidth=1)
            for bar, v in zip(bars, vals):
                if v >= 0.12:
                    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_y() + bar.get_height() / 2,
                            f"{v:.0%}", ha='center', va='center', color=t['body_bg'], fontsize=10, fontweight='bold')
            left += vals
        ax.set_yticks(y_pos)
        ax.set_yticklabels(pdf.index, fontsize=11, color=fg)
        ax.set_xlim(0, 1)
        ax.set_xticks([0, 0.5, 1.0])
        ax.set_xticklabels(['0%', '50%', '100%'], fontsize=10, color=fg)
        ax.set_title(title, fontsize=12, fontweight='bold', color=fg)
        ax.spines[['top', 'right']].set_visible(False)
        for s in ('left', 'bottom'):
            ax.spines[s].set_color(t['line'])
        ax.patch.set_alpha(0)
        ax.tick_params(color=t['line'])

    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=len(cats), frameon=False,
               fontsize=11, labelcolor=fg, bbox_to_anchor=(0.5, -0.02))
    fig.patch.set_alpha(0)
    fig.tight_layout(rect=(0, 0.08, 1, 1))

    return _fig_to_img_html(fig, alt=f'{target} distribution before vs after imputation',
                       dpi=max(cfg.DEV.chart_dpi, 100), transparent=False, width='80%')


def _impute_by_group_dist(df, target, dist_df, group_col=None, n_buckets=5, max_cats=5, seed=42):
    """
    Impute missing values in `target` by sampling from the observed distribution
    of `group_col` (or 'OVERALL' if `group_col` is None or a group has 0 observed rows).
    Returns a copy of `df` with `target` imputed and an `is_<target>_imputed` flag.
    """
    rng = np.random.default_rng(seed)
    out = df.copy()

    cat_cols = [
        c for c in dist_df.columns
        if c not in ('column', 'group', 'n', 'max_group_gap', 'dominant_gap')
    ]
    overall_probs = dist_df.loc[dist_df['column'] == 'OVERALL', cat_cols].iloc[0].to_numpy(dtype=float)

    miss_mask = out[target].isna()
    out[f'is_{target.lower()}_imputed'] = miss_mask

    if not miss_mask.any():
        return out

    if group_col is None or group_col == 'OVERALL':
        out.loc[miss_mask, target] = rng.choice(cat_cols, size=int(miss_mask.sum()), p=overall_probs)
        return out

    sub = dist_df[dist_df['column'] == group_col].set_index('group')[cat_cols]
    groups = _make_groups(out[group_col], n_buckets=n_buckets, max_cats=max_cats)

    for grp, idx in out[miss_mask].groupby(groups[miss_mask]).groups.items():
        if grp in sub.index and sub.loc[grp].sum() > 0:
            probs = sub.loc[grp].to_numpy(dtype=float)
            probs = probs / probs.sum()  # guard against floating-point rounding
        else:
            probs = overall_probs

        out.loc[idx, target] = rng.choice(cat_cols, size=len(idx), p=probs)

    return out


def _make_groups(s, n_buckets=5, max_cats=5):
    """Consistent bucketing for dates, numeric quantiles, and top categories."""
    from pandas.api.types import is_datetime64_any_dtype as is_dt
    from pandas.api.types import is_integer_dtype as is_int
    from pandas.api.types import is_numeric_dtype as is_num

    if not is_dt(s) and not is_num(s) and s.dtype == 'object':
        parsed = pd.to_datetime(s, format='%Y-%m-%d', errors='coerce')
        if s.notna().sum() > 0 and (parsed.notna().sum() / s.notna().sum()) > 0.90:
            s = parsed

    if is_dt(s):
        groups = s.dt.to_period('M').astype(str)
    elif is_num(s) and (s.nunique() > max_cats):
        cats = pd.qcut(s, q=n_buckets, duplicates='drop')
        if is_int(s):
            cats = cats.cat.rename_categories([
                f"[{int(c.left) + 1}, {int(c.right)}]" for c in cats.cat.categories
            ])
        else:
            cats = cats.cat.rename_categories([
                f"[{c.left:,.2f}, {c.right:,.2f}]" for c in cats.cat.categories
            ])
        groups = cats.astype(str)
    else:
        groups = s.astype(str)

    if not is_num(s):
        top = groups.value_counts().index[:max_cats - 1]
        groups = groups.where(groups.isin(top), 'other')

    return groups.where(s.notna(), 'missing')


def _build_imputation_summary_table(target, raw_dist, prop_dist, mode_dist, track, min_effect=0.03):
    """
    Build summary DataFrame on distributions of field with missingness:
    Raw vs. Proportional vs. Naive Mode.
    """
    cats = raw_dist.index.tolist()
    prop_dist = prop_dist.reindex(cats, fill_value=0.0)
    mode_dist = mode_dist.reindex(cats, fill_value=0.0)

    rows = [
        {
            'method': 'Raw (observed)',
            **{f'{c} share': raw_dist[c] for c in cats},
            'max_overall_drift': 0.0,
            'integrity_assessment': 'Ground-truth baseline',
        },
        {
            'method': 'Proportional',
            **{f'{c} share': prop_dist[c] for c in cats},
            'max_overall_drift': float((prop_dist - raw_dist).abs().max()),
            'integrity_assessment': 'Preserves marginal & subgroup balance',
        },
        {
            'method': 'Naive Mode (`fillna(mode)`)',
            **{f'{c} share': mode_dist[c] for c in cats},
            'max_overall_drift': float((mode_dist - raw_dist).abs().max()),
            'integrity_assessment': 'Inflates majority class',
        },
    ]
    summary_df = pd.DataFrame(rows)
    share_cols = [c for c in summary_df.columns if c.endswith(' share')]
    fmt = {
        **{c: '{:.2%}' for c in share_cols},
        'max_overall_drift': lambda v: '—' if v == 0 else f'{v:.2%}',
    }
    
    summary_table_html = style_table(
        summary_df,
        track,
        caption=f'Imputation method comparison · {target}',
        bold_first_col=True,
        formats=fmt,
        row_styles=[_make_lift_row_style(track, min_effect, col='max_overall_drift')],
    )
    return summary_table_html


def _build_kpi_strip(items):
    """Row of KPI tiles. items: list of (label, value, note)."""
    tiles = ''.join(f'<div class="kpi"><small>{l}</small><b>{v}</b><span>{n}</span></div>' for l, v, n in items)
    return f'<div class="kpis">{tiles}</div>'


# Address Parsing ............................................................................

def parse_us_address(df: pd.DataFrame, col: str = 'Full_Address') -> pd.DataFrame:
    """Extract structured address fields and return sorted display columns."""
    
    assert col in df.columns, f'Missing expected address column: {col!r}'

    ADDRESS_PARTS = ['city', 'zip_code', 'street', 'number']

    addr   = df[col].astype('string').str.strip()
    head   = addr.str.split(',').str[0].str.strip()
    tail   = addr.str.rsplit(',', n=2)

    parsed = df.assign(
        number   = head.str.extract(r'^(\S+)', expand=False),
        street   = head.str.replace(r'^\S+\s*', '', regex=True),
        city     = tail.str[-2].str.strip(),
        zip_code = tail.str[-1].str.strip(),
    )
    return (
        parsed[[col, *ADDRESS_PARTS]]
        .sort_values(by=ADDRESS_PARTS)
        .reset_index(drop=True)
    )


# Uniqueness .................................................................................

def get_simple_uniqueness_df(df: pd.DataFrame) -> pd.DataFrame | None:
    if df.empty:
        return None
    pct = (df.nunique() / len(df) * 100).round().astype(int).astype(str) + '%'
    return pct.to_frame(name='% uniqueness').T


def get_key_assessment(df: pd.DataFrame, composite_keys=()) -> pd.DataFrame:
    keys = [*map(list, composite_keys), *([c] for c in df.columns)]
    rows = {' + '.join(k): _get_key_assessment_metrics(df, k) for k in keys}
    return pd.DataFrame.from_dict(rows, orient='index').rename_axis('Key').reset_index()


def _get_key_assessment_metrics(df: pd.DataFrame, cols: list[str]) -> dict:
    total      = len(df)
    dup_cnt    = int(df.duplicated(subset=cols).sum())
    unique_cnt = total - dup_cnt
    has_nulls  = bool(df[cols].isna().any().any())
    return {
        'is_key_candidate' : unique_cnt == total and not has_nulls,
        'unique_pct'       : unique_cnt / total if total else 0.0,
        'unique_cnt'       : unique_cnt,
        'duplicate_cnt'    : dup_cnt,
        'has_nulls'        : has_nulls,
    }
