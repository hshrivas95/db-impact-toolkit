-- Query #2 — Affected Population -> Forfeiture Pool (dollar impact)
-- Unvested employer contributions = employer_amt * (1 - vesting_pct).
-- Reverts to the plan; offsets the sponsor's future funding (a pool to reallocate,
-- NOT a P&L liability). Proxy note: applied to contributions, not account balances.
-- Runs standalone:  sqlite3 -header -column db_retirement.sqlite < sql/impact_summary.sql
with amount as (
    select
        sponsor_name,
        plan_name,
        ppl.participant_id,
        employer_amt * (1 - vesting_pct) as amount_saved
    from sponsors
    left join plans        on plans.sponsor_id = sponsors.sponsor_id
    left join participants ppl on ppl.plan_id = plans.plan_id
    join contributions contr on contr.participant_id = ppl.participant_id
    where 1 = 1
      and ppl.status = 'Active'
      and hire_date >= '2015-01-01'
)
select
    sponsor_name,
    plan_name,
    round(sum(amount_saved), 2) as forfeiture_pool
from amount
group by sponsor_name, plan_name
order by forfeiture_pool desc;
