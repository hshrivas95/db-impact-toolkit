"""
generate_data.py — builds a synthetic Defined Benefits (DB) / Defined Contribution (DC)
retirement record-keeping database in SQLite.

Fully self-contained: standard library only (sqlite3, random, datetime).
Deterministic seed so results are reproducible for demos / interviews.

Intentional data-quality defects are injected on purpose so the gap-detection
queries have real issues to surface (see DEFECTS constant below).
"""

import sqlite3
import random
from datetime import date, timedelta
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "db_retirement.sqlite")
SEED = 42

# How many defects of each kind we inject — the DQ report should find these counts.
DEFECTS = {
    "missing_dob": 18,
    "terminated_without_term_date": 22,
    "duplicate_ssn": 12,          # pairs sharing an SSN
    "orphaned_contribution": 15,  # contributions pointing at no participant
    "future_hire_date": 9,
    "negative_balance_txn": 11,
}

SPONSORS = [
    ("KP Health Systems", "Healthcare"),        # stand-in for the "KP client" in the JD
    ("Northwind Manufacturing", "Manufacturing"),
    ("Cascade Public Schools", "Public Sector"),
    ("Meridian Financial", "Financial Services"),
    ("Atlas Logistics", "Transportation"),
    ("Beacon University", "Education"),
]

PLAN_TYPES = ["DB", "DC", "401k"]
PARTICIPANT_STATUS = ["Active", "Terminated", "Retired", "Deceased"]
TXN_TYPES = ["Contribution", "Distribution", "Rollover", "Loan", "Fee"]

FIRST = ["James", "Mary", "Robert", "Linda", "Michael", "Patricia", "David", "Priya",
         "Wei", "Ananya", "Carlos", "Fatima", "Sanjay", "Grace", "Ahmed", "Nina"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Patel",
        "Chen", "Nguyen", "Kumar", "Okafor", "Rossi", "Haddad", "Silva", "Reddy"]


def d(y, m, day):
    return date(y, m, day).isoformat()


def rand_date(start_year, end_year, rng):
    start = date(start_year, 1, 1)
    end = date(end_year, 12, 31)
    delta = (end - start).days
    return (start + timedelta(days=rng.randint(0, delta))).isoformat()


