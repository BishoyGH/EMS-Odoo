from odoo import api, fields, models, _
from odoo.exceptions import UserError


class EmsFeeStage(models.Model):
    _name = 'ems.fee.stage'
    _description = 'Project Fee Stage'
    _inherit = ['mail.thread']
    _order = 'project_id, sequence, id'

    project_id = fields.Many2one('project.project', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    phase = fields.Char(help='Heading the stage belongs to, for example "Concept stage" or "Detail design".')
    name = fields.Char('Stage', required=True,
                       help='What the payment is for, for example "Upon submission of the schematic design".')
    percent = fields.Float('%', help='Share of the basis that this stage pays.')
    currency_id = fields.Many2one(related='project_id.ems_currency_id', store=True)
    basis = fields.Monetary(
        'Basis', help='Amount the percentage applies to, usually the value of the phase. '
                      'Leave 0 to apply the percentage to the whole project contract value.')
    amount = fields.Monetary('Amount (ex VAT)', compute='_compute_amount', store=True, readonly=False)
    progress = fields.Float('Progress %', help='Share of the stage that has been completed.')
    invoice_ids = fields.One2many('account.move', 'ems_fee_stage_id', string='Invoices')
    invoiced_amount = fields.Monetary(compute='_compute_invoiced', store=False)
    state = fields.Selection([('todo', 'To Invoice'), ('invoiced', 'Invoiced')],
                             compute='_compute_invoiced', string='Status')

    @api.depends('basis', 'percent', 'project_id.ems_contract_value')
    def _compute_amount(self):
        for rec in self:
            base = rec.basis or rec.project_id.ems_contract_value
            rec.amount = base * rec.percent / 100.0

    @api.depends('invoice_ids.state', 'invoice_ids.amount_untaxed')
    def _compute_invoiced(self):
        for rec in self:
            live = rec.invoice_ids.filtered(lambda m: m.state != 'cancel')
            rec.invoiced_amount = sum(live.mapped('amount_untaxed'))
            rec.state = 'invoiced' if live else 'todo'

    def action_invoice_stage(self):
        self.ensure_one()
        if self.state == 'invoiced':
            raise UserError(_('This stage already has an invoice.'))
        project = self.project_id
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': project.partner_id.id,
            'ems_project_id': project.id,
            'ems_fee_stage_id': self.id,
            'invoice_line_ids': [(0, 0, {
                'name': '%s - %s' % (project.display_name, self.name),
                'quantity': 1,
                'price_unit': self.amount,
            })],
        })
        return {
            'type': 'ir.actions.act_window', 'res_model': 'account.move',
            'res_id': invoice.id, 'view_mode': 'form',
        }
