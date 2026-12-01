# What the client actually wants (read from the exe)

## Sources used

The only trusted sources are the client's own program and material that came out of it:

- `EMS_PO_Register_Setup_2.6.1.exe` and `EMS_PO_Register_backup_20261123_0911.dat` (inside `18.4_INTELLITI - ODOO.rar`). The `.dat` is a SQLite file (schema version 2) with 22 application tables and the register data: 163 partners, 114 projects, 377 proposals with 540 revisions, 633 fee stages, 301 client invoices, 1 purchase order, 22 employees, 4 grades, 14 roles, 10 service catalogue items and about 1,370 history entries. The table definitions are the clearest statement of the data model.
- Nine screenshots of the EMS Resource Planner (dashboard, projects, resources, load and overload, portfolio Gantt, action plan).
- The Intelleti proposal PDF, only for the client's stated wish to keep the planning features.

The client's Excel files (proposal tracker, pilot workbook, functional specification) are not used. Records of the real company in the `.dat` are not copied into the repo; demo data is fictional.

## The corrected interpretation

EMS is a Dubai engineering consultancy. The exe is a register, not a project-accounting system.

1. **Proposals.** Every bid is a proposal numbered `P` + year + running number (`P26467`), in category 3rd Party or Design, with client, end client, scope, discipline (STR, GEO, STR&GEO, VE), location and location code. Each fee change is a numbered revision `R0, R1, R2...` with date and amount. Stages are RFP received, submitted, won, completed, lost, regret, cancelled and on hold. A lost bid keeps the competitor and the competitor fee. Follow-ups are a last and a next follow-up with method and client response. A won proposal is linked to its project.
2. **Projects.** A project has a code `yy-nnnn` whose number keeps counting across years (`24-1007`, `25-1011`, `26-1104`), a client, an end client, a consultant, an authority and its reference, an account manager, a contract value, a delivery budget, a sub-consultant budget and a variation value (which can be negative). Stages are To Do, In Progress, On Hold, Done and Cancelled.
3. **Fee stages.** A stage belongs to a phase heading, its name is what the payment is for ("Upon submission of the concept design"), and its percentage applies to the value of the phase, not to the whole contract. For example 50% + 25% + 25% of a 104,149 concept phase. A stage has a progress percentage. The stage names are the payment triggers; there is no separate "trigger evidence" gate.
4. **Client invoices.** Invoices are tracked per project and stage with amount, VAT, payment, and a follow-up block (last follow-up, method, notes, client response, next follow-up). 246 of the 301 are paid. They drive the payment dashboard, the overdue alerts and the customer statement.
5. **Purchase orders and Letters of Appointment.** A PO for a sub-consultant carries the LOA: reference and revision, signatory, start, duration or fixed date, payment milestones (name, percent, amount and a free-text "due on"), advance and retention, governing law, forum, liability cap, insurance, delay damages, notice and cure periods, restriction months, EMS representative, special conditions and the 24 standard clauses of the exe. Confirming checks the sub-consultant budget of the project.
6. **Services and milestones.** A project has services with a cost code (project code + sub-code, for example `26-1104-STR`), fee, budget hours and manager. A milestone belongs to a service and can point at the fee stage that is invoiced when it is reached.
7. **People and planning.** Employees have a grade (A, B, C, D), capacity hours per week, a "plannable" flag and cost rates held in a protected vault. Allocations are person + project (+ service, milestone) + dates + hours per day, optionally tentative. Leave and public holidays reduce capacity. The weekly action plan prints per person.
8. **HR.** Offer letters (draft, sent, accepted...), onboarding checklists and role/job descriptions.
9. **Documents.** Files are attached to partners, projects, proposals, POs, employees and invoices with a category (contract, proposal, trade licence, insurance, bank letter, generated, other).
10. **History.** Each record has a chatter-style history of changes.

## What was removed, and why

These came from the client's Excel files or the functional specification built from them. None of them exists in the exe or its data.

| Removed | Why |
|---|---|
| Module `ems_finance` as a whole | It implemented "Phase 2" of the specification: award baseline through a sales order, WBS template P0-P7, variation approval with signed evidence, weekly timesheets with cost snapshot and locking, profit snapshots (EAC, forecast margin), AR aging model, bid/no-bid approval, NTP and mobilisation flags, project closure approval. The exe has none of these tables or screens. |
| Approval matrix and audit trail (`ems.approval.rule`, `ems.audit.log`) in `ems_base` | Specification only. Odoo's own chatter tracking replaces the exe's history. |
| "Office overhead" PO flag | Invented by the specification. In the exe a PO simply may have no project. |
| Excel import templates wizard | The workbook templates (resource plan, timesheets, milestones, vendors) belong to the pilot workbook. Odoo's native import covers the need. |
| Fee-stage "trigger evidence" and "eligible to invoice" gate | The stage name already is the payment trigger in the exe. |
| Fee-stage "% of contract / fixed" basis | The exe's basis is an amount (the phase value) that the percentage applies to. The old logic computed every stage from the whole contract value. |
| Proposal "Plot No.", category "Supervision" and "Other", stage "Negotiation", lost reason "Fee too high" | Not in the exe; categories in the data are only 3rd Party and Design. |
| Pilot demo data (SOL Properties, Sheikh Zayed Road Tower, 245k proposal versus 125k award, 120% engagement, tracker rates, project codes like `SZR-SOL`) | From the pilot workbook and tracker. Replaced by fictional data in the exe's shape. |
| The custom OWL dashboards (`ems_dashboard`) and the duplicate project, customer, vendor, employee and leave menus | Native apps and their graph and pivot views already cover them. |
| Claim that the backup holds only charge-out rates | The rates live in an encrypted vault; they are not in the backup at all. |

