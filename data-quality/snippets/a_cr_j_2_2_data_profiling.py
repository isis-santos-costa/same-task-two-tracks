# TRACK A • Job Task 2.2 • Ensure data uniqueness


# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'job_task', 2, 2, action='Data Profiling', table_label='sales_data_profile')
meta = get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

profile = use('get_data_profile', 3)(df, spec.track)


# report --------------------------------------------------------------------------------------------------

report_text = build_report_text(spec, act_res=profile)
finish_cell(spec, meta, report_text)
