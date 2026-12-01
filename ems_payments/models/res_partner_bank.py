from odoo import models


class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    def _ems_account_number(self):
        """The account number field is acc_number on Odoo 19 and account_number on Odoo 20."""
        self.ensure_one()
        return (self.acc_number if 'acc_number' in self._fields else self.account_number) or ''
