"""Build crm.db from the SQL files, fill it with realistic sample data,
and export CSVs for Power BI into powerbi/data/.

Usage:
    python scripts/build_database.py                 # sample data as of today
    python scripts/build_database.py --as-of 2026-12-07 --leads 600
"""
import argparse
import csv
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "crm.db"
EXPORT_DIR = ROOT / "powerbi" / "data"

REPS = [
    (1, "Ananya Sharma", "North"), (2, "Karthik Rao", "South"), (3, "Priya Nair", "South"),
    (4, "Rohit Verma", "North"), (5, "Sneha Das", "East"), (6, "Vikram Singh", "West"),
]
STAGES = [  # id, name, order, is_closed, is_won
    (1, "New", 1, 0, 0), (2, "Contacted", 2, 0, 0), (3, "Qualified", 3, 0, 0),
    (4, "Proposal", 4, 0, 0), (5, "Negotiation", 5, 0, 0),
    (6, "Won", 6, 1, 1), (7, "Lost", 7, 1, 0),
]
# Chance that a lead from each source moves forward at each step.
SOURCE_PROGRESS = {
    "Referral": 0.80, "Trade Show": 0.70, "LinkedIn": 0.66,
    "Website": 0.62, "Email Campaign": 0.55, "Cold Call": 0.48,
}
CHANNELS = ["Call", "Email", "Meeting", "WhatsApp"]
OUTCOMES = ["Interested", "Asked for pricing", "Sent brochure", "Call back later",
            "Demo scheduled", "Discussed requirements", "No answer"]
COMPANY_A = ["Shree", "Apex", "Nova", "Ganga", "Sai", "Prime", "Blue Ridge", "Vertex",
             "Eastern", "Kaveri", "Sunrise", "Orbit", "Deccan", "Lotus", "Indus"]
COMPANY_B = ["Minerals", "Logistics", "Infra", "Textiles", "Foods", "Pharma", "Steels",
             "Retail", "Tech", "Agro", "Motors", "Energy"]
FIRST = ["Rahul", "Divya", "Arjun", "Meera", "Sanjay", "Kavya", "Nikhil", "Pooja",
         "Aditya", "Lakshmi", "Harsha", "Neha", "Manoj", "Swathi", "Imran", "Ritu"]
LAST = ["Gupta", "Reddy", "Iyer", "Patel", "Khan", "Mehta", "Joshi", "Bose", "Pillai", "Yadav"]


def run_sql_file(conn, name):
    conn.executescript((SQL_DIR / name).read_text())


