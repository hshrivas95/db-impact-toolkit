"""
app.py — Streamlit dashboard for the DB Retirement Population & Impact Toolkit.

This is the UI SHELL. The analysis (the SQL) is the real work and lives in your
head / the sql/ folder. The app just:
  1. reads filter values from sidebar widgets,
  2. binds them as parameters into your queries,
  3. renders the results as tables + charts.

Run it:
    pip install -r requirements.txt
    streamlit run app.py

Everything is standard library + streamlit + pandas. No database server — it
reads the local SQLite file the generator built.
"""

import os
import sqlite3
from datetime import date

import pandas as pd
import streamlit as st

DB = os.path.join(os.path.dirname(__file__), "db_retirement.sqlite")


# --- database plumbing -------------------------------------------------------
# One shared connection, cached so Streamlit doesn't reopen the file on every
# widget interaction. check_same_thread=False because Streamlit reruns in
# different threads.
@st.cache_resource
def get_conn():
    return sqlite3.connect(DB, check_same_thread=False)


def run(sql, params=None):
    """Execute SQL with named parameters and return a DataFrame."""
    return pd.read_sql_query(sql, get_conn(), params=params or {})


# --- your queries, parameterized ---------------------------------------------
# These are Query #1 and #2 you wrote, with the hardcoded filters swapped for
# :named parameters. LIKE '%' is the trick for an "All" option: 'DB' matches
# only DB, '%' matches everything.

POPULATION_SQL = """
SELECT sponsor_name,
       plan_name,
       plans.plan_type,
       COUNT(DISTINCT ppl.participant_id)                     AS total_ppl,
       ROUND(AVG(vesting_pct), 3)                             AS avg_vesting,
       SUM(CASE WHEN vesting_pct < 1 THEN 1 ELSE 0 END)       AS count_not_fully_vested
FROM sponsors
LEFT JOIN plans        ON plans.sponsor_id = sponsors.sponsor_id
LEFT JOIN participants ppl ON ppl.plan_id = plans.plan_id
WHERE plans.plan_type LIKE :plan_type
  AND ppl.status      LIKE :status
  AND ppl.hire_date  >= :hire_cutoff
GROUP BY sponsor_name, plan_name, plans.plan_type
ORDER BY total_ppl DESC;
"""

IMPACT_SQL = """
WITH amount AS (
    SELECT sponsor_name,
           plan_name,
           ppl.participant_id,
           employer_amt * (1 - vesting_pct) AS amount_saved
    FROM sponsors
    LEFT JOIN plans        ON plans.sponsor_id = sponsors.sponsor_id
    LEFT JOIN participants ppl ON ppl.plan_id = plans.plan_id
    JOIN contributions contr ON contr.participant_id = ppl.participant_id
    WHERE plans.plan_type LIKE :plan_type
      AND ppl.status      LIKE :status
      AND ppl.hire_date  >= :hire_cutoff
)
SELECT sponsor_name,
       plan_name,
       ROUND(SUM(amount_saved), 2) AS forfeiture_pool
FROM amount
GROUP BY sponsor_name, plan_name
ORDER BY forfeiture_pool DESC;
"""


# --- page --------------------------------------------------------------------
st.set_page_config(page_title="DB Retirement — Population & Impact Toolkit",
                   layout="wide")

st.title("Defined Benefits — Population & Impact Analysis Toolkit")
st.caption("Requirement → affected population → dollar impact → data-quality gaps. "
           "Synthetic record-keeping data; no real participant information.")

if not os.path.exists(DB):
    st.error("Database not found. Run `python generate_data.py` first.")
    st.stop()

# --- sidebar: the "requirement" as filters -----------------------------------
st.sidebar.header("Requirement filters")
plan_type = st.sidebar.selectbox("Plan type", ["All", "DB", "DC", "401k"])
status = st.sidebar.selectbox(
    "Participant status", ["All", "Active", "Terminated", "Retired", "Deceased"],
    index=1,  # default Active
)
hire_cutoff = st.sidebar.date_input("Hired on or after", value=date(2015, 1, 1))

params = {
    "plan_type": "%" if plan_type == "All" else plan_type,
    "status": "%" if status == "All" else status,
    "hire_cutoff": hire_cutoff.isoformat(),
}

tab_pop, tab_impact, tab_dq, tab_sql = st.tabs(
    ["Affected Population", "Forfeiture Impact", "Data-Quality Gaps", "SQL Runner"]
)

# --- Tab 1: population (your Query #1) ---------------------------------------
with tab_pop:
    st.subheader("Affected population by sponsor & plan")
    df = run(POPULATION_SQL, params)
    c1, c2 = st.columns(2)
    c1.metric("Plans in scope", f"{len(df):,}")
    c2.metric("Total affected participants", f"{int(df['total_ppl'].sum()):,}")
    st.dataframe(df, width="stretch")
    if not df.empty:
        st.bar_chart(df.set_index("plan_name")["total_ppl"])

# --- Tab 2: impact (your Query #2) ------------------------------------------
with tab_impact:
    st.subheader("Forfeiture pool available to reallocate")
    st.caption("Unvested employer contributions: employer_amt × (1 − vesting_pct). "
               "Reverts to the plan; offsets the sponsor's future funding.")
    df = run(IMPACT_SQL, params)
    st.metric("Total forfeiture pool ($)", f"{df['forfeiture_pool'].sum():,.2f}")
    st.dataframe(df, width="stretch")
    if not df.empty:
        st.bar_chart(df.set_index("plan_name")["forfeiture_pool"])

# --- Tab 3: data-quality gaps (your Query #3 — not written yet) --------------
with tab_dq:
    st.subheader("Data-quality gap report")
    dq_path = os.path.join(os.path.dirname(__file__), "sql", "dq_gaps.sql")
    if os.path.exists(dq_path):
        with open(dq_path) as f:
            dq_sql = f.read()
        st.caption("Scoped to the sidebar filters. Two checks can't be scoped — "
                   "see the scope_note column.")
        st.dataframe(run(dq_sql, params), width="stretch")
    else:
        st.info(
            "Query #3 not written yet. When you write it, save it as "
            "`sql/dq_gaps.sql` and it will appear here automatically.\n\n"
            "Checks to build: missing DOB, terminated-without-term-date, "
            "duplicate SSNs, orphaned contributions, future hire dates, "
            "negative-amount transactions."
        )

# --- Tab 4: raw SQL runner ---------------------------------------------------
with tab_sql:
    st.subheader("Ad-hoc SQL")
    st.caption("Run any query against the database. Read-only work; it's your local file.")
    q = st.text_area("SQL", "SELECT * FROM participants LIMIT 20;", height=140)
    if st.button("Run"):
        try:
            st.dataframe(run(q), width="stretch")
        except Exception as e:
            st.error(f"{type(e).__name__}: {e}")
