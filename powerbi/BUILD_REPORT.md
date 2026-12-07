# Building the Power BI report

Power BI Desktop is free and runs on Windows. This takes about 30 to 45 minutes the first time. When you're done, save the file as `powerbi/Sales_CRM_Dashboard.pbix`, export a screenshot of each page into `docs/`, and commit both.

## 1. Get the data

1. Run `python scripts/build_database.py` from the project folder. This refreshes the CSVs in `powerbi/data/` with today as the report date.
2. In Power BI Desktop: **Home > Get data > Text/CSV** and load these files from `powerbi/data/` (one at a time, or use **Get data > Folder** if you prefer):
   `lead_journey.csv`, `follow_ups.csv`, `lead_stage_history.csv`, `sales_stages.csv`, `sales_reps.csv`, `overdue_open_leads.csv`, `report_settings.csv`
3. Click **Transform data** and check the column types in Power Query:
   - All `*_date` and `entered_at` columns: **Date**
   - `lead_id`, `rep_id`, `owner_rep_id`, `stage_id`, `stage_order`, `is_won`, `is_closed`, `days_to_close`, `days_overdue`, `follow_up_count`: **Whole number**
   - Then **Close & Apply**.

## 2. Model the relationships

Open **Model view** and make sure these relationships exist (drag one column onto the other if Power BI didn't create them). All are one-to-many, single direction:

| One side | Many side |
|---|---|
| `sales_reps[rep_id]` | `lead_journey[owner_rep_id]` |
| `sales_reps[rep_id]` | `overdue_open_leads[owner_rep_id]` |
| `lead_journey[lead_id]` | `follow_ups[lead_id]` |
| `lead_journey[lead_id]` | `lead_stage_history[lead_id]` |
| `sales_stages[stage_id]` | `lead_stage_history[stage_id]` |

Delete any relationship Power BI auto-created between `follow_ups[rep_id]` and `sales_reps` if it causes an ambiguity warning.

In **Data view**, select `sales_stages[stage_name]` and set **Column tools > Sort by column > stage_order**, so stages show in pipeline order instead of alphabetically.

## 3. Add the measures

Select the `lead_journey` table, click **New measure**, and paste each measure from `measures.dax` one at a time. Format **Conversion Rate** as a percentage with 1 decimal place.

## 4. Page 1: Pipeline overview

- **Cards** across the top: Total Leads, Won Leads, Conversion Rate, Open Leads, Overdue Open Leads.
- **Clustered bar chart**: Y-axis `lead_journey[source]`, X-axis `Conversion Rate`. Sort by Conversion Rate, descending. Add `Total Leads` to the tooltips.
- **Funnel**: Category `sales_stages[stage_name]`, Values `Leads Reached Stage`. Use the filter pane to exclude "Lost".
- **Slicers**: `sales_reps[rep_name]`, `lead_journey[source]`, and `lead_journey[first_contact_date]` (between).

## 5. Page 2: Follow-up queue

- **Bar chart**: Y-axis `sales_reps[rep_name]`, X-axis `Overdue Open Leads`.
- **Table**: `overdue_open_leads` columns `owner_name`, `company_name`, `contact_name`, `current_stage`, `next_contact_date`, `days_overdue`. Sort by `days_overdue` descending. Add conditional formatting (background colour scale) on `days_overdue`.
- **Slicer**: `sales_reps[rep_name]`, so each salesperson can filter to their own call list.

## 6. Page 3 (optional): Lead trace

- **Slicer**: `lead_journey[company_name]` (single select, with search on).
- **Table**: `lead_stage_history[entered_at]` and `sales_stages[stage_name]`.
- **Table**: `follow_ups[contact_date]`, `channel`, `outcome`, `next_contact_date`.

This shows one opportunity from first contact to closure.

## 7. Save and publish to GitHub

1. **File > Save as** `powerbi/Sales_CRM_Dashboard.pbix`.
2. Take a screenshot of each page (or **File > Export > Export to PDF**) and save them as `docs/pipeline-overview.png` and `docs/follow-up-queue.png`.
3. Add the screenshots to the main README under "Dashboard" and commit:

```bash
git add powerbi/Sales_CRM_Dashboard.pbix docs/
git commit -m "Add Power BI dashboard and screenshots"
git push
```
