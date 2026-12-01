from datetime import timedelta

from odoo import api, fields, models


class EmsPlanningDashboard(models.AbstractModel):
    _name = 'ems.planning.dashboard'
    _description = 'EMS Resource Planning Dashboard'

    @api.model
    def get_data(self):
        can_see_cost = self.env.user.has_group('ems_base.group_ems_rates')
        env = self.sudo().env  # read-only aggregates; the cost tile is limited to the rates group below
        today = fields.Date.context_today(self)
        Alloc = env['ems.allocation']
        Project = env['project.project']
        projects = Project.search([('stage_id.fold', '=', False)])
        employees = env['hr.employee'].search([('ems_plannable', '=', True)])

        # ---- today
        allocs_today = Alloc.search([('date_from', '<=', today), ('date_to', '>=', today),
                                     ('employee_id', 'in', employees.ids)])
        by_emp = {}
        for alloc in allocs_today:
            by_emp[alloc.employee_id.id] = by_emp.get(alloc.employee_id.id, 0.0) + alloc.hours_per_day
        leave_ids = set()
        if 'hr.leave' in env:
            leave_ids = set(env['hr.leave'].sudo().search([
                ('employee_id', 'in', employees.ids), ('state', '=', 'validate'),
                ('date_from', '<=', fields.Datetime.now()), ('date_to', '>=', fields.Datetime.now())
            ]).mapped('employee_id').ids)
        people = []
        for emp in employees:
            cap = emp._ems_capacity_week() / 5.0
            hours = by_emp.get(emp.id, 0.0)
            people.append({'id': emp.id, 'name': emp.name, 'hours': hours,
                           'pct': round(hours / cap * 100.0) if cap else 0})
        people.sort(key=lambda p: -p['pct'])
        overbooked = [p for p in people if p['pct'] > 100]
        free = [p for p in people if not p['hours'] and p['id'] not in leave_ids]
        util = round(sum(min(p['pct'], 100) for p in people) / len(people)) if people else 0

        # ---- weekly load next 12 weeks
        weekly = Alloc.get_planner_data(False, 12, False, 'week')
        weeks = []
        for i, col in enumerate(weekly['weeks']):
            booked = 0.0
            for row in weekly['rows']:
                cell = row['cells'][i]
                if not cell['off']:
                    booked += cell['total']
            weeks.append({'label': col['sub'], 'hours': round(booked, 1)})
        total_cap = sum(r['capacity'] for r in weekly['rows']) or 1.0
        for w in weeks:
            w['pct'] = round(w['hours'] / total_cap * 100.0)

        # ---- planned hours and cost on active projects
        active_allocs = Alloc.search([('project_id', 'in', projects.ids)])
        hours = sum(active_allocs.mapped('hours'))
        cost = None
        if can_see_cost:
            cost = sum(active_allocs.mapped('cost'))

        # ---- projects by status and attention list
        status = {}
        for proj in Project.search([]):
            key = proj.stage_id.name or 'No stage'
            entry = status.setdefault(key, {'name': key, 'count': 0, 'hours': 0.0})
            entry['count'] += 1
        for alloc in Alloc.search([]):
            entry = status.get(alloc.project_id.stage_id.name or 'No stage')
            if entry:
                entry['hours'] += alloc.hours
        booked_projects = set(active_allocs.mapped('project_id').ids)
        attention = []
        for proj in projects:
            reason = False
            if proj.date and proj.date < today:
                reason, level = 'Overdue: end date %s has passed' % proj.date, 'critical'
            elif not proj.date_start and not proj.date:
                reason, level = 'Unscheduled: no start/end dates', 'warning'
            elif proj.id not in booked_projects:
                reason, level = 'No resources assigned', 'warning'
            if reason:
                attention.append({'id': proj.id, 'code': proj.ems_code or '', 'name': proj.name,
                                  'reason': reason, 'level': level})
        attention.sort(key=lambda a: (a['level'] != 'critical', a['code']))

        return {
            'company': env.company.name,
            'today': fields.Date.to_string(today),
            'tiles': {
                'active_projects': len(projects),
                'on_hold': Project.search_count([('stage_id.name', '=', 'On Hold')]),
                'critical': sum(1 for a in attention if a['level'] == 'critical'),
                'unscheduled': sum(1 for a in attention if a['reason'].startswith('Unscheduled')),
                'staff': len(employees),
                'teams': env['ems.team'].search_count([]),
                'overbooked': len(overbooked),
                'free': len(free),
                'utilisation': util,
                'on_leave': len(leave_ids),
                'hours': round(hours),
                'cost': round(cost) if cost is not None else None,
                'currency': env.company.currency_id.name,
            },
            'weeks': weeks,
            'people': people[:20],
            'status': sorted(status.values(), key=lambda s: -s['count']),
            'attention': attention[:60],
        }
