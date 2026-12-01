from odoo import fields, models

DOCUMENT_CATEGORIES = [
    ('contract', 'Contract / PO / LOA'),
    ('proposal', 'Proposal'),
    ('rfp', 'RFP / Tender'),
    ('licence', 'Trade licence'),
    ('insurance', 'Insurance certificate'),
    ('bank', 'Bank letter'),
    ('drawing', 'Drawings / Models'),
    ('report', 'Report / Certificate'),
    ('correspondence', 'Correspondence'),
    ('invoice', 'Invoice / Receipt'),
    ('generated', 'Generated document'),
    ('other', 'Other'),
]


class IrAttachment(models.Model):
    """Native attachments get the exe's document category, so the Documents tabs are plain Odoo attachments."""
    _inherit = 'ir.attachment'

    ems_category = fields.Selection(DOCUMENT_CATEGORIES, string='Category', default='other', index=True)
