# TRACK A • Job Task 2.2 • Ensure data uniqueness


# config --------------------------------------------------------------------------------------------------

composite_keys = [('Date', 'Product', 'Region')]
spec = cfg.CellSpec('A', 'Coursera', 'job_task', 2, 2, action='Uniqueness', table_label='simple_uniqueness')
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec)


# main ----------------------------------------------------------------------------------------------------

simple_uniqueness_df = hlp.get_simple_uniqueness_df(df)

assessment_df = hlp.get_key_assessment(df, composite_keys)
key_table  = hlp.style_table(
    assessment_df, spec.track,
    formats={'unique_pct': hlp.fmt_floor_pct, 'unique_cnt': '{:,}', 'duplicate_cnt': '{:,}'},
)
artifact = '<br>' + '\n\n'.join(['`key_assessment`', key_table])


# report --------------------------------------------------------------------------------------------------

report_text = hlp.build_report_text(spec, simple_uniqueness_df, artifact=artifact, right_cols=df.columns)
hlp.finish_cell(spec, meta, report_text)
