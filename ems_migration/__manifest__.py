{
    'name': 'EMS Data Migration',
    'version': '1.0.0',
    'category': 'Services/EMS',
    'summary': 'Import the EMS_PO_Register .dat backup and report data issues',
    'depends': ['ems_proposals', 'ems_register', 'ems_payments', 'ems_services', 'ems_planning', 'ems_people'],
    'data': [
        'views/ems_data_issue_views.xml',
        'views/ems_migration_run_views.xml',
        'views/menus.xml',
    ],
    'author': 'EMS',
    'post_init_hook': 'post_init',
    'license': 'LGPL-3',
    'application': False,
}
