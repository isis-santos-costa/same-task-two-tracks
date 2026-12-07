# TRACK A • Job Task 2.1 • Analyze Missing Data

# Your code for visualizing missing data
# Create bar chart of missing values
# Optional: Create additional visualizations


# config --------------------------------------------------------------------------------------------------

MIN_GROUP_GAP = 0.05
MIN_EFFECT    = 0.03

target_col = 'Gender'
spec = cfg.CellSpec('A', 'Coursera', 'job_task', 2, 1, action='Data Imputation (⚠︎ use with caution)')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

imputation_report = hlp.get_imputation_report(df, spec, target_col, MIN_GROUP_GAP, MIN_EFFECT)


# report --------------------------------------------------------------------------------------------------

report_text = hlp.build_report_text(spec, artifact='', insights=imputation_report)
hlp.finish_cell(spec, meta, report_text)
