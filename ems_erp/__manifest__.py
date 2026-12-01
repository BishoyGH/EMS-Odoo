{
    'name': 'EMS ERP',
    'version': '1.0.0',
    'category': 'Services/EMS',
    'summary': 'Installs the full EMS suite: proposals, register, payments, services, planning, people',
    'assets': {'web.assets_tests': ['ems_erp/static/tests/tours/*']},
    'depends': [
        'ems_base', 'ems_proposals', 'ems_register', 'ems_payments',
        'ems_services', 'ems_planning', 'ems_people', 'ems_migration',
    ],
    'data': [],
    'demo': ['demo/exe_sample.xml'],
    'author': 'EMS',
    'license': 'LGPL-3',
    'application': True,
}
