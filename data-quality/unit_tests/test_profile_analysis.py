# test_profile_analysis.py --------------------------------------------------------------------------------

import re
import string
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

import config as cfg
from helpers import (
    FieldStats,
    _context,
    _fmt_num,
    _fmt_pct,
    _name_words,
    _render_profile_analysis_date,
    _render_profile_analysis_float,
    _render_profile_analysis_high_card,
    _render_profile_analysis_integer,
    _render_profile_analysis_low_card,
    _skew_variant,
    classify_series,
    coerce_dates,
    field_stats_from_frame,
    get_template,
    render_profile_analysis,
)


# --- config & helpers ---

N = cfg.LOW_CARD_THRESHOLD.value


def S(values, name='x'):
    return pd.Series(values, name=name)


def fake(subclass: str, **kw) -> FieldStats:
    """A FieldStats with just enough to render; the registry is checked on `subclass`."""
    base = dict(name='f', subclass=subclass, row_count=1, null_count=0, unique_count=1)
    return FieldStats(**{**base, **kw})


def render_one(series):
    return render_profile_analysis([FieldStats.from_series(series)])


def stats(values, name='x', **kw) -> FieldStats:
    return FieldStats.from_series(pd.Series(values, name=name, **kw))


def stats_for(subclass: str) -> FieldStats:
    """One realistic field per registered subclass."""
    return {
        'integer'          : stats([1, 2, 3], name='n'),
        'float'            : stats([1.5, 2.5], name='f'),
        'date'             : stats(pd.to_datetime(['2025-01-01', '2025-01-02']), name='d'),
        'low-cardinality'  : stats(['a', 'b'], name='s'),
        'high-cardinality' : stats([f'k{i}' for i in range(11)], name='h'),
    }[subclass]


# --- template registry ---

def _all_templates():
    params = []
    for subclass, slots in cfg.PROFILE_ANALYSIS_TEMPLATES.items():
        for slot, template in slots.items():
            variants = template.items() if isinstance(template, dict) else [(None, template)]
            for variant, text in variants:
                params.append(pytest.param(text, id=f'{subclass}.{slot}.{variant}'))
    return params


# --- test • classification ---

class TestClassifyFields:
    @pytest.mark.parametrize('series, expected', [
        (S([1, 2, 3]), 'integer'),
        (S([1.5, 2.5]), 'float'),
        (S([1.0, 2.0, np.nan]), 'integer'),
        (S([20, 25, 30], 'Price'), 'float'),
        (S([20, 25, 30], 'Marketing_Spend'), 'float'),
        (S([20, 25, 30], 'marketingSpend'), 'float'),
        (S([20, 25, 30], 'price_id'), 'integer'),
        (S([20, 25, 30], 'surprise'), 'integer'),
        (S(pd.to_datetime(['2024-01-01'])), 'date'),
        (S([True, False]), 'low-cardinality'),
        (S(list('ab') * 3), 'low-cardinality'),
        (S(range(N)).astype(str), 'low-cardinality'),
        (S(range(N + 1)).astype(str), 'high-cardinality'),
    ])
    def test_subclass(self, series, expected):
        assert classify_series(series) == expected

    def test_text_dates_become_dates(self):
        assert FieldStats.from_series(S(['2024-01-01', '2024-02-01'])).subclass == 'date'

    def test_numbers_as_text_are_not_dates(self):
        assert not pd.api.types.is_datetime64_any_dtype(coerce_dates(S(['1', '2', '3'])))

    def test_name_words(self):
        assert _name_words('Marketing_Spend') == {'marketing', 'spend'}
        assert _name_words('marketingSpend') == {'marketing', 'spend'}


    def test_custom_threshold(self):
        s = pd.Series(['a', 'b', 'c'])
        assert classify_series(s, low_card_threshold=2) == 'high-cardinality'


# --- test • facts: all ---

class TestFactsAll:
    def test_inf_left_out_of_stats(self):
        st = FieldStats.from_series(S([1.5, 2.5, np.inf, -np.inf]))
        assert st.inf_count == 2 and st.max_val == 2.5

    def test_all_null_is_safe(self):
        for s in (S([np.nan] * 3, 'a').astype(float), S([None] * 3, 'b', ).astype(object)):
            assert 'no non-null' in render_one(s).lower() or 'null' in render_one(s).lower()


# --- test • facts: numeric ---

