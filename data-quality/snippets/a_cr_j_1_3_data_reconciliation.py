# TRACK A • Job Task 1.3

# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'job_task', 1, 3, action='Data Reconciliation', table_label='target_table')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec, show_title=True)


# load ----------------------------------------------------------------------------------------------------

source_df = hlp.load_input(PATH_IN_FILES, spec, suffix='source')
target_df = hlp.load_input(PATH_IN_FILES, spec, suffix='target')


# main ----------------------------------------------------------------------------------------------------

result = hlp.reconcile_tables(source_df, target_df)

reconciliation_report = hlp.build_reconciliation_report(result, spec.track)
source_table = hlp.style_table(source_df, spec.track)
target_table = hlp.style_table(target_df, spec.track)


# report --------------------------------------------------------------------------------------------------

_intro = '`source_table`' + '<br>' + source_table + '<br>'
report_text = hlp.build_report_text(spec, target_df, artifact=reconciliation_report, intro=_intro)
hlp.finish_cell(spec, meta, report_text)
