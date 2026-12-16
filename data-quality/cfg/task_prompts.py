# task_prompts.py -----------------------------------------------------------------------------------------

from config import TASK_IDS

TASK_PROMPTS = {


'cr_t_1_1': """
Prepare a report including:
- A brief _profile_ of the dataset using descriptive statistics
- At least three distinct _data quality issues_ found in customer_data
- A short explanation of how each issue got detected using evidence from the dataset
- A brief statement about why the identified issues matter for downstream analysis or reporting
""",


'cr_t_1_2': """
Prepare a report including:
- A brief _profile_ of the dataset using descriptive statistics
- At least three distinct _data quality issues_ found in customer_data
- A short explanation of how each issue got detected using evidence from the dataset
- A brief statement about why the identified issues matter for downstream analysis or reporting
""",


'cr_t_1_3': """
Ponder about the questions below:<br><br>

**1. What can cause the situation in the table below?**<br>

**2. What can be affirmed from the following assertion?**<br>
« A reconciliation check compares total invoice counts between
two systems and finds that the source has 8,215 records while
the target has 8,215 records. »<br>

**3. What can be concluded?**<br>
« A source system contains 15,200 customer records. 
After loading to a reporting table, the target contains 15,200 records,
but a spot check shows several customer IDs in the target do not match
the corresponding IDs in the source. »
<br>
""",


'cr_j_1_1': """
Data Profiling
1. From `product_inventory.csv`, what is the average stock_quantity?  
2. Which product category has the highest frequency (i.e., is the mode) in the dataset?  
3. Select ALL of the data quality issues that are present in this dataset.  
   ☐ The `date_added` column has inconsistent date formats.  
   ☐ All values in the `stock_quantity` column are missing (null).  
   ☐ The price column contains negative values.  
   ☐ The `product_id` column contains duplicate values.  
4. For the issues found, describe how were they deteccted and what their business impact is.
""",


'cr_j_1_2': """
1. According to the `validation_rules.txt` file, what is the required format for the `ticket_id`?
2. The rules state that the priority field must be an integer between 1 and 5, inclusive. 
   How many records in `service_tickets.csv` have a priority value that violates this rule?
3. The rules state that the `agent_id` field must not be empty. 
   What is the outcome for this rule?
4. The rules specify that the status column must only contain one of three values: 
   'Open', 'In Progress', or 'Closed'. Audit reveals a fourth, non-compliant status in the dataset. 
   What is this invalid status value?
""",


'cr_j_1_3': """
Reconcile data across systems.
""",


'cr_s_2_1': """
Profile a dataset and surface quality risks.<br>
Generate an output file with `mean`, `median`, `N_missing`.
""",


'cr_j_2_1': """
- Characterize the missing data.<br>
- Create a bar chart of missing values.<br>
- Optional: Create additional visualizations.
""",


'cr_j_2_2': """
Ensure data uniqueness.
""",

}

_unknown = set(TASK_PROMPTS) - set(TASK_IDS)
assert not _unknown, f'Prompts for unregistered tasks: {sorted(_unknown)}'

_missing = set(TASK_IDS) - set(TASK_PROMPTS)
if _missing:
    print(f'WARNING: tasks without a prompt: {sorted(_missing)}')
