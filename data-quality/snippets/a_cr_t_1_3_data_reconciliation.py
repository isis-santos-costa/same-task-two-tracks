# TRACK A • Task 1.3
# Ponder about the questions below.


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

intro = """
<br>Ponder about the questions below:<br><br>
**1. What can cause the situation in the table below?**
<br>
**2. What can be affirmed from the following assertion?**<br>
« A reconciliation check compares total invoice counts between
two systems and finds that the source has 8,215 records while
the target has 8,215 records. »
<br>
**3. What can be concluded?**<br>
« A source system contains 15,200 customer records. 
After loading to a reporting table, the target contains 15,200 records,
but a spot check shows several customer IDs in the target do not match
the corresponding IDs in the source. »
<br>
"""

report_text = hlp.build_report_text(spec, df, formats=fmt, intro=intro)
hlp.finish_cell(spec, meta, report_text)
