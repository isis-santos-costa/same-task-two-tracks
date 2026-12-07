# TRACK A • Job Task 1.1

# Data Profiling
# 1. After loading product_inventory.csv, what is the mean (average) of the stock_quantity column? Round to one decimal point. ✓
# 2. Which product category has the highest frequency (i.e., is the mode) in the dataset? ✓
# 3. Select ALL of the data quality issues that are present in this dataset. ✓
#    ☑ The date_added column has inconsistent date formats.
#    ☐ All values in the stock_quantity column are missing (null).
#    ☑ The price column contains negative values.
#    ☑ The product_id column contains duplicate values. 
# 4. For the issues you found, it's important to explain how you found them and what their business impact is. ✓


# config --------------------------------------------------------------------------------------------------

_act     = 'Data Profiling'
_s_label = 'Profile · Raw'
_t_label = 'profile_raw'

spec = cfg.CellSpec('A', 'Coursera', 'job_task', 1, 1, action=_act, section_label=_s_label, table_label=_t_label)
meta = hlp.get_cell_meta(PATH_OUT_REPORTS, spec)


# load ----------------------------------------------------------------------------------------------------

df = hlp.load_input(PATH_IN_FILES, spec, suffix='inv')


# main ----------------------------------------------------------------------------------------------------

# --- profile • raw ---

profile_raw = hlp.use('get_data_profile', 3)(df, spec.track)


# --- processed: dates, negative price, profile ---

processed_df      = df.query('price >= 0').pipe(hlp.get_iso_date, 'date_added')
profile_processed = hlp.use('get_data_profile', 3)(processed_df, spec.track)


# --- price mean ---

raw_s  =           df['stock_quantity']
proc_s = processed_df['stock_quantity']

(
    avg_stock_cnt_raw, 
    avg_stock_cnt_processed, 
    avg_stock_cnt_pct_diff
) = hlp.get_metric_shift(raw_s, proc_s, lambda s: s.mean())


# observational insights ----------------------------------------------------------------------------------

observational_insights = f"""
<hr>
\n ### Observational Insights

<br>

The profile for the raw table reveals some data quality issues:
* The date format is mixed
* There is a negative price
* There is a repeated product ID

The repeated ID happens for the entity with negative price. 
Processed data standardizes date as ISO and removes this entity.

This is how the average `stock_quantity` changes due to that entity deletion:
* Raw:          {avg_stock_cnt_raw       :,.2f}  
* Processed:    {avg_stock_cnt_processed :,.2f}  
* % Difference: {avg_stock_cnt_pct_diff  :+,.0%}  

The date fix ensures correct sorting and aggregation.
Eliminating duplicate items is important for all metrics.

<hr>
"""


# report --------------------------------------------------------------------------------------------------

_title    = '### Profile · Processed (negative price removed)'
_insights = '\n\n'.join((_title, '`profile_processed`', *profile_processed.sections(), observational_insights))

report_text = hlp.build_report_text(spec, act_res=profile_raw, insights=_insights)
hlp.finish_cell(spec, meta, report_text)
