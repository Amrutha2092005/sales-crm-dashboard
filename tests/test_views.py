"""Checks that the reporting views compute what the README says they do."""
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from build_database import build  # noqa: E402

AS_OF = date(2026, 12, 7)


@pytest.fixture(scope="module")
def conn(tmp_path_factory):
    db = tmp_path_factory.mktemp("crm") / "test.db"
    c = build(AS_OF, n_leads=300, seed=7, db_path=db, export=False)
    yield c
    c.close()


def current_stage_by_lead(conn):
    latest = {}
    for lead_id, entered_at, order, is_won, is_closed in conn.execute(
        "SELECT h.lead_id, h.entered_at, s.stage_order, s.is_won, s.is_closed "
        "FROM lead_stage_history h JOIN sales_stages s USING (stage_id)"
    ):
        key = (entered_at, order)
        if lead_id not in latest or key > latest[lead_id][0]:
            latest[lead_id] = (key, is_won, is_closed)
    return {k: (v[1], v[2]) for k, v in latest.items()}


def test_conversion_is_distinct_won_over_distinct_leads(conn):
    stage = current_stage_by_lead(conn)
    totals, wins = defaultdict(int), defaultdict(int)
    for lead_id, source in conn.execute("SELECT lead_id, source FROM leads"):
        totals[source] += 1
        wins[source] += stage[lead_id][0]

    rows = conn.execute("SELECT source, total_leads, won_leads, conversion_pct FROM v_conversion_by_source")
    for source, total, won, pct in rows:
        assert total == totals[source]
        assert won == wins[source]
        assert pct == round(100 * wins[source] / totals[source], 1)


def test_repeated_follow_ups_do_not_inflate_counts(conn):
    # A naive COUNT(*) over the same join would count a lead once per follow-up.
    naive = conn.execute(
        "SELECT COUNT(*) FROM leads l JOIN follow_ups f ON f.lead_id = l.lead_id"
    ).fetchone()[0]
    distinct_total = conn.execute("SELECT SUM(total_leads) FROM v_conversion_by_source").fetchone()[0]
    lead_count = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    assert naive > lead_count            # the sample data really has repeated follow-ups
    assert distinct_total == lead_count  # ...and the view still counts each lead once


def test_every_lead_has_exactly_one_current_stage(conn):
    assert conn.execute("SELECT COUNT(*) FROM v_lead_current_stage").fetchone()[0] == \
           conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]


def test_overdue_list_contains_only_open_leads_past_their_next_contact(conn):
    rows = conn.execute(
        "SELECT j.is_closed, o.next_contact_date, o.days_overdue "
        "FROM v_overdue_open_leads o JOIN v_lead_journey j USING (lead_id)"
    ).fetchall()
    assert rows, "sample data should include some overdue leads"
    for is_closed, next_contact, days_overdue in rows:
        assert is_closed == 0
        assert date.fromisoformat(next_contact) < AS_OF
        assert days_overdue == (AS_OF - date.fromisoformat(next_contact)).days


def test_no_open_lead_with_a_past_next_contact_is_missed(conn):
    expected = conn.execute(
        "SELECT COUNT(*) FROM v_lead_journey WHERE is_closed = 0 AND next_contact_date < '2026-12-07'"
    ).fetchone()[0]
    assert conn.execute("SELECT COUNT(*) FROM v_overdue_open_leads").fetchone()[0] == expected


def test_overdue_by_owner_adds_up(conn):
    total = conn.execute("SELECT SUM(overdue_leads) FROM v_overdue_by_owner").fetchone()[0]
    assert total == conn.execute("SELECT COUNT(*) FROM v_overdue_open_leads").fetchone()[0]


def test_analysis_queries_run(conn):
    sql = (Path(__file__).resolve().parent.parent / "sql" / "03_analysis_queries.sql").read_text()
    for statement in filter(str.strip, sql.split(";")):
        if any(line.strip() and not line.strip().startswith("--") for line in statement.splitlines()):
            conn.execute(statement).fetchall()
