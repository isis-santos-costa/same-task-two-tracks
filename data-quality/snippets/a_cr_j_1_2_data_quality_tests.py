# TRACK A • Job Task 1.2

# Task:
# 1. Open and read the validation_rules.txt file. According to these rules, what is the required format for the ticket_id?
# 2. The validation_rules.txt file states that the priority field must be an integer between 1 and 5, inclusive. 
#    How many records in service_tickets.csv have a priority value that violates this rule?
# 3. The validation_rules.txt states that the agent_id field must not be empty. 
#    After checking service_tickets.csv, what is the outcome for this rule?
# 4. The validation_rules.txt specifies that the status column must only contain one of three values: 
#    'Open', 'In Progress', or 'Closed'. Your audit has found a fourth, non-compliant status in the dataset. 
#    What is this invalid status value?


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
