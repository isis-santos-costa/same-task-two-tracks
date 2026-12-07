# TRACK A • Job Task 2.2 • Ensure data uniqueness


# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'job_task', 2, 2, action='Uniqueness', table_label='[PLACEHOLDER]')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

# uniqueness


# report --------------------------------------------------------------------------------------------------

report_text = hlp.build_report_text(spec, artifact='')
hlp.finish_cell(spec, meta, report_text)
