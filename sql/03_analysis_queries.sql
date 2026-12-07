-- Handy queries to run against crm.db (e.g. in DB Browser for SQLite or the sqlite3 shell).

-- 1. Conversion by source, best first
SELECT source, total_leads, won_leads, conversion_pct
FROM v_conversion_by_source
ORDER BY conversion_pct DESC;

-- 2. Each salesperson's overdue call list, most overdue first
SELECT owner_name, company_name, contact_name, current_stage, next_contact_date, days_overdue
FROM v_overdue_open_leads
ORDER BY owner_name, days_overdue DESC;

-- 3. Funnel: how many leads ever reached each stage
SELECT s.stage_order, s.stage_name, COUNT(DISTINCT h.lead_id) AS leads_reached
FROM sales_stages s
LEFT JOIN lead_stage_history h ON h.stage_id = s.stage_id
GROUP BY s.stage_id
ORDER BY s.stage_order;

-- 4. Full trail of one lead: stage changes and follow-ups in date order
SELECT 'stage' AS event, h.entered_at AS on_date, s.stage_name AS detail
FROM lead_stage_history h JOIN sales_stages s ON s.stage_id = h.stage_id
WHERE h.lead_id = 1
UNION ALL
SELECT 'follow-up', f.contact_date, f.channel || ': ' || f.outcome
FROM follow_ups f
WHERE f.lead_id = 1
ORDER BY on_date, event DESC;

-- 5. Salesperson scorecard
SELECT owner_name,
       COUNT(*)                                        AS leads,
       SUM(is_won)                                     AS won,
       ROUND(100.0 * SUM(is_won) / COUNT(*), 1)        AS win_pct,
       ROUND(AVG(CASE WHEN is_won = 1 THEN days_to_close END), 1) AS avg_days_to_win
FROM v_lead_journey
GROUP BY owner_rep_id
ORDER BY win_pct DESC;
