# test_profile_summary.py ---------------------------------------------------------------------------------

import pandas as pd
import pytest

from helpers import (
    _build_profile_summary_bullets,
    _build_completeness_note,
    _build_uniqueness_note,
    _build_outlier_note,
)


class TestSummaryBullets:

    def test_profile_summary_bullets_omit_empty_notes(self):
        df = pd.DataFrame(
            {
                'column_name'  : ['a'],
                'non_null_cnt' : [5],
                'outlier_cnt'  : [0],
            }
        )
        out   = _build_profile_summary_bullets(
            df,
            total_records     = 5,
            duplicate_row_cnt = None,
            date_assessment   = '',
        )
        lines = out.splitlines()
        assert len(lines) == 2
        assert all(line.startswith('- ') for line in lines)

    def test_profile_summary_bullets_displays_date_assessment(self):
        df = pd.DataFrame({'column_name'  : ['a'], 'non_null_cnt': [10]})
        out   = _build_profile_summary_bullets(df, 5, None, '<date assessment>')
        assert '<date assessment>' in out


class TestCompleteness:

    def test_completeness_flags_columns_with_nulls(self):
        df = pd.DataFrame({'column_name': ['a', 'b'], 'non_null_cnt': [10, 8]})
        assert '`b`'     in _build_completeness_note(df, 10)
        assert '`a`' not in _build_completeness_note(df, 10)

    def test_completeness_clean(self):
        df = pd.DataFrame({'column_name': ['a'], 'non_null_cnt': [10]})
        assert 'No missing values' in _build_completeness_note(df, 10)


class TestUniqueness:

    def test_uniqueness_note_handles_none_zero_one_and_many(self):
        assert _build_uniqueness_note(None) == ''
        assert '100% uniqueness verified'    in _build_uniqueness_note(0)
        assert '1 duplicate row</span>'      in _build_uniqueness_note(1)
        assert '1,250 duplicate rows</span>' in _build_uniqueness_note(1_250)


class TestOutliers:

    def test_outlier_flags_columns_with_outliers(self):
        df = pd.DataFrame({'column_name': ['a', 'b'], 'outlier_cnt': [0, 3]})
        assert '`b`'     in _build_outlier_note(df)
        assert '`a`' not in _build_outlier_note(df)

    @pytest.mark.parametrize('df', [
        pd.DataFrame({'column_name': ['a', 'b'], 'outlier_cnt': [0, 0]}),
        pd.DataFrame({'column_name': ['a', 'b']}),
    ], ids=['all_counts_zero', 'column_missing'])
    def test_outlier_note_clean(self, df):
        assert 'No outliers' in _build_outlier_note(df)
