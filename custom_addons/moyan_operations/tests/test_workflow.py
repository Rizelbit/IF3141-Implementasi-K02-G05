from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestMoyanWorkflow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {}
        for role in ['cashier', 'production', 'checker', 'warehouse', 'manager', 'finance', 'reviewer']:
            cls.users[role] = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'Moyan Test ' + role, 'login': 'moyan_test_' + role,
                'groups_id': [(6, 0, [cls.env.ref('moyan_operations.group_' + role).id])]})
        cls.product = cls.env['product.product'].create({'name': 'Moyan test coffee', 'list_price': 25})
        cls.order = cls.env['moyan.order'].create({'name': 'TEST-001', 'pager': '07', 'amount_tendered': 25,
            'line_ids': [(0, 0, {'product_id': cls.product.id, 'quantity': 1, 'price': 25, 'station': 'bar'})]})

    def test_cashier_checker_production_flow(self):
        order = self.order.with_user(self.users['cashier'])
        self.assertNotIn('LUNAS SIMULASI', order.receipt)
        with self.assertRaises(AccessError):
            order.write({'state': 'paid'})
        order.action_failed()
        self.assertNotIn('LUNAS SIMULASI', order.receipt)
        order.action_pay()
        self.assertIn('LUNAS SIMULASI', order.receipt)
        checker = order.with_user(self.users['checker'])
        with self.assertRaises(UserError):
            checker.action_ready()
        with self.assertRaises(AccessError):
            order.action_ready()
        line = order.line_ids.with_user(self.users['production'])
        line.action_start()
        line.action_done()
        checker.action_ready()
        checker.action_deliver()
        self.assertEqual(order.state, 'delivered')
        with self.assertRaises(UserError):
            order.write({'pager': '99'})

    def test_pr_approval_budget_and_single_po(self):
        vendor = self.env['res.partner'].create({'name': 'Moyan Test Vendor'})
        pr = self.env['moyan.pr'].with_user(self.users['warehouse']).create({
            'name': 'TEST-PR', 'product_id': self.product.id, 'quantity': 10,
            'vendor_id': vendor.id, 'unit_price': 20})
        pr.action_submit()
        with self.assertRaises(AccessError):
            pr.action_manager()
        pr.with_user(self.users['manager']).action_manager()
        finance = pr.with_user(self.users['finance'])
        with self.assertRaises(UserError):
            finance.action_po()
        finance.budget = 200
        finance.action_po()
        self.assertEqual(pr.po_id.origin, 'TEST-PR')
        with self.assertRaises(UserError):
            finance.action_po()

    def test_read_only_reviewer_and_import_validation(self):
        with self.assertRaises(AccessError):
            self.order.with_user(self.users['reviewer']).write({'pager': '88'})
        batch = self.env['moyan.import'].with_user(self.users['warehouse']).create({
            'name': 'Moyan import', 'payload': 'bad row'})
        batch.action_validate()
        self.assertEqual(batch.state, 'invalid')
        batch.payload = 'Synthetic;5'
        batch.action_validate()
        batch.action_apply()
        self.assertEqual(batch.state, 'done')
