# TRACK A • Job Task 2.1 • Analyze Missing Data

# Your code for visualizing missing data
# Create bar chart of missing values
# Optional: Create additional visualizations


# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'job_task', 2, 1, action='Data Profiling', table_label='transaction_data_profile')
meta = get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

profile = use('get_data_profile', 3)(df, spec.track)


# report --------------------------------------------------------------------------------------------------

report_text = build_report_text(spec, act_res=profile)
finish_cell(spec, meta, report_text)
