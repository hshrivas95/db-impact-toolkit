-- Query #3 — Data-Quality Gap Report (scoped to the requirement's population)
-- One row per check: how many in-scope records fail, and what it blocks.
-- Feeds the "Data-Quality Gaps" tab in app.py.
--
-- Scoping: the `scoped` CTE resolves the filtered population once; every check
-- references it. Two checks cannot be scoped and say so in their scope_note:
--   * Orphaned contributions have no participant row, so no plan/status to filter on.
--   * Terminated-without-term-date is exempt from the status filter by design —
--     the check is about non-Active participants, so applying an 'Active' filter
--     would always return zero and hide the defect.
--
-- Parameters:  :plan_type  :status  :hire_cutoff   ('%' matches all)
-- Standalone:
--   sqlite3 -header -column db_retirement.sqlite
--   .param set :plan_type '%'
--   .param set :status 'Active'
--   .param set :hire_cutoff '2015-01-01'
--   .read sql/dq_gaps.sql

with scoped as (
    select ppl.*
    from participants ppl
    join plans p on p.plan_id = ppl.plan_id
    where p.plan_type like :plan_type
      and ppl.status   like :status
      and ppl.hire_date >= :hire_cutoff
),
-- same population, but ignoring the status filter (for the termination check)
scoped_any_status as (
    select ppl.*
    from participants ppl
    join plans p on p.plan_id = ppl.plan_id
    where p.plan_type like :plan_type
      and ppl.hire_date >= :hire_cutoff
)

select 'Missing date of birth' as gap_check,
       count(*)               as failing_records,
       'Cannot compute retirement eligibility or RMD age' as operational_impact,
       'in scope' as scope_note
from scoped
where dob is null

union all
select 'Terminated without termination date',
       count(*),
       'Cannot process distribution or freeze vesting',
       'ignores status filter by design'
from scoped_any_status
where status <> 'Active' and term_date is null

union all
select 'Duplicate SSN across participant records',
       count(*),
       'Duplicate person or entry error; tax-reporting risk',
       'in scope'
from scoped
where ssn_masked in (
    select ssn_masked from scoped group by ssn_masked having count(*) > 1
)

union all
select 'Orphaned contribution (no matching participant)',
       count(*),
       'Contribution with no owner; reconciliation break',
       'global - cannot be scoped'
from contributions c
where not exists (
    select 1 from participants p where p.participant_id = c.participant_id
)

union all
select 'Future-dated hire date',
       count(*),
       'Impossible date; blocks service and vesting calculations',
       'in scope'
from scoped
where hire_date > date('now')

union all
select 'Negative transaction amount',
       count(*),
       'Possible mis-booked reversal; confirm sign convention',
       'in scope'
from transactions t
where t.amount < 0
  and exists (select 1 from scoped s where s.participant_id = t.participant_id)

order by failing_records desc;
