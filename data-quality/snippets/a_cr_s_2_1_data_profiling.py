# TRACK A • Skill Assessment 2.1 • Profile a dataset and surface quality risks

# Output file: mean, median, N_missing


# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'skill_assessment', 2, 1, action='Data Profiling', table_label='profile_raw')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

# --- output file ---

t_2_1_output = pd.DataFrame({
    'metric': ['mean', 'median', 'N_missing'],
    'value': [
        df['profit'].mean(),
        df['profit'].median(),
        df['profit'].isna().sum()
    ]
})

t_2_1_output.to_csv(meta.path_out, index=False)
meta = meta._replace(path_out=None)


# --- profile • raw ---

profile_raw = hlp.use('get_data_profile', 3)(df, spec.track)


# --- profile • actual vs target ---

actual_vs_target = (df['profit'] - df['target_profit']).to_frame(name='actual_vs_target')
profile_actual_vs_target = hlp.use('get_data_profile', 3)(actual_vs_target, spec.track)

rcv_val, avg_val, med_val = hlp.get_core_profile_stat(
    profile_actual_vs_target, 'actual_vs_target', 'rcv', 'mean', 'median'
)

# observational insights ----------------------------------------------------------------------------------

observational_insights = f"""
{cfg.SMOOTH_HR}
\n ### Observational Insights

<br>

The Core Profile for actual vs target shows:
* A positive performance, with median `{hlp.fmt_signed_usd(med_val)}` and mean `{hlp.fmt_signed_usd(avg_val)}`
* A close-to-normal distribution, slightly left-skewed (mean < median)
* Considerable variability, with a robust coefficient of variation (RCV) of {rcv_val}

<hr>
"""


# report --------------------------------------------------------------------------------------------------

_title    = cfg.SMOOTH_HR + '<h3> Profile · Actual vs Target</h3>'
_insights = '\n\n'.join((_title, '`profile_actual_vs_target`', *profile_actual_vs_target.sections(), observational_insights))

report_text = hlp.build_report_text(spec, act_res=profile_raw, insights=_insights)
hlp.finish_cell(spec, meta, report_text)