class TestFactsNumericAll:
    def test_counts_and_percentages(self):
        st = stats([1, 2, 2, None])
        assert (st.row_count, st.null_count, st.non_null_count, st.unique_count) == (4, 1, 3, 2)
        assert st.null_pct == pytest.approx(25.0)
        assert st.unique_pct == pytest.approx(200 / 3)

    def test_position_and_spread(self):
        st = stats([1, 2, 2, 3, 100])
        assert (st.min_val, st.max_val) == (1, 100)
        assert (st.q1, st.median, st.q3, st.iqr) == (2, 2, 3, 1)
        assert st.mean == pytest.approx(21.6)

    @pytest.mark.parametrize(
        ('values', 'n_outliers'),
        [([1, 2, 3, 4, 5], 0), ([1, 2, 2, 3, 100], 1), ([-100, 1, 2, 2, 3, 100], 2), ([5, 5, 5, 5], 0), ([5, 5, 5, 9], 1)],
        ids=['none', 'high', 'both_ends', 'constant', 'constant_plus_one'],
    )
    def test_tukey_outliers(self, values, n_outliers):
        assert stats(values).outlier_count == n_outliers

    def test_mode_and_ties(self):
        assert (stats([1, 2, 2, 3]).mode, stats([1, 2, 2, 3]).mode_count) == (2, 2)
        assert stats([3, 1, 3, 1]).mode == 1   # ties: the smallest

    def test_all_null_has_no_numeric_facts(self):
        st = stats([np.nan, np.nan], dtype=float)
        assert (st.non_null_count, st.min_val, st.median, st.outlier_count) == (0, None, None, 0)


class TestSkewness:
    @pytest.mark.parametrize('values, expected', [
        ([1, 2, 3, 4, 5], 'balanced'),
        ([1, 2, 3, 4, 100], 'skew_right'),
        ([-100, 2, 3, 4, 5], 'skew_left'),
    ])
    def test_variant(self, values, expected):
        assert _skew_variant(FieldStats.from_series(S(values))) == expected


class TestFactsNumericInteger:
    def test_implicit_id(self):
        assert FieldStats.from_series(S([3, 1, 2, 4])).implicit_id
        assert not FieldStats.from_series(S([1, 2, 4, 5])).implicit_id
        assert not FieldStats.from_series(S([1, 1, 2, 3])).implicit_id

    def test_integer_sentinel(self):
        st = FieldStats.from_series(S([5, 10, 15, 99999]))
        assert st.sentinel_hits and st.sentinel_hits[0][1] == 1


# --- test • facts: date ---

class TestFactsDate:
    def test_range(self):
        st = stats(pd.to_datetime(['2025-01-15', '2025-02-01', None]))
        assert (st.min_val, st.max_val) == (pd.Timestamp('2025-01-15'), pd.Timestamp('2025-02-01'))

    def test_sentinels_are_counted_by_full_date(self):
        st = stats(pd.to_datetime(['1900-01-01', '1900-01-01', '1970-01-01', '2025-01-15']))
        assert st.sentinel_hits == (('1900-01-01', 2), ('1970-01-01', 1))

    def test_sentinel_year_alone_is_not_a_sentinel(self):
        assert stats(pd.to_datetime(['1900-06-15', '1970-03-01'])).sentinel_hits == ()

    def test_time_of_day_does_not_hide_a_sentinel(self):
        assert stats(pd.to_datetime(['1970-01-01 13:45'])).sentinel_hits == (('1970-01-01', 1),)

    def test_date_sentinel_and_midnight(self):
        st = FieldStats.from_series(S(pd.to_datetime(['1900-01-01', '2024-03-01', '2024-03-02'])))
        assert st.sentinel_hits == (('1900-01-01', 1),)
        assert st.midnight_pct == 100


# --- test • facts: labels ---

class TestFactsLabel:
    def test_value_counts_most_frequent_first_then_alphabetical(self):
        st = stats(['b', 'a', 'a', 'c', 'c', None])
        assert st.value_counts == (('a', 2), ('c', 2), ('b', 1))

    @pytest.mark.parametrize(
        ('values', 'variants'),
        [
            (['active', 'paused', 'active'], ()),
            (['Active', 'active ', 'PAUSED'], ('Active', 'active ')),
            (['A', 'a'], ('A', 'a')),
        ],
        ids=['consistent', 'casing_and_whitespace', 'casing_only'],
    )
    def test_label_variants(self, values, variants):
        assert stats(values).label_variants == variants

    def test_text_lengths(self):
        st = FieldStats.from_series(S([f'id{i:03d}' for i in range(N + 1)] + ['x']))
        assert (st.len_min, st.len_max, st.len_mode, st.len_off_mode) == (1, 5, 5, 1)

    def test_hidden_nulls_and_variants(self):
        st = FieldStats.from_series(S(['a', 'A ', 'NaN', 'b']))
        assert dict(st.hidden_nulls) == {'NaN': 1}
        assert set(st.label_variants) == {'a', 'A '}


