from odoo import api, fields, models
from odoo.addons.ems_base.tools.config import get_config


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    ems_code = fields.Char('EMS Code', copy=False)
    ems_grade_id = fields.Many2one('ems.grade', string='Grade')
    ems_employment_type = fields.Selection([
        ('full', 'Full time'), ('part', 'Part time'),
        ('contract', 'Contractor'), ('freelance', 'Freelancer'),
    ], string='Employment Type', default='full')
    ems_hours_week = fields.Float('Capacity (h/week)', default=0.0,
                                  help='0 = use the company default (system parameter ems.default_hours_week, 40).')
    ems_plannable = fields.Boolean('Plannable', default=True,
                                   help='Shown in the planner and utilisation reports.')
    ems_date_start = fields.Date('Joined')
    ems_date_end = fields.Date('Left')
    ems_package = fields.Monetary('Monthly Package', currency_field='ems_currency_id',
                                  groups='ems_base.group_ems_rates',
                                  help='Enter the monthly package or the hourly rate; the other follows: '
                                       'rate = package x overhead / (hours per week x 4.2). '
                                       'Both empty = the position rate.')
    ems_currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    ems_cost_rate = fields.Float('Cost Rate / h', groups='ems_base.group_ems_rates',
                                 help='Hourly cost. Leave empty to derive it from the package, the position or the grade.')
    ems_charge_rate = fields.Float('Charge-out Rate / h', compute='_compute_ems_charge_rate',
                                   groups='ems_base.group_ems_rates',
                                   help='Cost rate x (1 + margin of the position).')
    ems_bank = fields.Char('Bank', groups='ems_base.group_ems_rates')
    ems_iban = fields.Char('IBAN', groups='ems_base.group_ems_rates')
    ems_mol = fields.Char('MOL Person Code', groups='ems_base.group_ems_rates')
    ems_notes = fields.Text('EMS Notes')

    def _ems_capacity_week(self):
        """Weekly capacity in hours; 0 on the employee means the company default."""
        self.ensure_one()
        default = float(get_config(self.env, 'ems.default_hours_week') or 40.0)
        return self.ems_hours_week or default

    def _ems_cost_per_hour(self):
        """Internal cost rate: explicit rate, else package x overhead / (h/week x 4.2), else the
        position rate, else the grade rate. Needs the rates group (the lookup itself is sudo)."""
        self.ensure_one()
        emp = self.sudo()
        if emp.ems_cost_rate:
            return emp.ems_cost_rate
        job = emp.job_id
        if emp.ems_package:
            hours = emp._ems_capacity_week() * 4.2
            return emp.ems_package * (job.ems_overhead or 1.0) / hours if hours else 0.0
        return job.ems_position_rate or emp.ems_grade_id.cost_rate or 0.0

    @api.depends('ems_cost_rate', 'ems_package', 'ems_hours_week', 'job_id.ems_overhead',
                 'job_id.ems_margin_pct', 'job_id.ems_position_rate', 'ems_grade_id.cost_rate')
    def _compute_ems_charge_rate(self):
        for emp in self:
            emp.ems_charge_rate = emp._ems_cost_per_hour() * (1.0 + emp.sudo().job_id.ems_margin_pct / 100.0)

    @api.onchange('ems_package', 'ems_hours_week', 'job_id')
    def _onchange_ems_package(self):
        for emp in self:
            if emp.ems_package:
                hours = emp._ems_capacity_week() * 4.2
                emp.ems_cost_rate = emp.ems_package * (emp.job_id.ems_overhead or 1.0) / hours if hours else 0.0

    @api.onchange('ems_cost_rate')
    def _onchange_ems_cost_rate(self):
        for emp in self:
            if emp.ems_cost_rate and not emp.ems_package:
                continue
            if emp.ems_cost_rate:
                hours = emp._ems_capacity_week() * 4.2
                emp.ems_package = emp.ems_cost_rate * hours / (emp.job_id.ems_overhead or 1.0)

    ems_document_ids = fields.One2many(
        'ir.attachment', 'res_id', string='Documents', domain=[('res_model', '=', 'hr.employee')])
