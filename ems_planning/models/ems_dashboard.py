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
                                  'reason': reason, 'level': level,
                                  'risk': self._ems_project_risk(proj, Alloc.browse(), today)
                                  if proj.id not in booked_projects else 2})
        attention.sort(key=lambda a: (a['level'] != 'critical', -a['risk'], a['code']))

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

    @api.model
    def get_projects(self):
        """Left-hand project list of the workspace."""
        rows = []
        for proj in self.sudo().env['project.project'].search([], order='ems_code, id'):
            rows.append({'id': proj.id, 'code': proj.ems_code or '', 'name': proj.name,
                         'stage': proj.stage_id.name or '',
                         'start': fields.Date.to_string(proj.date_start) if proj.date_start else '',
                         'end': fields.Date.to_string(proj.date) if proj.date else ''})
        return rows

    @api.model
    def get_project_workspace(self, project_id):
        """Everything the combined Projects screen shows for one project."""
        can_see_cost = self.env.user.has_group('ems_base.group_ems_rates')
        env = self.sudo().env
        proj = env['project.project'].browse(int(project_id)).exists()
        if not proj:
            return {}
        today = fields.Date.context_today(self)
        allocs = env['ems.allocation'].search([('project_id', '=', proj.id)], order='employee_id, date_from')
        tasks = env['project.task'].search([('project_id', '=', proj.id)], order='sequence, id')
        Task = env['project.task']
        has_dep = 'depend_on_ids' in Task._fields
        task_rows = []
        for task in tasks:
            depth, parent = 0, task.parent_id
            while parent and depth < 6:
                depth, parent = depth + 1, parent.parent_id
            task_rows.append({
                'id': task.id, 'name': task.name, 'depth': depth, 'stage': task.stage_id.name or '',
                'kind': 'Sub-task' if task.parent_id else 'Task',
                'start': fields.Date.to_string(task.planned_date_begin.date()) if 'planned_date_begin' in Task._fields and task.planned_date_begin else '',
                'end': fields.Date.to_string(task.date_deadline.date()) if task.date_deadline else '',
                'hours': task.allocated_hours,
                'owner': ', '.join(task.user_ids.mapped('name')),
                'predecessor': ', '.join(task.depend_on_ids.mapped('name')) if has_dep else '',
            })
        milestones = [{'name': m.name, 'deadline': fields.Date.to_string(m.deadline) if m.deadline else '',
                       'reached': m.is_reached} for m in proj.milestone_ids]
        resources = {}
        for alloc in allocs:
            res = resources.setdefault(alloc.employee_id.id, {
                'name': alloc.employee_id.name, 'position': alloc.employee_id.job_title or '',
                'hours': 0.0, 'cost': 0.0, 'from': alloc.date_from, 'to': alloc.date_to})
            res['hours'] += alloc.hours
            res['cost'] += alloc.cost if can_see_cost else 0.0
            res['from'] = min(res['from'], alloc.date_from)
            res['to'] = max(res['to'], alloc.date_to)
        deployment = []
        for res in resources.values():
            deployment.append({'name': res['name'], 'position': res['position'], 'hours': round(res['hours'], 1),
                               'cost': round(res['cost']) if can_see_cost else None,
                               'from': fields.Date.to_string(res['from']), 'to': fields.Date.to_string(res['to'])})
        assignments = [{
            'id': a.id, 'resource': a.employee_id.name, 'role': a.employee_id.job_title or '',
            'scope': a.task_id.name or a.milestone_id.name or a.service_id.name or a.name,
            'pct': round(a.engagement_pct), 'from': fields.Date.to_string(a.date_from),
            'to': fields.Date.to_string(a.date_to), 'days': a.days, 'hours': round(a.hours, 1),
            'cost': round(a.cost) if can_see_cost else None, 'tentative': a.tentative,
            'overbooked': a.overbooked} for a in allocs]
        total_hours = sum(allocs.mapped('hours'))
        duration = (proj.date - proj.date_start).days + 1 if proj.date and proj.date_start else 0
        weeks = total_hours / 40.0
        return {
            'id': proj.id, 'code': proj.ems_code or '', 'name': proj.name,
            'client': proj.partner_id.name or '', 'stage': proj.stage_id.name or '',
            'manager': proj.user_id.name or '', 'location': proj.ems_location or '',
            'start': fields.Date.to_string(proj.date_start) if proj.date_start else '',
            'end': fields.Date.to_string(proj.date) if proj.date else '',
            'contract': proj.ems_contract_value if 'ems_contract_value' in proj._fields else 0.0,
            'tiles': {'duration': duration, 'tasks': len(tasks), 'milestones': len(milestones),
                      'resources': len(resources), 'bookings': len(allocs),
                      'hours': round(total_hours), 'man_weeks': round(weeks, 1),
                      'cost': round(sum(allocs.mapped('cost'))) if can_see_cost else None,
                      'overbooked': sum(1 for a in allocs if a.overbooked)},
            'sheet': [
                ('Project No', proj.ems_code or ''), ('Project Name', proj.name),
                ('Client', proj.partner_id.name or ''), ('End Client', proj.ems_end_client_id.name or ''),
                ('Consultant', proj.ems_consultant_id.name or ''), ('Service', proj.ems_service or ''), ('Location', proj.ems_location or ''),
                ('Project Type', proj.ems_project_type or ''), ('Lead Business Line', proj.ems_business_line or ''),
                ('Priority', dict(proj._fields['priority'].selection).get(proj.priority, '') if 'priority' in proj._fields else ''),
                ('Status', proj.stage_id.name or ''), ('Project Manager', proj.user_id.name or ''),
                ('Account Manager', proj.ems_account_manager_id.name or ''),
                ('Start', fields.Date.to_string(proj.date_start) if proj.date_start else ''),
                ('End', fields.Date.to_string(proj.date) if proj.date else ''),
                ('Contract Value', proj.ems_contract_value or ''),
            ],
            'tasks': task_rows, 'milestones': milestones, 'deployment': deployment, 'assignments': assignments,
            'risk': self._ems_project_risk(proj, allocs, today),
        }

    @api.model
    def _ems_project_risk(self, proj, allocs, today):
        """Risk 1 (low) to 5 (high), like the exe's portfolio: overdue, unscheduled, unstaffed, overbooked."""
        risk = 1
        if not proj.date_start and not proj.date:
            risk += 1
        if not allocs:
            risk += 1
        if proj.date and proj.date < today:
            risk += 2
        if any(a.overbooked for a in allocs):
            risk += 1
        return min(risk, 5)
