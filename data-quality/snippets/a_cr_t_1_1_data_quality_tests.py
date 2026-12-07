# TRACK A • Task 1.1
# Your report must include:
# • A brief profile of the dataset using descriptive statistics or summary measures ✓
# • At least three distinct data quality issues found in customer_data ✓
# • A short explanation of how you detected each issue using evidence from the dataset ✓
# • A brief statement about why the identified issues matter for downstream analysis or reporting ✓


# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'task', 1, 1, action='Data Quality Tests', table_label='dq_tests')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# dq rules ------------------------------------------------------------------------------------------------

tests = hlp.get_dq_tests(df, cfg.RULES_CONFIG, version=1)


# report --------------------------------------------------------------------------------------------------

report_text = hlp.build_report_text(spec, df, tests)
hlp.finish_cell(spec, meta, report_text)
