from . import models
from . import wizard
from . import report


def post_init(env):
    from odoo.addons.ems_base.tools.access import load_access
    load_access(env, 'ems_planning')
