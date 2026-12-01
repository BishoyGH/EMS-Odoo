import base64
import io
from datetime import timedelta

import xlsxwriter

from odoo import fields, models


class EmsWeeklyPlanWizard(models.TransientModel):
    _name = 'ems.weekly.plan.wizard'
    _description = 'Weekly Plan'

    week_start = fields.Date(
        'Week Starting', required=True,
        default=lambda s: fields.Date.context_today(s) - timedelta(days=fields.Date.context_today(s).weekday()))

    file = fields.Binary(readonly=True)
    filename = fields.Char(readonly=True)

    def action_export_xlsx(self):
        """Action plan board as Excel: project, employee, task and one column per day (hours)."""
        self.ensure_one()
        start = self.week_start
        days = [start + timedelta(days=i) for i in range(7)]
        allocs = self.env['ems.allocation'].search(
            [('date_from', '<=', days[-1]), ('date_to', '>=', start)], order='project_id, employee_id, date_from')
        buf = io.BytesIO()
        wb = xlsxwriter.Workbook(buf, {'in_memory': True})
        ws = wb.add_worksheet('Action Plan')
        head = wb.add_format({'bold': True, 'bg_color': '#1F3864', 'font_color': 'white', 'border': 1})
        cell = wb.add_format({'align': 'center', 'bg_color': '#DCE6F7'})
        for col, title in enumerate(['Project', 'Employee', 'Task / sub-task / milestone']
                                    + [d.strftime('%a %d-%b') for d in days]):
            ws.write(0, col, title, head)
        for row, alloc in enumerate(allocs, 1):
            ws.write(row, 0, '%s %s' % (alloc.project_id.ems_code or '', alloc.project_id.name))
            ws.write(row, 1, alloc.employee_id.name)
            ws.write(row, 2, alloc.task_id.name or alloc.name)
            for i, d in enumerate(days):
                if alloc.date_from <= d <= alloc.date_to and alloc.employee_id._ems_working_days(d, d):
                    ws.write_number(row, 3 + i, alloc.hours_per_day, cell)
        ws.set_column(0, 1, 28)
        ws.set_column(2, 2, 34)
        ws.set_column(3, 9, 11)
        ws.freeze_panes(1, 3)
        wb.close()
        self.write({'file': base64.b64encode(buf.getvalue()).decode(),
                    'filename': 'EMS_Action_Plan_%s.xlsx' % start})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'target': 'new'}

    def action_print(self):
        self.ensure_one()
        return self.env.ref('ems_planning.action_report_weekly_plan').report_action(self)
