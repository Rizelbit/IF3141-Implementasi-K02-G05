"""Odoo shell smoke; no commit. Run only on a disposable Moyan test DB."""
from lxml import etree

assert env.cr.dbname == 'moyan_test_k02g05_20261114' or env.cr.dbname.startswith('moyan_m5_'), 'Wrong database'
fixture=lambda ident:env.ref('moyan_dev_fixture.'+ident)
legacy=fixture('order_paid')
assert legacy.flow_version=='legacy'
assert not legacy.consumption_ids
po=fixture('po_approved')
assert po.order_line.product_qty==10 and po.order_line.qty_received==6
assert sum(po.picking_ids.filtered(lambda p:p.state not in ('done','cancel')).move_ids.mapped('product_uom_qty'))==4
milk=fixture('milk')
before=milk.qty_available
order=fixture('order_business')
assert order.state=='draft', 'Business demo already used; use a fresh test database for this smoke'
order.action_pay(); order.action_pay()
assert order.payment_status=='confirmed'
assert abs(sum(order.consumption_ids.mapped('quantity'))-.4)<.00001
assert abs(milk.qty_available-(before-.4))<.00001
assert not legacy.consumption_ids
groups={
 'cashier':['orders','payment'], 'bar':['queue'], 'kitchen':['queue'],
 'verifier':['checker'], 'service':['checker'],
 'warehouse':['menu','ingredients','vendors','import','receipts','scrap','count','threshold','pr','po','report','consumption','history'],
 'leader':['bom','scrap'], 'manager':['menu','bom','pr','po','report'],
 'finance':['pr','po','recon','payment'], 'reviewer':['report','audit','incident','count'], 'consultant':['audit','incident'],
}
for group,names in groups.items():
 user=env['res.users'].with_context(no_reset_password=True).create({'name':'Smoke '+group,'login':'moyan_smoke_'+group,
  'email':'smoke_'+group+'@moyan.example.invalid','notification_type':'inbox',
  'groups_id':[(6,0,[env.ref('moyan_operations.group_'+group).id])]})
 assert not user.has_group('base.group_system')
 for name in names:
  action=env.ref('moyan_operations.action_'+name)
  model=env[action.res_model].with_user(user)
  model.check_access_rights('read')
  views=[(False,k) for k in action.view_mode.split(',')]+[(False,'search')]
  model.get_views(views,options={'toolbar':True,'load_filters':True,'action_id':action.id})
  model.search([],limit=1).read(['display_name'])
print('PASS: legacy unchanged; native PO10/received6/backorder4; new payment consumes0.4 once; all role views/ACL loaded')
env.cr.rollback()
