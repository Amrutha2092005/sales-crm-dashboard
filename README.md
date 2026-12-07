# Sales CRM: Pipeline and Follow-Up Dashboard

A sales CRM data model in SQL with reporting views and a Power BI dashboard. It traces each opportunity from first contact to closure, measures conversion by lead source, and gives every salesperson a list of overdue open leads to call.

## What's here

```
sql/
  01_schema.sql            tables: sales_reps, sales_stages, leads, lead_stage_history, follow_ups
  02_views.sql             reporting views (lead journey, conversion by source, overdue leads)
  03_analysis_queries.sql  ad-hoc queries: funnel, single-lead trail, salesperson scorecard
scripts/
  build_database.py        builds crm.db, loads sample data, exports CSVs for Power BI
powerbi/
  data/                    CSV exports that Power BI imports
  measures.dax             DAX measures
  BUILD_REPORT.md          step-by-step guide to building the dashboard
tests/
  test_views.py            checks the views compute what they claim
```

## Data model

Every table links back to a lead by `lead_id`:

```
sales_reps ──< leads >── (source)
                 │
                 ├──< lead_stage_history >── sales_stages
                 └──< follow_ups
```

- `lead_stage_history` gets a row each time a lead enters a stage (New, Contacted, Qualified, Proposal, Negotiation, then Won or Lost). The latest row is the lead's current stage.
- `follow_ups` records every call, email or meeting, with the date of the next planned contact.

## Key metrics

**Conversion by source** is defined as *distinct won leads ÷ all distinct leads* for each source:

```sql
COUNT(DISTINCT CASE WHEN st.is_won = 1 THEN l.lead_id END) * 100.0
  / COUNT(DISTINCT l.lead_id)
```

The view joins `follow_ups` on purpose, so a lead with five follow-ups appears on five rows. Counting distinct `lead_id`s keeps the rate correct anyway. `tests/test_views.py` checks this against an independent calculation and confirms a naive `COUNT(*)` would have over-counted.

**Overdue open leads** are leads that aren't Won or Lost whose most recent follow-up planned a next contact before the report date. `v_overdue_open_leads` lists them per owner with `days_overdue`, and `v_overdue_by_owner` summarises the count per salesperson.

## Running it

Needs Python 3.10+ (no extra packages for the build script).

```bash
python scripts/build_database.py            # builds crm.db and powerbi/data/*.csv as of today
python scripts/build_database.py --as-of 2026-12-07 --leads 600 --seed 1
```

Sample output:

```
Conversion by source
  Referral         22 won /  65 leads =  33.8%
  Website           5 won /  52 leads =   9.6%
  Trade Show        8 won /  85 leads =   9.4%
  ...
Overdue open leads by owner
  Ananya Sharma     4 overdue (oldest 8 days)
  Karthik Rao       4 overdue (oldest 12 days)
  ...
```

Open `crm.db` in [DB Browser for SQLite](https://sqlitebrowser.org/) or the `sqlite3` shell to run the queries in `sql/03_analysis_queries.sql`.

Run the tests with:

```bash
pip install pytest
python -m pytest
```

## Dashboard

The Power BI report has two main pages:

1. **Pipeline overview**: KPI cards, conversion rate by source, stage funnel, filters by owner, source and date.
2. **Follow-up queue**: overdue open leads by owner and a call list sorted by days overdue.

See [powerbi/BUILD_REPORT.md](powerbi/BUILD_REPORT.md) for how it's built and [powerbi/measures.dax](powerbi/measures.dax) for the measures.

<!-- After building the report, add screenshots here:
![Pipeline overview](docs/pipeline-overview.png)
![Follow-up queue](docs/follow-up-queue.png)
-->

## Sample data

All companies, contacts and salespeople are randomly generated. Win rates differ by source on purpose (referrals convert best, cold calls worst) so the dashboard has something to show.