def build():
    rng = random.Random(SEED)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    cur.executescript(
        """
        CREATE TABLE sponsors (
            sponsor_id   INTEGER PRIMARY KEY,
            sponsor_name TEXT NOT NULL,
            industry     TEXT
        );
        CREATE TABLE plans (
            plan_id        INTEGER PRIMARY KEY,
            sponsor_id     INTEGER NOT NULL,
            plan_name      TEXT NOT NULL,
            plan_type      TEXT NOT NULL,
            effective_date TEXT,
            status         TEXT
        );
        CREATE TABLE participants (
            participant_id INTEGER PRIMARY KEY,
            plan_id        INTEGER NOT NULL,
            first_name     TEXT,
            last_name      TEXT,
            ssn_masked     TEXT,
            dob            TEXT,
            hire_date      TEXT,
            term_date      TEXT,
            status         TEXT,
            vesting_pct    REAL
        );
        CREATE TABLE contributions (
            contribution_id INTEGER PRIMARY KEY,
            participant_id  INTEGER,
            contrib_date    TEXT,
            employee_amt    REAL,
            employer_amt    REAL,
            contrib_type    TEXT
        );
        CREATE TABLE transactions (
            txn_id         INTEGER PRIMARY KEY,
            participant_id INTEGER,
            txn_date       TEXT,
            txn_type       TEXT,
            amount         REAL,
            status         TEXT
        );
        """
    )

    # --- sponsors ---
    for i, (name, industry) in enumerate(SPONSORS, start=1):
        cur.execute("INSERT INTO sponsors VALUES (?,?,?)", (i, name, industry))

    # --- plans ---
    plan_id = 0
    plans = []
    for sponsor_id in range(1, len(SPONSORS) + 1):
        for pt in rng.sample(PLAN_TYPES, rng.randint(1, 3)):
            plan_id += 1
            plans.append(plan_id)
            cur.execute(
                "INSERT INTO plans VALUES (?,?,?,?,?,?)",
                (plan_id, sponsor_id, f"{SPONSORS[sponsor_id-1][0]} {pt} Plan",
                 pt, rand_date(1998, 2015, rng), "Open"),
            )

    # --- participants ---
    n_participants = 2000
    ssn_counter = 100000000
    for pid in range(1, n_participants + 1):
        plan = rng.choice(plans)
        status = rng.choices(PARTICIPANT_STATUS, weights=[60, 25, 12, 3])[0]
        hire = rand_date(1995, 2022, rng)
        term = None
        if status in ("Terminated", "Retired", "Deceased"):
            # term after hire
            hy = int(hire[:4])
            term = rand_date(min(hy + 1, 2023), 2024, rng)
        dob = rand_date(1955, 1998, rng)
        ssn_counter += 1
        ssn = f"XXX-XX-{str(ssn_counter)[-4:]}"
        vest = round(rng.choice([0, 0.2, 0.4, 0.6, 0.8, 1.0]), 2)
        cur.execute(
            "INSERT INTO participants VALUES (?,?,?,?,?,?,?,?,?,?)",
            (pid, plan, rng.choice(FIRST), rng.choice(LAST), ssn, dob,
             hire, term, status, vest),
        )

    # --- contributions ---
    cid = 0
    for pid in range(1, n_participants + 1):
        for _ in range(rng.randint(0, 8)):
            cid += 1
            emp = round(rng.uniform(200, 4000), 2)
            empr = round(emp * rng.uniform(0.25, 1.0), 2)
            cur.execute(
                "INSERT INTO contributions VALUES (?,?,?,?,?,?)",
                (cid, pid, rand_date(2016, 2024, rng), emp, empr, "Regular"),
            )

    # --- transactions ---
    tid = 0
    for pid in range(1, n_participants + 1):
        for _ in range(rng.randint(0, 5)):
            tid += 1
            cur.execute(
                "INSERT INTO transactions VALUES (?,?,?,?,?,?)",
                (tid, pid, rand_date(2016, 2024, rng), rng.choice(TXN_TYPES),
                 round(rng.uniform(100, 25000), 2), "Posted"),
            )

    con.commit()

    # -----------------------------------------------------------------
    # Inject intentional data-quality defects
    # -----------------------------------------------------------------
    all_pids = list(range(1, n_participants + 1))

    # 1. missing DOB
    for p in rng.sample(all_pids, DEFECTS["missing_dob"]):
        cur.execute("UPDATE participants SET dob=NULL WHERE participant_id=?", (p,))

    # 2. terminated/retired/deceased without a term_date
    termed = [r[0] for r in cur.execute(
        "SELECT participant_id FROM participants WHERE status<>'Active'").fetchall()]
    for p in rng.sample(termed, DEFECTS["terminated_without_term_date"]):
        cur.execute("UPDATE participants SET term_date=NULL WHERE participant_id=?", (p,))

    # 3. duplicate SSNs (two people sharing one SSN)
    for _ in range(DEFECTS["duplicate_ssn"]):
        a, b = rng.sample(all_pids, 2)
        ssn = cur.execute(
            "SELECT ssn_masked FROM participants WHERE participant_id=?", (a,)).fetchone()[0]
        cur.execute("UPDATE participants SET ssn_masked=? WHERE participant_id=?", (ssn, b))

    # 4. orphaned contributions (participant_id that does not exist)
    for _ in range(DEFECTS["orphaned_contribution"]):
        cid += 1
        cur.execute(
            "INSERT INTO contributions VALUES (?,?,?,?,?,?)",
            (cid, 999999 + cid, rand_date(2016, 2024, rng),
             round(rng.uniform(200, 4000), 2), 0, "Regular"),
        )

    # 5. future-dated hire dates
    for p in rng.sample(all_pids, DEFECTS["future_hire_date"]):
        cur.execute("UPDATE participants SET hire_date=? WHERE participant_id=?",
                    (d(2027, 6, 1), p))

    # 6. negative-amount transactions
    for _ in range(DEFECTS["negative_balance_txn"]):
        p = rng.choice(all_pids)
        tid += 1
        cur.execute(
            "INSERT INTO transactions VALUES (?,?,?,?,?,?)",
            (tid, p, rand_date(2016, 2024, rng), "Distribution",
             -round(rng.uniform(100, 5000), 2), "Posted"),
        )

    con.commit()

    # summary
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ["sponsors", "plans", "participants", "contributions", "transactions"]}
    con.close()
    print(f"Built {DB_PATH}")
    for k, v in counts.items():
        print(f"  {k:14} {v:>8,}")
    print("Injected defects (the DQ report should find these):")
    for k, v in DEFECTS.items():
        print(f"  {k:28} {v}")


if __name__ == "__main__":
    build()
