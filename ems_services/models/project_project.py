from odoo import api, fields, models, _


class ProjectProject(models.Model):
    _inherit = 'project.project'

    ems_service_ids = fields.One2many('ems.project.service', 'project_id', string='Services')
    ems_service_count = fields.Integer(compute='_compute_ems_service_count')

    @api.depends('ems_service_ids')
    def _compute_ems_service_count(self):
        for project in self:
            project.ems_service_count = len(project.ems_service_ids)

    def action_ems_milestones_from_fees(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Milestones from Fee Stages'),
            'res_model': 'ems.milestones.from.fees', 'view_mode': 'form', 'target': 'new',
            'context': {'default_project_id': self.id},
        }
