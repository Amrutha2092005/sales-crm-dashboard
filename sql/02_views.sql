-- Reporting views. Power BI imports v_lead_journey and v_overdue_open_leads.

-- Current stage of each lead = the most recent stage it entered.
CREATE VIEW v_lead_current_stage AS
SELECT lead_id, stage_id, entered_at
FROM (
    SELECT h.lead_id, h.stage_id, h.entered_at,
           ROW_NUMBER() OVER (
               PARTITION BY h.lead_id
               ORDER BY h.entered_at DESC, s.stage_order DESC
           ) AS rn
    FROM lead_stage_history h
    JOIN sales_stages s ON s.stage_id = h.stage_id
)
WHERE rn = 1;

-- Most recent follow-up of each lead (it holds the next planned contact).
CREATE VIEW v_latest_follow_up AS
SELECT lead_id, follow_up_id, contact_date, next_contact_date
FROM (
    SELECT f.*,
           ROW_NUMBER() OVER (
               PARTITION BY f.lead_id
               ORDER BY f.contact_date DESC, f.follow_up_id DESC
           ) AS rn
    FROM follow_ups f
)
WHERE rn = 1;

-- One row per lead, from first contact to closure.
CREATE VIEW v_lead_journey AS
SELECT
    l.lead_id,
    l.company_name,
    l.contact_name,
    l.source,
    l.owner_rep_id,
    r.rep_name                                   AS owner_name,
    l.first_contact_date,
    st.stage_name                                AS current_stage,
    st.stage_order                               AS current_stage_order,
    st.is_closed,
    st.is_won,
    CASE WHEN st.is_closed = 1 THEN cs.entered_at END                     AS closed_date,
    CASE WHEN st.is_closed = 1
         THEN CAST(julianday(cs.entered_at) - julianday(l.first_contact_date) AS INTEGER)
    END                                                                    AS days_to_close,
    (SELECT COUNT(*) FROM follow_ups f WHERE f.lead_id = l.lead_id)       AS follow_up_count,
    lf.contact_date                                                        AS last_contact_date,
    CASE WHEN st.is_closed = 0 THEN lf.next_contact_date END              AS next_contact_date
FROM leads l
JOIN sales_reps r            ON r.rep_id = l.owner_rep_id
JOIN v_lead_current_stage cs ON cs.lead_id = l.lead_id
JOIN sales_stages st         ON st.stage_id = cs.stage_id
LEFT JOIN v_latest_follow_up lf ON lf.lead_id = l.lead_id;

-- Conversion by source = distinct won leads / all distinct leads.
-- The follow_ups join deliberately creates one row per follow-up; COUNT(DISTINCT ...)
-- keeps a lead with many follow-ups from being counted more than once.
CREATE VIEW v_conversion_by_source AS
SELECT
    l.source,
    COUNT(DISTINCT l.lead_id)                                         AS total_leads,
    COUNT(DISTINCT CASE WHEN st.is_won = 1 THEN l.lead_id END)        AS won_leads,
    COUNT(f.follow_up_id)                                             AS follow_ups_logged,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN st.is_won = 1 THEN l.lead_id END)
                / COUNT(DISTINCT l.lead_id), 1)                       AS conversion_pct
FROM leads l
JOIN v_lead_current_stage cs ON cs.lead_id = l.lead_id
JOIN sales_stages st         ON st.stage_id = cs.stage_id
LEFT JOIN follow_ups f       ON f.lead_id = l.lead_id
GROUP BY l.source;

-- Open leads whose next planned contact is before the report date.
CREATE VIEW v_overdue_open_leads AS
SELECT
    j.owner_rep_id,
    j.owner_name,
    j.lead_id,
    j.company_name,
    j.contact_name,
    j.current_stage,
    j.last_contact_date,
    j.next_contact_date,
    CAST(julianday(rs.as_of_date) - julianday(j.next_contact_date) AS INTEGER) AS days_overdue
FROM v_lead_journey j
CROSS JOIN report_settings rs
WHERE j.is_closed = 0
  AND j.next_contact_date IS NOT NULL
  AND j.next_contact_date < rs.as_of_date;

CREATE VIEW v_overdue_by_owner AS
SELECT owner_rep_id, owner_name,
       COUNT(*)          AS overdue_leads,
       MAX(days_overdue) AS most_days_overdue
FROM v_overdue_open_leads
GROUP BY owner_rep_id, owner_name;
