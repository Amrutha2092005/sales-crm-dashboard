-- Sales CRM schema (SQLite dialect).
-- Every table links back to a lead through lead_id.

PRAGMA foreign_keys = ON;

CREATE TABLE sales_reps (
    rep_id    INTEGER PRIMARY KEY,
    rep_name  TEXT NOT NULL,
    region    TEXT NOT NULL
);

CREATE TABLE sales_stages (
    stage_id     INTEGER PRIMARY KEY,
    stage_name   TEXT NOT NULL UNIQUE,
    stage_order  INTEGER NOT NULL UNIQUE,
    is_closed    INTEGER NOT NULL CHECK (is_closed IN (0, 1)),
    is_won       INTEGER NOT NULL CHECK (is_won IN (0, 1)),
    CHECK (is_won = 0 OR is_closed = 1)          -- a won deal is always closed
);

CREATE TABLE leads (
    lead_id             INTEGER PRIMARY KEY,
    company_name        TEXT NOT NULL,
    contact_name        TEXT NOT NULL,
    source              TEXT NOT NULL CHECK (source IN
                          ('Website', 'Referral', 'LinkedIn', 'Trade Show', 'Cold Call', 'Email Campaign')),
    owner_rep_id        INTEGER NOT NULL REFERENCES sales_reps(rep_id),
    first_contact_date  TEXT NOT NULL                -- YYYY-MM-DD
);
CREATE INDEX idx_leads_owner ON leads(owner_rep_id);
CREATE INDEX idx_leads_source ON leads(source);

-- One row each time a lead enters a stage. The latest row is the current stage.
CREATE TABLE lead_stage_history (
    history_id  INTEGER PRIMARY KEY,
    lead_id     INTEGER NOT NULL REFERENCES leads(lead_id),
    stage_id    INTEGER NOT NULL REFERENCES sales_stages(stage_id),
    entered_at  TEXT NOT NULL,                       -- YYYY-MM-DD
    UNIQUE (lead_id, stage_id)
);
CREATE INDEX idx_stage_history_lead ON lead_stage_history(lead_id, entered_at);

-- Calls, emails and meetings. A lead usually has several.
CREATE TABLE follow_ups (
    follow_up_id       INTEGER PRIMARY KEY,
    lead_id            INTEGER NOT NULL REFERENCES leads(lead_id),
    rep_id             INTEGER NOT NULL REFERENCES sales_reps(rep_id),
    contact_date       TEXT NOT NULL,                -- YYYY-MM-DD
    channel            TEXT NOT NULL CHECK (channel IN ('Call', 'Email', 'Meeting', 'WhatsApp')),
    outcome            TEXT NOT NULL,
    next_contact_date  TEXT                          -- NULL once nothing more is planned
);
CREATE INDEX idx_follow_ups_lead ON follow_ups(lead_id, contact_date);

-- The date reports are measured against ("today" for overdue checks).
CREATE TABLE report_settings (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    as_of_date  TEXT NOT NULL
);
