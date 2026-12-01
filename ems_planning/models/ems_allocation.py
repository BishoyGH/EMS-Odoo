from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class EmsAllocation(models.Model):
    _name = 'ems.allocation'
    _description = 'Resource Allocation'
    _inherit = ['mail.thread']
    _order = 'date_from desc, employee_id'

    name = fields.Char('Action / Task', required=True)
    employee_id = fields.Many2one('hr.employee', required=True, index=True, tracking=True,
                                  domain=[('ems_plannable', '=', True)])
    project_id = fields.Many2one('project.project', required=True, index=True)
    service_id = fields.Many2one('ems.project.service', domain="[('project_id', '=', project_id)]")
    milestone_id = fields.Many2one('project.milestone', domain="[('project_id', '=', project_id)]")
    task_id = fields.Many2one('project.task', string='Task / Sub-task', domain="[('project_id', '=', project_id)]",
                              help='Native project task (sub-tasks and predecessors are managed on the task).')
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True, default=fields.Date.context_today)
    hours_per_day = fields.Float(default=8.0, required=True)
    tentative = fields.Boolean()
    days = fields.Integer('Working Days', compute='_compute_hours', store=True)
    hours = fields.Float('Planned Hours', compute='_compute_hours', store=True)
    cost = fields.Float('Planned Cost', compute='_compute_cost', store=True,
                        groups='ems_base.group_ems_rates')
    week_start = fields.Date(compute='_compute_week_start', store=True)
    overbooked = fields.Boolean(compute='_compute_overbooked')
    hours_per_week = fields.Float('Hours / Week', compute='_compute_hours_per_week',
                                  inverse='_inverse_hours_per_week', store=True, readonly=False)
    engagement_pct = fields.Float('% of Time', compute='_compute_engagement', inverse='_inverse_engagement',
                                  help='Share of the person\'s daily capacity. Type a percentage or hours per day: the other follows.')

    @api.constrains('date_from', 'date_to', 'hours_per_day')
    def _check_dates(self):
        for rec in self:
            if rec.date_to < rec.date_from:
                raise ValidationError(_('The end date cannot be before the start date.'))
            if rec.hours_per_day < 0 or rec.hours_per_day > 24:
                raise ValidationError(_('Hours per day must be between 0 and 24.'))

    @api.depends('date_from')
    def _compute_week_start(self):
        for rec in self:
            rec.week_start = rec.date_from - timedelta(days=rec.date_from.weekday()) if rec.date_from else False

    @api.depends('date_from', 'date_to', 'hours_per_day', 'employee_id')
    def _compute_hours(self):
        for rec in self:
            days = rec.employee_id._ems_working_days(rec.date_from, rec.date_to) if rec.employee_id else 0
            rec.days = days
            rec.hours = days * rec.hours_per_day

    @api.depends('hours_per_day')
    def _compute_hours_per_week(self):
        for rec in self:
            rec.hours_per_week = rec.hours_per_day * 5.0

    def _inverse_hours_per_week(self):
        for rec in self:
            rec.hours_per_day = rec.hours_per_week / 5.0

    @api.depends('hours_per_day', 'employee_id.ems_hours_week')
    def _compute_engagement(self):
        for rec in self:
            capacity = rec.employee_id._ems_capacity_week() / 5.0
            rec.engagement_pct = rec.hours_per_day / capacity * 100.0 if capacity else 0.0

    def _inverse_engagement(self):
        for rec in self:
            rec.hours_per_day = rec.engagement_pct / 100.0 * rec.employee_id._ems_capacity_week() / 5.0

    @api.depends('hours', 'employee_id.ems_grade_id.cost_rate', 'employee_id.ems_cost_rate')
    def _compute_cost(self):
        for rec in self:
            rec.cost = rec.hours * (rec.employee_id._ems_cost_per_hour() if rec.employee_id else 0.0)

    def _compute_overbooked(self):
        for rec in self:
            if not (rec.employee_id and rec.date_from and rec.date_to and isinstance(rec.id, int)):
                rec.overbooked = False
                continue
            rec.overbooked = rec._ems_overlap_hours_per_day() > rec.employee_id._ems_capacity_week() / 5.0 + 1e-6

    def _ems_overlap_hours_per_day(self):
        """Peak daily load for the employee over this allocation's period (non-tentative counts too)."""
        self.ensure_one()
        others = self.search([
            ('employee_id', '=', self.employee_id.id),
            ('date_from', '<=', self.date_to), ('date_to', '>=', self.date_from)])
        return sum(others.mapped('hours_per_day'))

    @api.onchange('service_id')
    def _onchange_service_id(self):
        if self.service_id and not self.project_id:
            self.project_id = self.service_id.project_id

    def _ems_count_days(self, date_from, date_to):
        """Working days between two dates for this employee: calendar, public holidays and approved leave."""
        self.ensure_one()
        return self.employee_id._ems_working_days(date_from, date_to)

    # ------------------------------------------------------------------ planner grid (drag and drop)
    @api.model
    def get_planner_data(self, date_from=False, count=8, team_id=False, granularity='week'):
        """People x periods load grid (planner and load heat map).

        ``granularity`` is day, week or month. A cell shows the booked hours and the load as a share of
        that person's capacity for the working days in the period, so leave and public holidays are
        already taken out (100% = fully booked, above 100% = overbooked)."""
        today = fields.Date.context_today(self)
        anchor = fields.Date.to_date(date_from) if date_from else today
        granularity = granularity if granularity in ('day', 'week', 'month') else 'week'
        count = max(1, min(int(count or 8), 62 if granularity == 'day' else 26))
        columns = []
        if granularity == 'day':
            start = anchor
            for i in range(count):
                d = start + timedelta(days=i)
                columns.append((d, d, d.strftime('%a'), d.strftime('%d %b')))
        elif granularity == 'week':
            start = anchor - timedelta(days=anchor.weekday())
            for i in range(count):
                d = start + timedelta(weeks=i)
                columns.append((d, d + timedelta(days=6), 'W%s' % d.isocalendar()[1], d.strftime('%d %b')))
        else:
            start = anchor.replace(day=1)
            for i in range(count):
                y, m = divmod(start.month - 1 + i, 12)
                d = start.replace(year=start.year + y, month=m + 1)
                nxt = d.replace(year=d.year + (d.month == 12), month=d.month % 12 + 1)
                columns.append((d, nxt - timedelta(days=1), d.strftime('%b'), d.strftime('%Y')))
        end = columns[-1][1]
        employees = self.env['hr.employee'].search([('ems_plannable', '=', True)], order='name')
        if team_id:
            employees = employees.filtered(lambda e: int(team_id) in e.ems_team_ids.ids)
        allocs = self.search([('date_from', '<=', end), ('date_to', '>=', start), ('employee_id', 'in', employees.ids)])
        by_emp = {}
        for alloc in allocs:
            by_emp.setdefault(alloc.employee_id.id, []).append(alloc)
        cols = [{'index': i, 'start': fields.Date.to_string(c[0]), 'end': fields.Date.to_string(c[1]),
                 'label': c[2], 'sub': c[3], 'is_current': c[0] <= today <= c[1]}
                for i, c in enumerate(columns)]
        rows, free_per_col, over_per_col = [], [0] * len(columns), [0] * len(columns)
        for emp in employees:
            capacity = emp._ems_capacity_week()
            work_dates = emp._ems_working_dates(start, end)
            cells, peak, booked_hours = [], 0.0, 0.0
            for i, (c_from, c_to, _l, _s) in enumerate(columns):
                wd = sorted(d for d in work_dates if c_from <= d <= c_to)
                chips, total = [], 0.0
                for alloc in by_emp.get(emp.id, []):
                    if alloc.date_from <= c_to and alloc.date_to >= c_from:
                        days = sum(1 for d in wd if alloc.date_from <= d <= alloc.date_to)
                        hours = days * alloc.hours_per_day
                        total += hours
                        chips.append({
                            'id': alloc.id, 'name': alloc.name, 'project': alloc.project_id.display_name,
                            'code': alloc.project_id.ems_code or alloc.project_id.display_name[:8],
                            'hours': round(hours, 1), 'tentative': alloc.tentative,
                            'color': alloc.project_id.id % 12,
                            'from': fields.Date.to_string(alloc.date_from), 'to': fields.Date.to_string(alloc.date_to),
                        })
                cap = len(wd) * capacity / 5.0
                pct = round(total / cap * 100.0, 0) if cap else (999.0 if total else 0.0)
                cells.append({'index': i, 'chips': chips, 'total': round(total, 1), 'pct': pct,
                              'off': not wd})
                peak = max(peak, pct if wd else 0.0)
                booked_hours += total
                if wd and not total:
                    free_per_col[i] += 1
                if pct > 100:
                    over_per_col[i] += 1
            rows.append({'id': emp.id, 'name': emp.name, 'code': emp.ems_code or '', 'title': emp.job_title or '',
                         'capacity': capacity, 'cells': cells, 'peak': peak, 'hours': round(booked_hours, 1),
                         'teams': ', '.join(emp.ems_team_ids.mapped('name'))})
        teams = [{'id': t.id, 'name': t.name} for t in self.env['ems.team'].search([])]
        return {'weeks': cols, 'rows': rows, 'start': fields.Date.to_string(start), 'teams': teams,
                'granularity': granularity,
                'summary': {'people': len(rows), 'overbooked': sum(1 for r in rows if r['peak'] > 100),
                            'hours': round(sum(r['hours'] for r in rows), 1)},
                'free': free_per_col, 'over': over_per_col}

    @api.model
    def move_allocation(self, alloc_id, employee_id, week_shift=0):
        """Drag and drop: give the allocation to another person and/or shift it by whole weeks."""
        alloc = self.browse(alloc_id)
        vals = {}
        if employee_id and employee_id != alloc.employee_id.id:
            vals['employee_id'] = employee_id
        if week_shift:
            delta = timedelta(weeks=int(week_shift))
            vals.update(date_from=alloc.date_from + delta, date_to=alloc.date_to + delta)
        if vals:
            alloc.write(vals)
        return True
