from odoo import fields, models


class HrJob(models.Model):
    _inherit = 'hr.job'

    ems_summary = fields.Text('Role Summary')
    ems_responsibilities = fields.Html('Responsibilities')
    ems_qualifications = fields.Html('Qualifications')

    ems_currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    ems_position_rate = fields.Float('Position Rate / h', groups='ems_base.group_ems_rates',
                                     help='Used when a person has neither a package nor a rate.')
    ems_overhead = fields.Float('Overhead Factor', default=1.0, groups='ems_base.group_ems_rates',
                                help='Multiplier applied to the package, for example 1.3 for 30% overhead.')
    ems_margin_pct = fields.Float('Margin %', groups='ems_base.group_ems_rates',
                                  help='Charge-out rate = cost rate x (1 + margin).')
