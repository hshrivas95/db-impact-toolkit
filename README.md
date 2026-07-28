# Defined Benefits — Population & Impact Analysis  
  
App to size the impact of a plan change by sponsors

-- The Problem:

Analyse the impact of plan sponsor changing the vesting schedule. How much population remains affected, the unvested amount surplus if forfeiture occurs and the quality of underlying data.

-- What it does:

1. The first step is to determine the affected population based on sponsors and the plans. | `sql/population_by_rule_change.sql`
2. Based on the base population determined, how much unvested amount exists for this affected population and thus, how much of it is available to be reallocated to other uses if forfeiture occurs  | `sql/impact_summary.sql`
3. Placing governance on top of this, the app also helps us to determine if there are any data gaps in the affected population which should be addressed before signing off on this.  | `sql/dq_gaps.sql`

-- Sample Output:

Scenario: a vesting-schedule change applying to Active participants hired on or after 2015-01-01. 332 participants across 14 plans fall in scope.

Step 1 — affected population (top rows)

sponsor_name             plan_name                          total_ppl  avg_vesting  count_not_fully_vested
-----------------------  ---------------------------------  ---------  -----------  ----------------------
Northwind Manufacturing  Northwind Manufacturing DC Plan     33        0.515        27
Northwind Manufacturing  Northwind Manufacturing 401k Plan   29        0.428        25
Cascade Public Schools   Cascade Public Schools DB Plan      26        0.492        23

Step 2 — unvested employer pool (top rows)

sponsor_name             plan_name                          unvested_pool
-----------------------  ---------------------------------  -------------
Northwind Manufacturing  Northwind Manufacturing DC Plan       $83,661.94
Northwind Manufacturing  Northwind Manufacturing 401k Plan     $80,683.52
Cascade Public Schools   Cascade Public Schools DB Plan        $75,615.30

Step 3 — data-quality gaps (scoped to the same population)

gap_check                                        failing_records  scope_note
-----------------------------------------------  ---------------  -----------------------------
Future-dated hire date                             6              in scope
Missing date of birth                              2              in scope
Negative transaction amount                        1              in scope
Duplicate SSN across participant records           0              in scope


Reading it: Northwind Manufacturing leads on both counts: the largest affected population and the largest unvested pool, so remediation and stakeholder communication should start there. Across nearly every plan the majority of affected participants are not fully vested, which is what makes this amendment material. 
  
## How to run it

Requirements: Python 3.9+. The database is SQLite — no server needed.

```bash
# 1. Install dependencies (needed only for the dashboard)
pip3 install -r requirements.txt

# 2. Generate the synthetic database (~2,000 participants, 6 sponsors, 14 plans)
python3 generate_data.py

# 3. Run a query directly
sqlite3 -header -column db_retirement.sqlite < sql/population_by_rule_change.sql
sqlite3 -header -column db_retirement.sqlite < sql/impact_summary.sql

# 4. Or launch the dashboard (all three queries, with filters)
python3 -m streamlit run app.py
```

The dashboard opens at `http://localhost:8501`.

`sql/dq_gaps.sql` is parameterized and normally runs through the dashboard. To run it
standalone, set the parameters first:

```bash
sqlite3 -header -column db_retirement.sqlite
.param set :plan_type '%'
.param set :status 'Active'
.param set :hire_cutoff '2015-01-01'
.read sql/dq_gaps.sql

5. Decision/Reasoning:  
    1. Forfeiture pool, not “liability”: While building this project, at one instance, the forfeiture pool was being considered a liability for the sponsors. This led me to questioning the thinking as if the participants decide to forfeit it, the unvested amount will remain with the sponsors and this, in turn, will be the opposite of liability for them. This pool can be utilised in various ways by them. This was an example where I caught AI framing a positive into a negative light and correcting it.  
    2. Here, according to the data availability, the contributions have been considered for vesting, not balances.
    3. Negative transaction amounts are reported as
defects here. In a system that books distributions with a negative sign this would be valid
data, so the convention should be confirmed before any remediation is actioned.  
    4. Data Quality checks applied on the data to identify gaps before signing off. Duplicates/nulls for important information, etc. were also identified for remediation before taking any action to increase accountability from the sponsor’s end.  

## Not yet built

- **Election-eligible population.** When a vesting schedule is amended, participants with at
  least three years of service must be permitted to elect to remain on the prior schedule.
  Identifying that group requires measuring service back from the amendment's effective date,
  and treating `hire_date` as a proxy for ERISA years of service.
- **Participant-level detail extracts** to support remediation.

## Data note

All data in this project is randomly generated by `generate_data.py`. It contains no real
participant information and no data from any organisation. Data-quality defects are injected
deliberately so the gap report has genuine issues to detect; any resemblance to real records
is coincidental.