## Fixed because it contradicted the exe

- Fee stage amount: percentage times the phase value (basis), falling back to the contract value only when the basis is empty. The migration used to guess a "percent or fixed" mode and lost the real basis of 356 of the 633 stages.
- Migration check "fee stages add up to 100%": it compared the sum of percentages per project, which is wrong when each phase has its own basis. It now compares the sum of stage amounts with the contract value.
- Proposal revisions: the exe stores integers 0, 1, 2. The import turned 0 into `R00` and kept 1, 2 as bare numbers. Revisions are now `R0, R1, R2` everywhere, as in the exe's file names.
- PO payment milestones: the import dropped the amount, the order and the "due on" text. They are imported now.
- RFP received date moved into `ems_proposals` (it used to live in the removed module, so the import would fail).
- Project code sequence starts at 1001 and never resets by year, as in the exe.
- LOA terms: the five generic clauses (one said payment depends on "milestone evidence") are replaced by the exe's 24 standard clauses, and the LOA defaults (governing law, forum, insurance, liability cap, notice 14, cure 14, restriction 12, review 10 days) are seeded as in the exe settings.
- Documents are native Odoo attachments with a category instead of a parallel `ems.document` model.
- `ems_services` now depends on `ems_payments`, so a milestone can be tied to its fee stage; the milestones-from-fee-stages wizard moved there.

## Open questions (the exe does not settle them)

1. **PO and LOA numbers (decided).** The data uses `36726-1104_PO_0001_R0` and `36726-1104_LOA_0001_R0`. The leading `367` appears only on the single PO in the data and nothing else explains it, so it is dropped and the LOA number is now `<project code>_LOA_<running no. in the project>_R<revision>` (for example `26-1104_LOA_0001_R0`). The PO keeps the native Odoo number. Confirm with EMS if the `367` prefix matters.
2. **Resource Planner screens (decided, built).** Teams (`ems.team`: lead and members, shown on the roster and as a planner filter), the load heat map (daily, weekly or monthly, percent of capacity, grey for weekends, leave and holidays, free and overbooked counts per period, team filter), and the weekly action plan (already there) are in. Stage, task, sub-task and predecessors are the native Project task features (sub-tasks and task dependencies); an allocation can point at a native task. The portfolio Gantt is the native Enterprise project/task Gantt, so there is no custom Gantt. Priority and business line are the native task priority and project tags.
3. **Cost-rate formula.** The roster screen says rate = monthly package x overhead / (hours per week x 4.2) and charge-out = rate x (1 + margin), with overhead and margin per position in Settings. Is overhead a percentage or a multiplier, and is margin per grade or per position?
4. **Proposal numbering (decided from the data).** Two independent counters, one per category, never reset yearly: `P` + 2-digit year + running number (3rd party P26466 is no. 466, design P26213 is no. 213). The import continues each counter after the highest imported number and ignores the stray 11111 in the data.
5. **PO without a project.** The exe allows it. Is that always an office purchase, or can a project be added later?
6. **Invoicing rule.** The exe links an invoice to a stage and tracks progress, but nothing in the data shows a rule that blocks invoicing. Is there one?
7. **Proposal "completed".** The exe has both "won" and "completed". Odoo CRM has one won stage, so both import as Won. Does "completed" need its own stage?
8. **Legacy invoices.** The 301 invoices are all posted and 246 are paid. They are imported as posted invoices with payments. The accountant has to confirm that, or choose an opening balance instead.
9. **Duration unit on LOA.** The exe has "calendar days" and "weeks"; Odoo has days, weeks and months.

3b. **Cost rate (decided from the Resource Planner screen).** Enter the monthly package or the hourly rate, the other follows: `rate = package x overhead / (hours per week x 4.2)`. Overhead factor and margin are set per position (job), charge-out = cost rate x (1 + margin). With neither a package nor a rate the position rate applies, then the grade rate. Capacity 0 on a person means the company default (system parameter `ems.default_hours_week`, 40).
