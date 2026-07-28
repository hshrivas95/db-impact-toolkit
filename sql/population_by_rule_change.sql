-- Query #1 — Requirement -> Affected Population
-- Scenario: a vesting-schedule change applies to Active participants hired on/after
-- 2015-01-01. Sizes the affected population per sponsor & plan for sign-off.
-- Runs standalone:  sqlite3 -header -column db_retirement.sqlite < sql/population_by_rule_change.sql
select
    sponsor_name,
    plan_name,
    count(distinct ppl.participant_id)                  as total_ppl,
    round(avg(vesting_pct), 3)                          as avg_vesting,
    sum(case when vesting_pct < 1 then 1 else 0 end)    as count_not_fully_vested
from sponsors
left join plans        on plans.sponsor_id = sponsors.sponsor_id
left join participants ppl on ppl.plan_id = plans.plan_id
where 1 = 1
  and ppl.status = 'Active'
  and hire_date >= '2015-01-01'
group by sponsor_name, plan_name
order by total_ppl desc;
