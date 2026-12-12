# config --------------------------------------------------------------------------------------------------

spec = cfg.CellSpec('A', 'Coursera', 'task', 1, 3, action='Data Reconciliation', table_label='data_reconciliation')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec, show_title=True)


# load ----------------------------------------------------------------------------------------------------

df = pd.DataFrame(
    data=[
        [  'Source System A', 42_385],
        ['Warehouse Table A', 42_127],
    ],
    columns=['System', 'Record Count'],
)

# report --------------------------------------------------------------------------------------------------

fmt = {'Record Count': '{:,}'}

report_text = hlp.build_report_text(spec, df, formats=fmt)
hlp.finish_cell(spec, meta, report_text)
