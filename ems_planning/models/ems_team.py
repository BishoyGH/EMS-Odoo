from odoo import fields, models


class EmsTeam(models.Model):
    _name = 'ems.team'
    _description = 'EMS Team'
    _order = 'name'

    name = fields.Char(required=True)
    lead_id = fields.Many2one('hr.employee', string='Lead')
    member_ids = fields.Many2many('hr.employee', 'ems_team_employee_rel', 'team_id', 'employee_id', string='Members')
    size = fields.Integer(compute='_compute_size')
    notes = fields.Text()
    active = fields.Boolean(default=True)

    def _compute_size(self):
        for team in self:
            team.size = len(team.member_ids)
