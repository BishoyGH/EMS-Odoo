"""Load ``security/ir.access.csv`` on Odoo 19 and 20 Enterprise.

Odoo 20 reads ``ir.access.csv`` (columns ``operation``/``domain``); Odoo 19 still
uses ``ir.model.access`` with ``perm_*`` columns. The modules keep one source file
in the 20 format and call ``load_access`` from their ``post_init_hook``.
"""
import csv
import os

from odoo import release
from odoo.tools import file_open
from odoo.tools.convert import convert_file


def load_access(env, module, filename='security/ir.access.csv'):
    path = os.path.join(module, filename)
    if release.version_info[0] >= 20:
        convert_file(env, module, filename, {}, 'init', False)
        return
    with file_open(path) as fp:
        rows = list(csv.DictReader(fp))
    Access = env['ir.model.access']
    for row in rows:
        model = env['ir.model']._get(row['model_id'])
        group = env.ref(row['group_id/id'], raise_if_not_found=False) if row['group_id/id'] else env['res.groups']
        op = row['operation']
        vals = {
            'name': row['name'], 'model_id': model.id, 'group_id': group.id or False,
            'perm_read': 'r' in op, 'perm_write': 'u' in op,
            'perm_create': 'c' in op, 'perm_unlink': 'd' in op,
        }
        xmlid = '%s.%s' % (module, row['id'])
        rec = env.ref(xmlid, raise_if_not_found=False)
        if rec:
            rec.write(vals)
        else:
            rec = Access.create(vals)
            env['ir.model.data'].create({
                'module': module, 'name': row['id'], 'model': 'ir.model.access',
                'res_id': rec.id, 'noupdate': True})
