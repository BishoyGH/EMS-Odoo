{
    'name': 'EMS Dashboards',
    'version': '20.0.1.0.0',
    'category': 'Services/EMS',
    'summary': 'Register overview, payments, proposals funnel, portfolio and resource dashboards',
    'depends': ['ems_proposals', 'ems_register', 'ems_payments', 'ems_planning'],
    'data': [
        'security/ir.access.csv',
        'views/dashboard_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'ems_dashboard/static/src/**/*',
        ],
    },
    'author': 'EMS',
    'license': 'LGPL-3',
    'application': False,
}
