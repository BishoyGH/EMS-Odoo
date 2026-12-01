def get_config(env, key, default=''):
    """System parameter as text. Odoo 20 has ir.config_parameter.get_str, Odoo 19 has get_param."""
    icp = env['ir.config_parameter'].sudo()
    getter = getattr(icp, 'get_str', None) or icp.get_param
    return getter(key) or default
