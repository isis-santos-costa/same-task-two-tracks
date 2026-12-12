# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'job_task', 1, 2, action='Data Quality Tests', table_label='dq_tests')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

tests = hlp.get_dq_tests(df, cfg.RULES_CONFIG_SERVICE_TICKETS, version=1)


# report --------------------------------------------------------------------------------------------------

report_text = hlp.build_report_text(spec, df, tests)
hlp.finish_cell(spec, meta, report_text)
