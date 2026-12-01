# EMS Odoo ERP (Odoo 19 and 20, Community and Enterprise)

Odoo 19 and 20 addons (Community or Enterprise) that rebuild the EMS desktop programs in native Odoo. The only source of truth for what the client wants is the client's own exe, `EMS_PO_Register` (installer 2.6.1) and its `.dat` backup, plus the screenshots of the EMS Resource Planner.

The addons extend native Odoo apps (CRM, Project, Purchase, Accounting, Employees, Time Off, Attachments) and only add a model where Odoo has none that fits.

## Modules

EMS menus sit inside the native apps (CRM, Purchase, Accounting, Project, Employees); there are no separate EMS apps or custom dashboards. Reporting uses native graph and pivot views.

| Module | Native app it extends | What it adds (from the exe) |
|---|---|---|
| `ems_base` | Contacts, Project, Attachments | EMS security groups, partner roles (end client, consultant, licence, payment days), project register fields (code `yy-nnnn`, contract value, delivery budget, sub-consultant budget, variations), document categories on native attachments, shared letterhead |
| `ems_proposals` | CRM | Proposal register: `Pyynnn` numbers, categories 3rd Party / Design, `R0, R1...` revisions with the fee of each, follow-ups, lost/competitor data, create or link the project |
| `ems_register` | Purchase | Purchase orders with Letter of Appointment: LOA number, payment milestones with a due-on text, conditions and standard clauses, sub-consultant budget check on confirm, PO and LOA PDFs, tracking log |
| `ems_payments` | Accounting | Fee stages (phase, percent of the phase value, progress), client invoices linked to a stage, follow-ups, overdue activities, customer statement PDF |
| `ems_services` | Project | Services with cost codes (`project code-sub code`), milestones linked to a fee stage, milestones-from-fee-stages wizard, service catalogue |
| `ems_people` | Employees, Time Off | Grades and rates, employee extensions, offer letters (PDF), onboarding tasks, roles |
| `ems_planning` | Employees, Project | Allocations, planner grid, weekly action plan PDF, utilisation, planned cost |
| `ems_migration` | | Re-runnable import of the exe `.dat` backup and a data-issues report |
| `ems_erp` | | Meta module that installs all of the above and holds the integration tests |

## Screenshots

`screenshots/odoo20_community/` has every EMS screen (51 images, tabs included) on Community 20 with the exe-based demo data. `screenshots/odoo19_enterprise/` has the earlier main-flow set on Enterprise 19.

## Tested versions

Installed with demo data and the full test suite (including the planner drag-and-drop browser tour) on:
Odoo Community 19.0 and Community 20.0 (GitHub branches), and Enterprise 19.0+e (the uploaded package). The modules depend only on Community apps (base, mail, contacts, project, account, crm, purchase, hr, hr_holidays, product), so Enterprise adds nothing required. The native Gantt and task dependencies mentioned above are Enterprise features and are optional.

## Install

Requires Odoo 20.0 (Python 3.12+, PostgreSQL 16+).

```bash
odoo-bin --addons-path=/path/to/odoo/addons,/path/to/ems-odoo -d ems -i ems_erp --stop-after-init
# with demo data and tests:
odoo-bin --addons-path=... -d ems_test -i ems_erp --with-demo --test-enable --test-tags /ems_erp --stop-after-init
```

An earlier version of this repository also had an `ems_finance` module (award baseline, WBS P0-P7, variation approval, timesheets, profit snapshots, approval matrix, audit trail). It came from the client's Excel files, not from the exe, and was removed. Use a fresh database, or uninstall `ems_finance` before upgrading an existing one.

## Security

Groups (in `ems_base`, under the "EMS" privilege): **User**, **Manager**, **Rates Manager** and **Administrator**. Internal cost rates, bank and MOL fields use `groups="ems_base.group_ems_rates"` on the field. This replaces the exe's password-protected rates vault.

## Demo data

Fictional data shaped like the exe register: clients, end clients and a consultant; projects with `yy-nnnn` codes; proposals with `R0/R1` revisions; fee stages with a phase and a basis; client invoices (some overdue) linked to stages; services, milestones and allocations; lettered grades A-D. There is no data from any client workbook.

## Migrating the exe `.dat`

Open EMS Data Migration, choose the backup file and run. The import is idempotent (external ids `__import__.ems_<table>_<id>`), rows that fail become data issues instead of aborting, and a report lists suspect data (projects without proposals, won with zero award, duplicate proposals, fee stages that do not add up to the contract, RFP after submission). The encrypted rates vault in the exe is never read: cost rates are entered in Odoo by the Rates Manager. Never commit the `.dat` (it is git-ignored).

## Printouts

PO, LOA, offer letter, customer statement and weekly action plan share one EMS letterhead (`ems_base.ems_report_page`) laid out after the exe printouts. Salary lines on the offer letter only print for the Rates Manager group.

## Custom pages

- **Projects Workspace** (Project > EMS Planning): the exe's combined Projects screen: project list, KPI tiles, stage/task/sub-task/milestone tree with predecessors, planned deployment and resource assignment.
- **Dashboard** (Project > EMS Planning): KPI tiles, weekly load vs capacity, load by person today, projects by status and the "Attention needed" list (overdue, unscheduled, no resources).
- **Planner**: daily, weekly or monthly load heat map with a team filter.
- **Allocations** can be entered in hours per day or % of time. **Weekly Plan** prints a PDF or exports the action plan to Excel.

## Known gaps against the exe and screenshots

The Resource Planner screens are covered by the dashboard, workspace, planner and weekly plan. The portfolio Gantt is the native Enterprise Gantt; the dashboard attention list carries a 1 to 5 risk score. Still to confirm with EMS: the meaning of the `367` prefix in the legacy PO file name, and how to treat the 30 stray unpaid legacy invoices.