# --- test • number formatting ---

class TestFormatting:
    @pytest.mark.parametrize(
        ('value', 'text'),
        [(3, '3'), (3.0, '3'), (1234567, '1,234,567'), (1234.5678, '1,234.57'), (2.5, '2.5'),
         (0.0012, '0.0012'), (-1500.0, '-1,500'), (None, 'n/a'), (float('nan'), 'n/a')],
    )
    def test_fmt_num(self, value, text):
        assert _fmt_num(value) == text

    @pytest.mark.parametrize(('value', 'text'), [(0.0, '0'), (100.0, '100'), (16.666, '16.7'), (33.35, '33.4'), (20.0, '20')])
    def test_fmt_pct(self, value, text):
        assert _fmt_pct(value) == text


# --- test • the report ---

class TestRenderProfileAnalysis:
    def test_single_heading(self):
        prefix = f'{cfg.SMOOTH_HR}<strong>Profile Analysis'
        out = render_profile_analysis(field_stats_from_frame(pd.DataFrame({'a': [1, 2, 3], 'b': list('xyx')})))
        assert out.count(prefix) == 1 and out.startswith(prefix)

    def test_empty_input_returns_empty_str(self):
        assert render_profile_analysis([]) == ''

    def test_unknown_subclass_asserts(self):
        bad = FieldStats(name='x', subclass='weird', row_count=1, null_count=0, unique_count=1)
        with pytest.raises(AssertionError):
            render_profile_analysis([bad])

    def test_unknown_subclass_raises(self):
        with pytest.raises(AssertionError, match='Non-registered'):
            render_profile_analysis([fake('plums')])

    @pytest.mark.parametrize(
        'subs',
        [['date'], ['date', 'float'], list(cfg.PROFILE_ANALYSIS_SUBCLASSES)],
        ids=['one', 'two', 'all'],
    )
    def test_one_section_per_registered_subclass(self, subs):
        out = render_profile_analysis([stats_for(s) for s in subs])
        assert out.lower().count('field type') == len(set(subs))

    def test_fields_of_one_subclass_share_a_section(self):
        out = render_profile_analysis([stats([1, 2], name='a'), stats([3, 4], name='b')])
        assert out.lower().count('field type') == 1
        assert '`a`' in out and '`b`' in out

    def test_sections_follow_registry_order(self):
        subs = ['high-cardinality', 'integer', 'date']
        out = render_profile_analysis([stats_for(s) for s in subs])
        expected = [s for s in cfg.PROFILE_ANALYSIS_SUBCLASSES if s in subs]
        assert re.findall(cfg.FIELD_TYPE_RE, out) == expected

    def test_end_to_end_from_a_frame(self):
        df = pd.DataFrame({
            'order_id': [1, 2, 3], 'amount': [9.5, 10.5, 11.5],
            'created': pd.to_datetime(['2025-01-01', '2025-01-02', '2025-01-03']), 'status': ['a', 'b', 'a'],
        })
        out = render_profile_analysis(field_stats_from_frame(df))
        assert re.findall(cfg.FIELD_TYPE_RE, out) == ['integer', 'float', 'date', 'low-cardinality']


