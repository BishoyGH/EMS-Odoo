{
    'name': 'EMS Planning',
    'version': '1.0.0',
    'category': 'Services/Project',
    'summary': 'Resource allocation, weekly plan, utilisation and project cost',
    'depends': ['ems_people', 'ems_services'],
    'data': [
        'views/ems_allocation_views.xml',
        'views/ems_team_views.xml',
        'views/hr_employee_views.xml',
        'wizard/ems_weekly_plan_views.xml',
        'wizard/ems_plan_person_views.xml',
        'report/weekly_plan_report.xml',
        'views/planner_action.xml',
        'views/menus.xml',
    ],
    'demo': ['demo/ems_planning_demo.xml'],
    'assets': {
        'web.assets_backend': [
            'ems_planning/static/src/**/*',
        ],
    },
    'author': 'EMS',
    'post_init_hook': 'post_init',
    'license': 'LGPL-3',
    'application': True,
}