def generate(conn, as_of: date, n_leads: int, seed: int):
    rng = random.Random(seed)
    conn.executemany("INSERT INTO sales_reps VALUES (?, ?, ?)", REPS)
    conn.executemany("INSERT INTO sales_stages VALUES (?, ?, ?, ?, ?)", STAGES)
    conn.execute("INSERT INTO report_settings VALUES (1, ?)", (as_of.isoformat(),))

    sources = list(SOURCE_PROGRESS)
    for lead_id in range(1, n_leads + 1):
        source = rng.choices(sources, weights=[3, 4, 3, 2, 2, 3])[0]
        owner = rng.choice(REPS)[0]
        first_contact = as_of - timedelta(days=rng.randint(5, 240))
        conn.execute(
            "INSERT INTO leads VALUES (?, ?, ?, ?, ?, ?)",
            (lead_id, f"{rng.choice(COMPANY_A)} {rng.choice(COMPANY_B)}",
             f"{rng.choice(FIRST)} {rng.choice(LAST)}", source, owner, first_contact.isoformat()),
        )

        # Walk the lead forward through the open stages.
        day = first_contact
        path = [(1, day)]
        p = SOURCE_PROGRESS[source]
        for stage_id in (2, 3, 4, 5):
            gap = rng.randint(3, 21)
            if day + timedelta(days=gap) >= as_of or rng.random() > p:
                break
            day += timedelta(days=gap)
            path.append((stage_id, day))

        # Decide whether the lead has closed, and how. Leads that stalled
        # more than a month ago are closed out; recent ones may still be open.
        last_stage = path[-1][0]
        gap = rng.randint(3, 25)
        close_day = day + timedelta(days=gap)
        stalled = (as_of - day).days > 30
        if close_day < as_of and (stalled or rng.random() < 0.5):
            if last_stage == 5 and rng.random() < p + 0.1:
                path.append((6, close_day))                         # Won
            else:
                path.append((7, close_day))                         # Lost
        conn.executemany(
            "INSERT INTO lead_stage_history (lead_id, stage_id, entered_at) VALUES (?, ?, ?)",
            [(lead_id, s, d.isoformat()) for s, d in path],
        )

        # Follow-ups between first contact and closure (or today).
        closed = path[-1][0] in (6, 7)
        end = path[-1][1] if closed else as_of - timedelta(days=1)
        span = max((end - first_contact).days, 1)
        n_follow = rng.randint(1, 6)
        dates = sorted(first_contact + timedelta(days=rng.randint(0, span)) for _ in range(n_follow))
        if not closed:
            # Open leads are being worked: the latest touch was in the last three weeks.
            dates[-1] = max(dates[-1], as_of - timedelta(days=rng.randint(1, 21)))
        for i, d in enumerate(dates):
            is_last = i == len(dates) - 1
            if is_last and closed:
                next_contact = None
            else:
                # The latest follow-up of an open lead may be planned in the past (overdue).
                next_contact = d + timedelta(days=rng.randint(2, 14))
            conn.execute(
                "INSERT INTO follow_ups (lead_id, rep_id, contact_date, channel, outcome, next_contact_date) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (lead_id, owner, d.isoformat(), rng.choice(CHANNELS), rng.choice(OUTCOMES),
                 next_contact.isoformat() if next_contact else None),
            )
    conn.commit()


def export_csvs(conn):
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    exports = {
        "sales_reps": "SELECT * FROM sales_reps",
        "sales_stages": "SELECT * FROM sales_stages",
        "leads": "SELECT * FROM leads",
        "lead_stage_history": "SELECT * FROM lead_stage_history",
        "follow_ups": "SELECT * FROM follow_ups",
        "lead_journey": "SELECT * FROM v_lead_journey",
        "overdue_open_leads": "SELECT * FROM v_overdue_open_leads",
        "report_settings": "SELECT * FROM report_settings",
    }
    for name, query in exports.items():
        cur = conn.execute(query)
        with open(EXPORT_DIR / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([c[0] for c in cur.description])
            w.writerows(cur.fetchall())


def build(as_of: date, n_leads: int = 400, seed: int = 42, db_path: Path = DB_PATH, export=True):
    db_path.unlink(missing_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    run_sql_file(conn, "01_schema.sql")
    generate(conn, as_of, n_leads, seed)
    run_sql_file(conn, "02_views.sql")
    if export:
        export_csvs(conn)
    return conn


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today(),
                        help="report date used for 'overdue' (default: today)")
    parser.add_argument("--leads", type=int, default=400)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    conn = build(args.as_of, args.leads, args.seed)
    print(f"Built {DB_PATH.name} as of {args.as_of} and exported CSVs to {EXPORT_DIR.relative_to(ROOT)}/\n")
    print("Conversion by source")
    for row in conn.execute(
        "SELECT source, total_leads, won_leads, conversion_pct FROM v_conversion_by_source ORDER BY conversion_pct DESC"
    ):
        print(f"  {row[0]:<15} {row[2]:>3} won / {row[1]:>3} leads = {row[3]:>5}%")
    print("\nOverdue open leads by owner")
    for row in conn.execute(
        "SELECT owner_name, overdue_leads, most_days_overdue FROM v_overdue_by_owner ORDER BY overdue_leads DESC"
    ):
        print(f"  {row[0]:<15} {row[1]:>3} overdue (oldest {row[2]} days)")
    conn.close()


if __name__ == "__main__":
    main()
