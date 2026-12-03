import base64
import csv
import io

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestMoyanWorkflow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.users = {}
        for group in ['cashier','bar','kitchen','verifier','service','warehouse','leader','manager','finance','reviewer','consultant']:
            cls.users[group] = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'Test '+group, 'login': 'moyan_workflow_'+group, 'tz': 'Asia/Jakarta',
                'email': group+'@moyan.example.invalid', 'notification_type': 'inbox',
                'groups_id': [(6, 0, [cls.env.ref('moyan_operations.group_'+group).id])]})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id','=',cls.env.company.id)], limit=1)
        cls.location = cls.warehouse.lot_stock_id
        cls.milk = cls.env['product.product'].create({'name':'Test milk', 'default_code':'TEST-M5-MILK',
            'type':'product', 'moyan_kind':'ingredient', 'uom_id':cls.env.ref('uom.product_uom_kgm').id,
            'uom_po_id':cls.env.ref('uom.product_uom_kgm').id, 'supplier_taxes_id': [(5, 0, 0)]})
        cls.coffee = cls.env['product.product'].create({'name':'Test coffee', 'type':'consu','moyan_kind':'menu',
            'moyan_station':'bar','list_price':25000})
        cls.toast = cls.env['product.product'].create({'name':'Test toast', 'type':'consu','moyan_kind':'menu',
            'moyan_station':'kitchen','list_price':20000})
        for product, qty in [(cls.coffee,.2),(cls.toast,.05)]:
            cls.env['mrp.bom'].create({'product_tmpl_id':product.product_tmpl_id.id, 'product_qty':1,
                'product_uom_id':product.uom_id.id, 'bom_line_ids':[(0,0,{'product_id':cls.milk.id,
                    'product_qty':qty,'product_uom_id':cls.milk.uom_id.id})]})
        cls.set_stock(11)

    @classmethod
    def set_stock(cls, qty):
        count = cls.env['moyan.stock.count'].create({'name':'Test stock count','product_id':cls.milk.id,
            'location_id':cls.location.id,'counted':qty,'reason':'Isolated test setup'})
        count.action_record()
        count.action_apply()

    def order(self, pager='31', method='cash', quantity=2, with_kitchen=False):
        lines=[(0,0,{'product_id':self.coffee.id,'quantity':quantity})]
        if with_kitchen:
            lines.append((0,0,{'product_id':self.toast.id,'quantity':1}))
        return self.env['moyan.order'].with_user(self.users['cashier']).create({'pager':pager,
            'payment_method':method,'amount_tendered':quantity*25000+(20000 if with_kitchen else 0),
            'line_ids':lines})

    def test_cash_exact_and_once_consumption(self):
        order=self.order()
        order.action_pay()
        self.assertEqual(order.payment_status,'confirmed')
        self.assertAlmostEqual(self.milk.qty_available,10.6)
        self.assertAlmostEqual(sum(order.sudo().consumption_ids.mapped('quantity')),.4)
        order.action_pay()
        self.assertEqual(len(order.sudo().consumption_ids),1)
        self.assertEqual(self.env['moyan.payment'].search_count([('order_id','=',order.id)]),1)
        self.assertAlmostEqual(self.milk.qty_available,10.6)
        self.coffee.name='Changed master'
        self.assertIn('Test coffee',order.receipt)
        self.assertEqual(order.action_print_receipt()['report_type'],'qweb-pdf')
        audit=self.env['moyan.audit'].search([('res_id','=',order.id),('model','=','moyan.order'),('name','=','payment_confirmed')],limit=1)
        self.assertEqual(audit.actor_id,self.users['cashier'])

    def test_cash_short_and_excess_rejected(self):
        order=self.order()
        for amount in [49999,50001]:
            order.amount_tendered=amount
            with self.assertRaises(UserError),self.cr.savepoint():
                order.action_pay()
            self.assertEqual(order.payment_status,'pending')
        self.assertAlmostEqual(self.milk.qty_available,11)

    def test_electronic_pending_failed_confirmed(self):
        order=self.order(method='qris')
        order.action_pay()
        self.assertEqual(order.payment_status,'pending')
        self.assertEqual(order.state,'draft')
        self.assertAlmostEqual(self.milk.qty_available,11)
        with self.assertRaises(UserError):
            order.action_print_receipt()
        order.action_failed()
        self.assertEqual(order.payment_status,'failed')
        order.action_pay()
        order.action_confirm_simulation()
        order.action_confirm_simulation()
        self.assertEqual(order.payment_status,'confirmed')
        self.assertTrue(order.paid_at)
        self.assertTrue(order.payment_ref.startswith('SIM-'))
        self.assertAlmostEqual(self.milk.qty_available,10.6)

    def test_stock_shortage_atomic(self):
        self.set_stock(.1)
        order=self.order(method='debit')
        order.action_pay()
        with self.assertRaises(UserError),self.cr.savepoint():
            order.action_confirm_simulation()
        self.assertEqual(order.payment_status,'pending')
        self.assertFalse(order.sudo().consumption_ids)
        self.assertAlmostEqual(self.milk.qty_available,.1)

    def test_bom_yield_and_uom(self):
        bom=self.env['mrp.bom']._bom_find(self.coffee)[self.coffee]
        bom.write({'product_qty':2})
        bom.bom_line_ids.write({'product_qty':400,'product_uom_id':self.env.ref('uom.product_uom_gram').id})
        order=self.order()
        order.action_pay()
        self.assertAlmostEqual(sum(order.sudo().consumption_ids.mapped('quantity')),.4)

    def test_station_checker_service(self):
        order=self.order(with_kitchen=True)
        order.action_pay()
        bar=order.line_ids.filtered(lambda l:l.station=='bar').with_user(self.users['bar'])
        kitchen=order.line_ids.filtered(lambda l:l.station=='kitchen').with_user(self.users['kitchen'])
        bar.action_start(); bar.action_done()
        with self.assertRaises(UserError):
            order.with_user(self.users['verifier']).action_ready()
        with self.assertRaises(AccessError):
            kitchen.with_user(self.users['bar']).action_start()
        kitchen.action_start(); kitchen.action_done()
        order.with_user(self.users['verifier']).action_ready()
        with self.assertRaises(AccessError):
            order.with_user(self.users['verifier']).action_deliver()
        order.with_user(self.users['service']).action_deliver()
        self.assertEqual(order.handed_by,self.users['service'])

    def test_master_validation_rpc_and_pager(self):
        cashier=self.env['moyan.order'].with_user(self.users['cashier'])
        with self.assertRaises(ValidationError):
            cashier.create({'pager':'0'})
        order=self.order()
        with self.assertRaises(ValidationError),self.cr.savepoint():
            self.order()
        with self.assertRaises(AccessError):
            order.write({'state':'paid'})
        with self.assertRaises(AccessError):
            order.line_ids.write({'finished_at':fields.Datetime.now()})
        with self.assertRaises(AccessError):
            self.env['moyan.order'].with_user(self.users['cashier']).create({'pager':'32','payment_ref':'FORGED'})
        with self.assertRaises(ValidationError),self.cr.savepoint():
            cashier.create({'pager':'33','line_ids':[(0,0,{'product_id':self.milk.id,'quantity':1})]})
        with self.assertRaises(AccessError):
            self.env['moyan.audit'].with_user(self.users['cashier']).create({'name':'forged'})

    def test_threshold_inclusive_and_deduplicated(self):
        rule=self.env['stock.warehouse.orderpoint'].create({'product_id':self.milk.id,'location_id':self.location.id,
            'product_min_qty':8,'product_max_qty':18,'trigger':'manual'})
        for qty,expected in [(11,False),(8,True),(5,True)]:
            self.set_stock(qty)
            rule._moyan_check_thresholds()
            self.assertEqual(rule.moyan_alert,expected)
            count=self.env['mail.activity'].search_count([('res_model','=','stock.warehouse.orderpoint'),('res_id','=',rule.id)])
            rule._moyan_check_thresholds()
            self.assertEqual(count,self.env['mail.activity'].search_count([('res_model','=','stock.warehouse.orderpoint'),('res_id','=',rule.id)]))

    def test_pr_and_native_partial_receipt(self):
        vendor=self.env['res.partner'].create({'name':'Synthetic vendor'})
        pr=self.env['moyan.pr'].with_user(self.users['warehouse']).create({'name':'TEST-PR','product_id':self.milk.id,
            'quantity':10,'location_id':self.location.id,'vendor_id':vendor.id,'unit_price':20000})
        pr.action_submit()
        with self.assertRaises(AccessError): pr.action_manager()
        pr.with_user(self.users['manager']).action_manager()
        finance=pr.with_user(self.users['finance'])
        finance.budget=199999
        with self.assertRaises(UserError): finance.action_finance()
        finance.budget=200000; finance.action_finance()
        pr.action_po(); po=pr.po_id
        pr.action_po(); self.assertEqual(pr.po_id,po)
        self.assertEqual(po.state,'draft')
        po.button_confirm()
        self.assertEqual(pr.state,'po')
        receipt=po.picking_ids[:1]
        receipt.action_assign()
        receipt.move_ids.write({'quantity':6,'picked':True})
        receipt.with_context(cancel_backorder=False)._action_done()
        self.assertEqual(pr.fulfillment,'partial')
        backorder=po.picking_ids.filtered(lambda p:p.state not in ('done','cancel'))
        self.assertEqual(sum(backorder.move_ids.mapped('product_uom_qty')),4)
        backorder.action_assign(); backorder.move_ids.write({'quantity':4,'picked':True}); backorder._action_done()
        self.assertEqual(pr.fulfillment,'complete')

    def test_import_apply_repeat_history_and_protection(self):
        model=self.env['moyan.import'].with_user(self.users['warehouse'])
        data={'name':'CSV history','kind':'history','payload':'source_id,date,reference,amount,method\na,2026-11-30T09:00:00+07:00,H-1,45000,qris'}
        batch=model.create(data); batch.action_validate(); self.assertEqual(batch.state,'valid'); batch.action_apply()
        self.assertEqual(self.env['moyan.history'].search_count([('name','=','H-1')]),1)
        again=model.create(data); again.action_validate(); again.action_apply()
        self.assertEqual(self.env['moyan.history'].search_count([('name','=','H-1')]),1)
        self.assertAlmostEqual(self.milk.qty_available,11)
        with self.assertRaises(AccessError): model.create({'name':'forged','payload':'bad','state':'done'})
        bad=model.create({'name':'bad','payload':'wrong;header'}); bad.action_validate(); self.assertEqual(bad.state,'invalid')
        with self.assertRaises(UserError): bad.action_apply()

    def test_reconciliation_invalidation_and_export(self):
        order=self.order(method='qris'); order.action_pay(); order.action_confirm_simulation()
        model=self.env['moyan.reconciliation'].with_user(self.users['finance'])
        local=fields.Datetime.context_timestamp(order,order.paid_at).date()
        rec=model.create({'name':order.payment_ref,'external_amount':50000,'method':'qris','date':local})
        rec.action_compare(); self.assertEqual(rec.state,'matched')
        rec.external_amount=49000; self.assertEqual(rec.state,'draft'); rec.action_compare(); self.assertEqual(rec.state,'difference')
        duplicate=model.create({'name':order.payment_ref,'external_amount':50000,'date':local})
        self.assertEqual(rec.state,'draft'); duplicate.action_compare(); self.assertEqual(duplicate.state,'duplicate')
        missing=model.create({'name':'NOT-FOUND','external_amount':1}); missing.action_compare(); self.assertEqual(missing.state,'missing')
        export=self.env['moyan.report.export'].with_user(self.users['reviewer']).create({'date_from':local,'date_to':local})
        export.action_export()
        rows=list(csv.reader(io.StringIO(base64.b64decode(export.file).decode('utf-8-sig'))))
        self.assertAlmostEqual(sum(float(row[7]) for row in rows[1:]),50000)

    def test_no_retroactive_consumption_legacy(self):
        old=self.env['moyan.order'].create({'name':'LEGACY-TEST','pager':'41','flow_version':'legacy',
            'state':'paid','payment_status':'paid','line_ids':[(0,0,{'product_id':self.coffee.id,'quantity':2})]})
        self.assertFalse(old.consumption_ids)
        with self.assertRaises(UserError): old.with_user(self.users['cashier']).action_pay()
        self.assertAlmostEqual(self.milk.qty_available,11)

    def test_scrap_and_count_separate_from_sale(self):
        scrap=self.env['stock.scrap'].with_user(self.users['leader']).create({'product_id':self.milk.id,
            'product_uom_id':self.milk.uom_id.id,'scrap_qty':.5,'location_id':self.location.id,'origin':'Test spill'})
        scrap.action_validate()
        self.assertAlmostEqual(self.milk.qty_available,10.5)
        count=self.env['moyan.stock.count'].with_user(self.users['warehouse']).create({'name':'Count separate',
            'product_id':self.milk.id,'location_id':self.location.id,'counted':10,'reason':'Physical count'})
        count.action_record()
        self.assertAlmostEqual(self.milk.qty_available,10.5)
        self.assertAlmostEqual(count.difference,-.5)
        count.action_apply()
        self.assertAlmostEqual(self.milk.qty_available,10)
        self.assertFalse(self.users['warehouse'].has_group('stock.group_stock_manager'))
        audit=self.env['moyan.audit'].search([('model','=','stock.move'),('name','=','stock_move_done'),
            ('actor_id','=',self.users['warehouse'].id)],limit=1)
        self.assertTrue(audit, 'Native inventory elevation must retain the real warehouse actor')

    def test_import_menu_opening_conflicting_source(self):
        model=self.env['moyan.import'].with_user(self.users['warehouse'])
        menu=model.create({'name':'Menu CSV','payload':'source_id,code,name,price,station,uom_xmlid\nm1,TEST-IMPORTED,Imported,10000,bar,uom.product_uom_unit'})
        menu.action_validate(); menu.action_apply()
        product=self.env['product.product'].search([('default_code','=','TEST-IMPORTED')])
        self.assertFalse(product.moyan_available)  # recipe approval required before selling
        opening=model.create({'name':'Opening CSV','kind':'opening','location_id':self.location.id,
            'payload':'source_id,product_code,quantity\no1,TEST-M5-MILK,8'})
        opening.action_validate(); opening.action_apply()
        self.assertAlmostEqual(self.milk.qty_available,8)
        conflict=model.create({'name':'Conflict','kind':'opening','location_id':self.location.id,
            'payload':'source_id,product_code,quantity\no1,TEST-M5-MILK,5'})
        conflict.action_validate(); self.assertEqual(conflict.state,'invalid')

    def test_denied_finance_and_audit_mutation(self):
        cashier=self.users['cashier']
        with self.assertRaises(AccessError):
            self.env['moyan.reconciliation'].with_user(cashier).create({'name':'forged','external_amount':1})
        audit=self.env['moyan.audit'].search([],limit=1).with_user(self.users['reviewer'])
        with self.assertRaises(AccessError): audit.write({'name':'changed'})
        with self.assertRaises(AccessError): audit.unlink()
        with self.assertRaises(AccessError):
            cashier.with_user(cashier).write({'groups_id':[(4,self.env.ref('base.group_system').id)]})

    def test_procurement_budget_includes_tax(self):
        tax=self.env['account.tax'].create({'name':'Test purchase 15 percent','amount_type':'percent',
            'amount':15,'type_tax_use':'purchase','company_id':self.env.company.id})
        self.milk.supplier_taxes_id=[(6,0,[tax.id])]
        vendor=self.env['res.partner'].create({'name':'Taxed synthetic vendor'})
        pr=self.env['moyan.pr'].with_user(self.users['warehouse']).create({'name':'TAX-PR','product_id':self.milk.id,
            'quantity':10,'location_id':self.location.id,'vendor_id':vendor.id,'unit_price':20000})
        self.assertAlmostEqual(pr.estimated_total,230000)
        pr.action_submit(); pr.with_user(self.users['manager']).action_manager()
        finance=pr.with_user(self.users['finance'])
        finance.budget=200000
        with self.assertRaises(UserError): finance.action_finance()
        finance.budget=230000; finance.action_finance()
        pr.action_po()
        self.assertAlmostEqual(pr.po_id.amount_total,230000)

    def test_forged_stock_audit_actor_context_is_ignored(self):
        actor=self.users['warehouse']
        context={'_moyan_stock_actor':self.users['finance'].id,'_moyan_stock_token':'forged'}
        audit=self.env['moyan.audit'].with_user(actor).with_context(**context)._log(self.milk,'test_actual_actor')
        self.assertEqual(audit.actor_id,actor)
