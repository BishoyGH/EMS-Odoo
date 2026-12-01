from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestEmsFlow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.client = cls.env['res.partner'].create({'name': 'Test Client', 'customer_rank': 1})
        cls.vendor = cls.env['res.partner'].create({'name': 'Test Vendor', 'supplier_rank': 1})
        cls.project = cls.env['project.project'].create({
            'name': 'Test Project', 'partner_id': cls.client.id,
            'ems_contract_value': 100000, 'ems_sub_budget': 10000,
        })

    def test_project_code_and_total(self):
        self.assertTrue(self.project.ems_code)
        self.project.ems_variation_value = 5000
        self.assertEqual(self.project.ems_total_value, 105000)

    def test_proposal_numbers_run_per_category(self):
        Lead = self.env['crm.lead']
        a = Lead.create({'name': 'A', 'type': 'opportunity', 'ems_category': '3p'})
        b = Lead.create({'name': 'B', 'type': 'opportunity', 'ems_category': 'design'})
        c = Lead.create({'name': 'C', 'type': 'opportunity', 'ems_category': '3p'})
        self.assertEqual(int(c.ems_number[-3:]), int(a.ems_number[-3:]) + 1)
        self.assertTrue(a.ems_number.startswith('P') and b.ems_number.startswith('P'))
        self.assertNotEqual(a.ems_number[-3:], b.ems_number[-3:])

    def test_cost_rate_from_package_and_team_filter(self):
        job = self.env['hr.job'].create({'name': 'Engineer', 'ems_overhead': 1.5, 'ems_margin_pct': 20})
        emp = self.env['hr.employee'].create({'name': 'Rate Test', 'job_id': job.id, 'ems_hours_week': 40,
                                              'ems_package': 16800})
        # 16800 x 1.5 / (40 x 4.2) = 150 per hour, charge-out = 150 x 1.2
        self.assertAlmostEqual(emp._ems_cost_per_hour(), 150.0)
        self.assertAlmostEqual(emp.sudo().ems_charge_rate, 180.0)
        emp.ems_hours_week = 0
        self.assertEqual(emp._ems_capacity_week(), 40.0)
        team = self.env['ems.team'].create({'name': 'T', 'member_ids': [(6, 0, emp.ids)]})
        data = self.env['ems.allocation'].get_planner_data(False, 7, team.id, 'day')
        self.assertEqual([r['id'] for r in data['rows']], emp.ids)
        self.assertEqual(len(data['weeks']), 7)

    def test_dashboard_percent_mode_and_action_plan_export(self):
        data = self.env['ems.planning.dashboard'].get_data()
        self.assertIn('attention', data)
        self.assertEqual(len(data['weeks']), 12)
        emp = self.env['hr.employee'].create({'name': 'Pct Test', 'ems_hours_week': 40})
        proj = self.env['project.project'].create({'name': 'Pct Project'})
        alloc = self.env['ems.allocation'].create({
            'name': 'X', 'employee_id': emp.id, 'project_id': proj.id,
            'date_from': '2099-01-05', 'date_to': '2099-01-09', 'hours_per_day': 8})
        self.assertEqual(alloc.engagement_pct, 100.0)
        alloc.engagement_pct = 50
        self.assertEqual(alloc.hours_per_day, 4.0)
        ws = self.env['ems.planning.dashboard'].get_project_workspace(proj.id)
        self.assertEqual(ws['tiles']['bookings'], 1)
        self.assertTrue(1 <= ws['risk'] <= 5)
        self.assertTrue(self.env['ems.planning.dashboard'].get_projects())
        wiz = self.env['ems.weekly.plan.wizard'].create({'week_start': '2099-01-05'})
        wiz.action_export_xlsx()
        self.assertTrue(wiz.file)

    def test_proposal_revisions_and_project(self):
        lead = self.env['crm.lead'].create({'name': 'Bid', 'type': 'opportunity', 'partner_id': self.client.id})
        self.assertTrue(lead.ems_number)
        self.env['ems.lead.revision'].create({'lead_id': lead.id, 'revision': 'R0', 'amount': 245000})
        self.env['ems.lead.revision'].create({'lead_id': lead.id, 'revision': 'R1', 'amount': 125000,
                                              'date': '2099-01-01'})
        self.assertEqual(lead.ems_first_fee, 245000)
        self.assertEqual(lead.ems_last_fee, 125000)
        self.assertEqual(lead.expected_revenue, 125000)
        wiz = self.env['ems.create.project.wizard'].with_context(default_lead_id=lead.id).create({})
        wiz.action_confirm()
        self.assertTrue(lead.ems_project_id)
        self.assertEqual(lead.ems_project_id.ems_proposal_id, lead)

    def test_po_sub_budget_check_and_loa(self):
        prod = self.env.ref('ems_register.product_subconsultancy').product_variant_id
        po = self.env['purchase.order'].create({
            'partner_id': self.vendor.id, 'ems_project_id': self.project.id,
            'order_line': [(0, 0, {'name': 'Review', 'product_qty': 1, 'price_unit': 20000, 'product_id': prod.id})],
        })
        po.action_issue_loa()
        self.assertTrue(po.ems_loa_ref)
        self.assertEqual(po.state, 'sent')
        with self.assertRaises(UserError):
            po.button_confirm()
        po.order_line.price_unit = 8000
        po.button_confirm()
        self.assertEqual(self.project.ems_committed, 8000)
        self.assertEqual(self.project.ems_sub_balance, 2000)

    def test_fee_stage_amount_uses_phase_basis(self):
        """Percentages apply to the phase value (basis); basis 0 means the whole contract."""
        contract = self.env['ems.fee.stage'].create({
            'project_id': self.project.id, 'name': 'M1', 'percent': 25})
        self.assertEqual(contract.amount, 25000)
        phase = self.env['ems.fee.stage'].create({
            'project_id': self.project.id, 'phase': 'Concept stage', 'basis': 40000,
            'name': 'Upon submission of the concept design', 'percent': 50})
        self.assertEqual(phase.amount, 20000)
        phase.basis = 60000
        self.assertEqual(phase.amount, 30000)

    def test_fee_stage_invoice(self):
        stage = self.env['ems.fee.stage'].create({
            'project_id': self.project.id, 'name': 'M1', 'percent': 25})
        stage.action_invoice_stage()
        self.assertEqual(stage.state, 'invoiced')
        self.assertEqual(stage.invoice_ids.ems_project_id, self.project)
        self.assertEqual(stage.invoice_ids.amount_untaxed, 25000)
        with self.assertRaises(UserError):
            stage.action_invoice_stage()

    def test_milestone_from_fee_stage(self):
        stage = self.env['ems.fee.stage'].create({
            'project_id': self.project.id, 'name': 'Upon IFC issue', 'percent': 50})
        wizard = self.env['ems.milestones.from.fees'].create({
            'project_id': self.project.id, 'stage_ids': [(6, 0, stage.ids)]})
        wizard.action_confirm()
        milestone = self.env['project.milestone'].search([('ems_fee_stage_id', '=', stage.id)])
        self.assertEqual(milestone.name, 'Upon IFC issue')
        wizard.action_confirm()
        self.assertEqual(self.env['project.milestone'].search_count([('ems_fee_stage_id', '=', stage.id)]), 1)

    def test_allocation_hours_cost_and_rates_group(self):
        grade = self.env['ems.grade'].create({'code': 'T1', 'name': 'T', 'cost_rate': 100})
        emp = self.env['hr.employee'].create({'name': 'Emp', 'ems_grade_id': grade.id})
        alloc = self.env['ems.allocation'].create({
            'name': 'Work', 'employee_id': emp.id, 'project_id': self.project.id,
            'date_from': '2025-09-15', 'date_to': '2025-09-19', 'hours_per_day': 4})
        self.assertEqual(alloc.days, 5)
        self.assertEqual(alloc.hours, 20)
        self.assertEqual(alloc.cost, 2000)
        self.assertFalse(alloc.overbooked)
        self.env['ems.allocation'].create({
            'name': 'Extra', 'employee_id': emp.id, 'project_id': self.project.id,
            'date_from': '2025-09-15', 'date_to': '2025-09-15', 'hours_per_day': 6})
        alloc.invalidate_recordset()
        self.assertTrue(alloc.overbooked)

    def test_offer_to_employee(self):
        offer = self.env['ems.offer'].create({'candidate': 'New Hire', 'salary_basic': 10000})
        self.assertNotEqual(offer.name, 'New')
        offer.action_accept()
        offer.action_create_employee()
        self.assertEqual(offer.employee_id.name, 'New Hire')