class TestRender:
    def test_id_code_still_renders_header(self):
        assert 'customer_id' in render_one(S([5, 9, 12], 'customer_id'))

    def test_negative_quantity(self):
        assert 'negative' in render_one(S([5, -3, 9, 7], 'quantity')).lower()

    def test_implausible_age(self):
        assert 'plausible' in render_one(S([30, 40, 50, 300], 'age')).lower()

    def test_implicit_id_mentioned(self):
        assert 'sequence' in render_one(S([1, 2, 3, 4, 5], 'row_no')).lower()

    def test_float_special_values(self):
        assert 'inf' in render_one(S([1.5, 2.5, 3.5, np.inf], 'ratio')).lower()

    def test_date_sentinel_mentioned(self):
        assert '1900-01-01' in render_one(S(pd.to_datetime(['1900-01-01', '2024-01-05'])))

    def test_midnight_spike_omitted_at_100_pct(self):
        mixed = S(pd.to_datetime(['2024-01-01 00:00', '2024-01-02 00:00', '2024-01-03 10:30']))
        assert 'midnight' in render_one(mixed).lower() or '00:00' in render_one(mixed)
        allmid = S(pd.to_datetime(['2024-01-01', '2024-01-02']))
        assert '00:00' not in render_one(allmid).split('Dates span')[1]

    def test_hidden_null_label(self):
        assert 'Hidden nulls found' in render_one(S(['a', 'b', 'NaN', 'a']))
        assert 'Hidden nulls' not in render_one(S(['a', 'b', 'a']))

    def test_identifier_uniqueness(self):
        dup = S([f'u{i}' for i in range(N + 1)] + ['u0'], 'user_id')
        assert 'below' in render_one(dup).lower() or 'duplicate' in render_one(dup).lower()

    def test_every_subclass_has_description_match(self):
        assert set(cfg.PROFILE_ANALYSIS_SUBCLASSES) == {'integer', 'float', 'date', 'low-cardinality', 'high-cardinality'}


class TestRenderTemplate:
    def test_falls_back_to_the_wildcard_entry(self):
        out = get_template('integer', 'all_null', nulls='3 nulls')
        assert out == 'All values are null (3 nulls); nothing to profile.'

    def test_picks_the_variant(self):
        assert get_template('date', 'sentinels', 'none') == 'No sentinel date candidates found.'

    def test_unknown_slot_raises(self):
        with pytest.raises(KeyError):
            get_template('integer', 'no_such_slot')


# --- test • registry contracts ---

class TestRegistries:
    @pytest.mark.parametrize('subclass', list(cfg.PROFILE_ANALYSIS_SUBCLASSES))
    def test_subclass_has_templates_entry(self, subclass):
        assert subclass in cfg.PROFILE_ANALYSIS_TEMPLATES

    @pytest.mark.parametrize('template', _all_templates())
    def test_placeholders_exist_in_context(self, template):
        placeholders = {f for _, f, _, _ in string.Formatter().parse(template) if f}
        assert placeholders <= set(_context(fake('integer')))

    def test_completeness_variants_exist(self):
        assert {'with_uniques', 'nulls_only'} <= set(cfg.PROFILE_ANALYSIS_TEMPLATES['*']['completeness'])

    def test_every_class_is_registered(self):
        df = pd.DataFrame({'i': [1], 'f': [1.5], 'd': pd.to_datetime(['2025-01-01']), 's': ['a']})
        assert {f.subclass for f in field_stats_from_frame(df)} <= set(cfg.PROFILE_ANALYSIS_SUBCLASSES)


# --- test • renderers (by subclass) ---

class TestRenderInteger:
    def test_position_skew_range_for_integer(self):
        out = _render_profile_analysis_integer(stats([1, 2, 2, 3, 100, None], name='amount'))
        plain = out.replace('**', '').replace('`', '')
        assert plain.startswith('- amount<br>')
        for fact in (
            'avg. 21.6',
            'median at 2',
            'strongly right-skewed',
            'present unusual values',
            'between 1 and 100',
        ):
            assert fact in plain

    def test_credible_range_is_said_explicitly(self):
        out = _render_profile_analysis_integer(stats([1, 2, 3, 4, 5]))
        assert 'within a credible range, between 1 and 5' in out.replace('**', '')

    @pytest.mark.parametrize(('name', 'suffix'), [('order_id', '_id'), ('status_code', '_code'), ('ID', '_id')])
    def test_id_or_code_skips_summary_stats_and_outliers(self, name, suffix):
        out = _render_profile_analysis_integer(stats([10, 20, 30, 1000], name=name))
        assert f'naming ({suffix})' in out
        for word in ('median', 'mean', 'iqr', 'quantile', 'outlier', 'min ', 'max ', 'mode '):
            assert word not in out.lower()

    def test_whole_floats_render_as_integers(self):
        out = _render_profile_analysis_integer(stats([1.0, 3.0, None]))
        assert 'between 1 and 3' in out.replace('**', '')


