# TRACK A • Job Task 2.1 • Analyze Missing Data

# Your code for visualizing missing data
# Create bar chart of missing values
# Optional: Create additional visualizations


# config --------------------------------------------------------------------------------------------------

target_col = 'Gender'
spec = cfg.CellSpec('A', 'Coursera', 'job_task', 2, 1, action='Missing Data', table_label=f'missing_rates_{target_col.lower()}')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

# --- missing data ---

rate_by_col_group, overall_missingness = hlp.get_missing_rates(df, target_col)

# --- observational insights ---

t = THEMES[spec.track.lower()]
observational_insights = f"""
<br>

In a lively read from these **synthetic data**:  
↳ <span style='color: {t['warn']};'>
People named Michael Williams, born in October 2005, who spend not a lot per transaction 
may not like to fill in their gender in forms.
</span>  
↳ <span style='color: {t['ok']};'>
People buying at Smith Group seem to be more than glad to tell their gender.
</span>
    """


# report --------------------------------------------------------------------------------------------------

rendered = hlp.build_missing_rates(target_col, rate_by_col_group, overall_missingness, observational_insights, spec.track)
report_text = hlp.build_report_text(spec, artifact=rendered)
hlp.finish_cell(spec, meta, report_text)
