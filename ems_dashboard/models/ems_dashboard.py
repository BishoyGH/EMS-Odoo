from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

KIND_GROUPS = {
    'register': 'ems_base.group_ems_user', 'payments': 'ems_base.group_ems_user',
    'proposals': 'ems_base.group_ems_user', 'portfolio': 'ems_base.group_ems_user',
    'resource': 'ems_base.group_ems_user',
}

# Projects that are still running: not in a folded stage (Done / Cancelled in the exe).
ACTIVE_PROJECTS = ['|', ('stage_id', '=', False), ('stage_id.fold', '=', False)]


class EmsDashboard(models.AbstractModel):
    """Data provider for the EMS OWL dashboards. Each kind returns tiles and bar charts."""
    _name = 'ems.dashboard'
    _description = 'EMS Dashboard Data'

    # ------------------------------------------------------------------ helpers
    @api.model
    def _act(self, name, model, domain=None, views='list,form', context=None):
        return {
            'type': 'ir.actions.act_window', 'name': name, 'res_model': model,
            'views': [[False, v] for v in views.split(',')], 'domain': domain or [],
            'context': context or {},
        }

    @api.model
    def _tile(self, label, value, fmt='int', sub=False, tone='primary', action=False):
        return {'label': label, 'value': value, 'fmt': fmt, 'sub': sub, 'tone': tone, 'action': action}

    @api.model
    def _bars(self, title, items, fmt='money'):
        top = max([abs(i['value']) for i in items] or [1]) or 1
        for item in items:
            item['pct'] = abs(item['value']) / top * 100.0
        return {'title': title, 'fmt': fmt, 'items': items}

    @api.model
    def get_dashboard(self, kind):
        group = KIND_GROUPS.get(kind)
        if not group:
            raise AccessError(_('Unknown dashboard.'))
        if not (self.env.is_superuser() or self.env.user.has_group(group)):
            raise AccessError(_('You are not allowed to open this dashboard.'))
        titles = {
            'register': _('Register overview'), 'payments': _('Payments'), 'proposals': _('CRM funnel and proposals'),
            'portfolio': _('Portfolio'), 'resource': _('Resources'),
        }
        data = getattr(self, '_dash_%s' % kind)()
        currency = self.env.company.currency_id
        data.update({
            'kind': kind, 'title': titles[kind],
            'currency': {'symbol': currency.symbol, 'name': currency.name, 'position': currency.position,
                         'decimals': 0},
            'updated': fields.Datetime.to_string(fields.Datetime.now()),
        })
        return data

    @api.model
    def _sum(self, model, domain, field):
        groups = self.env[model].sudo()._read_group(domain, [], ['%s:sum' % field])
        return (groups[0][0] or 0.0) if groups else 0.0

    # ------------------------------------------------------------------ register overview
    @api.model
    def _dash_register(self):
        env = self.env
        today = fields.Date.context_today(self)
        Project = env['project.project']
        PO = env['purchase.order']
        active = ACTIVE_PROJECTS
        projects = Project.sudo().search(active)
        confirmed = PO.sudo().search([('state', 'in', ('purchase', 'done'))])
        open_commit = sum(confirmed.mapped('amount_untaxed'))
        alerts = projects.filtered(lambda p: p.ems_sub_budget and p.ems_committed > 0.9 * p.ems_sub_budget)
        bills = env['account.move'].sudo().search([('move_type', '=', 'in_invoice'), ('state', '=', 'posted'),
                                                    ('payment_state', 'in', ('not_paid', 'partial'))])
        follow = PO.sudo().search([('ems_follow_up_date', '!=', False), ('ems_follow_up_date', '<=', today),
                                    ('state', 'in', ('draft', 'sent', 'purchase'))])
        tiles = [
            self._tile(_('Active projects'), len(projects), 'int', _('Contract value %s') % '{:,.0f}'.format(
                sum(projects.mapped('ems_total_value'))), 'primary',
                       self._act(_('Active projects'), 'project.project', active)),
            self._tile(_('Contract value'), sum(projects.mapped('ems_total_value')), 'money',
                       _('incl. approved variations, ex VAT'), 'primary'),
            self._tile(_('POs / LOAs awaiting signature'), PO.sudo().search_count([('state', 'in', ('draft', 'sent'))]),
                       'int', _('drafts and issued LOAs'), 'warning',
                       self._act(_('POs awaiting signature'), 'purchase.order', [('state', 'in', ('draft', 'sent'))])),
            self._tile(_('Confirmed POs'), len(confirmed), 'int', _('value %s') % '{:,.0f}'.format(open_commit),
                       'success', self._act(_('Confirmed POs'), 'purchase.order', [('state', 'in', ('purchase', 'done'))])),
            self._tile(_('Committed to sub-consultants'), open_commit, 'money', _('confirmed PO value, ex VAT'), 'primary'),
            self._tile(_('Vendor bills to pay'), len(bills), 'int', _('outstanding %s') % '{:,.0f}'.format(
                sum(bills.mapped('amount_residual'))), 'warning',
                       self._act(_('Vendor bills to pay'), 'account.move', [('id', 'in', bills.ids)])),
            self._tile(_('Sub-budget alerts'), len(alerts), 'int', _('above 90% of the sub-consultant budget'),
                       'danger' if alerts else 'muted', self._act(_('Sub-budget alerts'), 'project.project',
                                                                  [('id', 'in', alerts.ids)])),
            self._tile(_('PO follow-ups due'), len(follow), 'int', _('on or before today'),
                       'danger' if follow else 'muted', self._act(_('PO follow-ups due'), 'purchase.order',
                                                                  [('id', 'in', follow.ids)])),
        ]
        stage_groups = Project.sudo()._read_group(active, ['stage_id'], ['__count', 'ems_total_value:sum'])
        top_clients = Project.sudo()._read_group(active, ['partner_id'], ['ems_total_value:sum'],
                                                 order='ems_total_value:sum desc', limit=8)
        return {
            'sections': [{'title': _('At a glance'), 'tiles': tiles}],
            'charts': [
                self._bars(_('Contract value by project stage'), [
                    {'label': s.name or _('No stage'), 'value': v} for s, c, v in stage_groups]),
                self._bars(_('Top clients by contract value'), [
                    {'label': p.name or _('Unknown'), 'value': v} for p, v in top_clients]),
            ],
        }

    # ------------------------------------------------------------------ payments
    @api.model
    def _dash_payments(self):
        today = fields.Date.context_today(self)
        Move = self.env['account.move'].sudo()
        base = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted')]
        year_start = today.replace(month=1, day=1)
        invoiced = self._sum('account.move', base + [('invoice_date', '>=', year_start)], 'amount_untaxed')
        open_dom = base + [('payment_state', 'in', ('not_paid', 'partial'))]
        outstanding = self._sum('account.move', open_dom, 'amount_residual')
        overdue_dom = open_dom + [('invoice_date_due', '<', today)]
        overdue = Move.search(overdue_dom)
        to_invoice = self.env['ems.fee.stage'].sudo().search([('progress', '>=', 100.0)]).filtered(lambda s: s.state == 'todo')
        in_progress = self.env['ems.fee.stage'].sudo().search([('progress', '<', 100.0)]).filtered(lambda s: s.state == 'todo')
        due_follow = Move.search(open_dom + [('ems_next_follow_up', '!=', False), ('ems_next_follow_up', '<=', today)])
        month_start = today.replace(day=1)
        collected = self._sum('account.payment', [('payment_type', '=', 'inbound'), ('state', 'in', ('paid', 'in_process')),
                                                  ('date', '>=', month_start)], 'amount')
        tiles = [
            self._tile(_('Invoiced this year'), invoiced, 'money', _('ex VAT'), 'primary',
                       self._act(_('Invoices this year'), 'account.move', base + [('invoice_date', '>=', year_start)])),
            self._tile(_('Outstanding'), outstanding, 'money', _('incl. VAT, unpaid'), 'warning',
                       self._act(_('Outstanding invoices'), 'account.move', open_dom)),
            self._tile(_('Overdue invoices'), len(overdue), 'int', _('%s overdue') % '{:,.0f}'.format(
                sum(overdue.mapped('amount_residual'))), 'danger' if overdue else 'success',
                       self._act(_('Overdue invoices'), 'account.move', overdue_dom)),
            self._tile(_('Collected this month'), collected, 'money', _('customer receipts'), 'success'),
            self._tile(_('Completed, not invoiced'), len(to_invoice), 'int', _('fee stages at 100% progress'),
                       'primary' if to_invoice else 'muted', self._act(_('Completed, not invoiced'), 'ems.fee.stage',
                                                                       [('id', 'in', to_invoice.ids)])),
            self._tile(_('Stages in progress'), len(in_progress), 'int', _('fee stages not yet complete'), 'muted',
                       self._act(_('Stages in progress'), 'ems.fee.stage', [('id', 'in', in_progress.ids)])),
            self._tile(_('Follow-ups due'), len(due_follow), 'int', _('next follow-up on or before today'),
                       'danger' if due_follow else 'muted', self._act(_('Follow-ups due'), 'account.move',
                                                                      [('id', 'in', due_follow.ids)])),
        ]
        buckets = [('Current', None, 0), ('1-30', 1, 30), ('31-60', 31, 60), ('61-90', 61, 90), ('90+', 91, None)]
        open_moves = Move.search(open_dom)
        aging = []
        for label, low, high in buckets:
            moves = open_moves.filtered(
                lambda m: (low is None and m.ems_days_overdue == 0) or (
                    low is not None and m.ems_days_overdue >= low and (high is None or m.ems_days_overdue <= high)))
            aging.append({'label': label, 'value': sum(moves.mapped('amount_residual'))})
        by_partner = {}
        for move in overdue:
            by_partner[move.partner_id] = by_partner.get(move.partner_id, 0.0) + move.amount_residual
        top = sorted(by_partner.items(), key=lambda kv: -kv[1])[:6]
        return {
            'sections': [{'title': _('Collections'), 'tiles': tiles}],
            'charts': [
                self._bars(_('Outstanding by age (days overdue)'), aging),
                self._bars(_('Top overdue customers'), [{'label': p.name, 'value': v} for p, v in top]),
            ],
        }

    # ------------------------------------------------------------------ CRM funnel
    @api.model
    def _dash_proposals(self):
        today = fields.Date.context_today(self)
        Lead = self.env['crm.lead'].sudo()
        opp = [('type', '=', 'opportunity')]
        open_dom = opp + [('stage_id.is_won', '=', False), ('active', '=', True)]
        leads = Lead.search(open_dom)
        pipeline = sum(leads.mapped('expected_revenue'))
        weighted = sum(l.expected_revenue * l.probability / 100.0 for l in leads)
        year_start = today.replace(month=1, day=1)
        won = Lead.search(opp + [('stage_id.is_won', '=', True), ('date_closed', '>=', year_start)])
        lost = Lead.with_context(active_test=False).search_count(opp + [('active', '=', False), ('probability', '=', 0),
                                                                         ('date_closed', '>=', year_start)])
        win_rate = len(won) / (len(won) + lost) * 100.0 if (len(won) + lost) else 0.0
        ages = [(today - fields.Datetime.to_datetime(l.create_date).date()).days for l in leads]
        overdue = Lead.search(open_dom + [('ems_overdue', '=', True)])
        tiles = [
            self._tile(_('Open proposals'), len(leads), 'int', _('pipeline %s') % '{:,.0f}'.format(pipeline), 'primary',
                       self._act(_('Open proposals'), 'crm.lead', open_dom)),
            self._tile(_('Weighted pipeline'), weighted, 'money', _('value x probability'), 'primary'),
            self._tile(_('Won this year'), len(won), 'int', _('awarded %s') % '{:,.0f}'.format(
                sum(won.mapped('ems_awarded_value'))), 'success',
                       self._act(_('Won this year'), 'crm.lead', [('id', 'in', won.ids)])),
            self._tile(_('Win rate'), win_rate, 'pct', _('won vs lost this year'), 'success' if win_rate >= 30 else 'warning'),
            self._tile(_('Average proposal age'), sum(ages) / len(ages) if ages else 0, 'days', _('days since created'), 'muted'),
            self._tile(_('Follow-ups overdue'), len(overdue), 'int', _('proposals to chase'),
                       'danger' if overdue else 'muted', self._act(_('Follow-ups overdue'), 'crm.lead', [('id', 'in', overdue.ids)])),
        ]
        groups = Lead._read_group(open_dom, ['stage_id'], ['__count', 'expected_revenue:sum'])
        return {
            'sections': [{'title': _('Pipeline'), 'tiles': tiles}],
            'charts': [
                self._bars(_('Pipeline value by stage'), [{'label': s.name, 'value': v} for s, c, v in groups]),
                self._bars(_('Proposals by stage'), [{'label': s.name, 'value': c} for s, c, v in groups], fmt='int'),
            ],
        }

    # ------------------------------------------------------------------ portfolio
    @api.model
    def _dash_portfolio(self):
        today = fields.Date.context_today(self)
        Project = self.env['project.project'].sudo()
        active = ACTIVE_PROJECTS
        projects = Project.search(active)
        unscheduled = projects.filtered(lambda p: not p.date_start and not p.date)
        late = projects.filtered(lambda p: p.date and p.date < today)
        overdue_pay = self.env['account.move'].sudo().search([
            ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
            ('payment_state', 'in', ('not_paid', 'partial')), ('invoice_date_due', '<', today)])
        tiles = [
            self._tile(_('Active projects'), len(projects), 'int', False, 'primary', self._act(_('Active projects'), 'project.project', active)),
            self._tile(_('Contract value'), sum(projects.mapped('ems_total_value')), 'money', _('incl. variations, ex VAT'), 'primary'),
            self._tile(_('Unscheduled'), len(unscheduled), 'int', _('no start or end date'), 'warning' if unscheduled else 'muted',
                       self._act(_('Unscheduled projects'), 'project.project', [('id', 'in', unscheduled.ids)])),
            self._tile(_('Past their end date'), len(late), 'int', _('still active'), 'danger' if late else 'muted',
                       self._act(_('Past their end date'), 'project.project', [('id', 'in', late.ids)])),
            self._tile(_('Not yet invoiced'), sum(projects.mapped('ems_uninvoiced')), 'money', _('contract less invoiced'), 'muted'),
            self._tile(_('Payments overdue'), len(overdue_pay), 'int', _('%s outstanding') % '{:,.0f}'.format(
                sum(overdue_pay.mapped('amount_residual'))), 'danger' if overdue_pay else 'success',
                       self._act(_('Overdue invoices'), 'account.move', [('id', 'in', overdue_pay.ids)])),
        ]
        by_stage = Project._read_group(active, ['stage_id'], ['ems_total_value:sum'])
        by_service = Project._read_group(active, ['ems_service'], ['ems_total_value:sum'], order='ems_total_value:sum desc', limit=8)
        return {
            'sections': [{'title': _('Portfolio'), 'tiles': tiles}],
            'charts': [
                self._bars(_('Contract value by stage'), [{'label': s.name or _('No stage'), 'value': v} for s, v in by_stage]),
                self._bars(_('Contract value by service'), [{'label': sv or _('Unspecified'), 'value': v} for sv, v in by_service]),
            ],
        }

    # ------------------------------------------------------------------ resources
    @api.model
    def _dash_resource(self):
        today = fields.Date.context_today(self)
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        employees = self.env['hr.employee'].sudo().search([('ems_plannable', '=', True)])
        booked = {e: e.ems_booked_pct for e in employees}
        over = [e for e, pct in booked.items() if pct > 100.0 + 1e-6]
        free = [e for e, pct in booked.items() if pct < 50.0]
        allocs = self.env['ems.allocation'].sudo().search([('date_from', '<=', week_end), ('date_to', '>=', week_start)])
        planned = sum(a.hours_per_day * a._ems_count_days(max(a.date_from, week_start), min(a.date_to, week_end)) for a in allocs)
        tiles = [
            self._tile(_('People planned'), len(employees), 'int', False, 'primary', self._act(_('People'), 'hr.employee', [('id', 'in', employees.ids)], 'kanban,list,form')),
            self._tile(_('Over-booked today'), len(over), 'int', _('above 100% of capacity'), 'danger' if over else 'success',
                       self._act(_('Over-booked'), 'hr.employee', [('id', 'in', [e.id for e in over])], 'kanban,list,form')),
            self._tile(_('Under 50% booked'), len(free), 'int', _('available capacity today'), 'muted'),
            self._tile(_('Planned this week'), planned, 'hours', _('allocations, hours'), 'primary',
                       self._act(_('Allocations'), 'ems.allocation', [('id', 'in', allocs.ids)])),
            self._tile(_('Tentative allocations'), self.env['ems.allocation'].sudo().search_count([('tentative', '=', True)]), 'int',
                       _('to confirm'), 'muted'),
        ]
        top = sorted(booked.items(), key=lambda kv: -kv[1])[:12]
        return {
            'sections': [{'title': _('Capacity this week'), 'tiles': tiles}],
            'charts': [self._bars(_('Booked today (% of capacity)'),
                                  [{'label': e.name, 'value': pct, 'over': pct > 100.0} for e, pct in top], fmt='pct')],
        }