class TestRenderFloat:
    def test_position_spread_range_outliers_nulls_uniques(self):
        out = _render_profile_analysis_float(stats([1.0, 1.5, 2.0, 2.2, 999.5], name='price'))
        plain = out.replace('**', '').replace('`', '')
        for fact in (
            'avg. 201.24',
            'median at 2',
            'strongly right-skewed',
            'present unusual values',
            'between 1 and 999.5',
        ):
            assert fact in plain

    def test_no_mode_for_floats(self):
        assert 'Mode' not in _render_profile_analysis_float(stats([1.5, 1.5, 2.5]))

    def test_small_values_keep_significant_digits(self):
        out = _render_profile_analysis_float(stats([0.0012, 0.5, 0.9]))
        plain = out.replace('**', '').replace('`', '')
        assert 'between 0.0012' in plain


class TestRenderDate:
    def test_range_and_span(self):
        out = _render_profile_analysis_date(stats(pd.to_datetime(['2025-01-01', '2025-01-15', '2025-02-01']), name='d'))
        plain = out.replace('**', '').replace('`', '')
        assert 'span 2025-01-01 to 2025-02-01 (32 days)' in plain

    def test_sentinels_are_named_with_their_counts(self):
        out = _render_profile_analysis_date(stats(pd.to_datetime(['1900-01-01', '1900-01-01', '2025-01-15'])))
        plain = out.replace('**', '').replace('`', '')
        assert 'Possible sentinel dates found: 1900-01-01 (2 occurrences)' in plain


class TestRenderLowCard:

    def test_full_value_counts_and_consistency(self):
        out = _render_profile_analysis_low_card(stats(['active', 'paused', 'active'], name='status'))
        plain = out.replace('**', '').replace('`', '')
        assert 'Value counts: active (2), paused (1).' in plain
        assert 'consistent across 2 values' in plain

    def test_inconsistent_labels_are_quoted_so_whitespace_is_visible(self):
        out = _render_profile_analysis_low_card(stats(['Active', 'active ', 'PAUSED']))
        plain = out.replace('**', '').replace('`', '')
        assert "variants detected ('Active', 'active ')" in plain


class TestRenderHighCard:

    ids_ok  = [f'u{i}' for i in range(12)]
    ids_dup = [f'u{i}' for i in range(11)] + ['u0']

    def test_identifier_fully_unique_is_as_expected(self):
        out = _render_profile_analysis_high_card(stats(self.ids_ok, name='user_id'))
        plain = out.replace('**', '').replace('`', '')
        assert 'Uniqueness is 100% (12/12), as expected' in plain

    def test_identifier_with_duplicates_warns(self):
        out = _render_profile_analysis_high_card(stats(self.ids_dup, name='user_id'))
        plain = out.replace('**', '').replace('`', '')
        assert plain.count('Warning') == 1 and 'below the 100% expected' in plain

    def test_non_identifier_reuse_is_plausible(self):
        out = _render_profile_analysis_high_card(stats(self.ids_dup, name='state'))
        plain = out.replace('**', '').replace('`', '')
        assert 'reuse is plausible' in plain and 'Warning' not in plain

    def test_only_nulls_not_uniques_in_completeness(self):
        out = _render_profile_analysis_high_card(stats(self.ids_ok + [None], name='user_id'))
        plain = out.replace('**', '').replace('`', '')
        assert '1 null' in plain and 'uniques' not in plain


class TestRenderAllNull:
    @pytest.mark.parametrize(
        ('renderer', 'subclass', 'series'),
        [
            (_render_profile_analysis_integer,   'integer',          pd.array([None, None], dtype='Int64')),
            (_render_profile_analysis_float,     'float',            pd.Series([np.nan, np.nan])),
            (_render_profile_analysis_date,      'date',             pd.to_datetime(pd.Series([None, None]))),
            (_render_profile_analysis_low_card,  'low-cardinality',  pd.Series([None, None], dtype='string')),
            (_render_profile_analysis_high_card, 'high-cardinality', pd.Series([None, None], dtype='string')),
        ],
        ids=['integer', 'float', 'date', 'low_card', 'high_card'],
    )
    def test_one_line_and_no_crash(self, renderer, subclass, series):
        st = replace(FieldStats.from_series(pd.Series(series, name='x')), subclass=subclass)
        out = renderer(st).replace('<br>', ': ').replace('`', '')
        assert out == '- x: All values are null (2 nulls); nothing to profile.'
