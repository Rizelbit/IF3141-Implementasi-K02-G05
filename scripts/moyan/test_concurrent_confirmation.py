"""Odoo shell integration harness: two independent cursors/transactions.

Uses/commits only records created by this harness on a dedicated test DB.
The test DB is retained; do not run against a user/demo database.
"""
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from odoo import api, SUPERUSER_ID

assert env.cr.dbname.startswith('moyan_m5_'), 'Dedicated M5 disposable DB required'
suffix=uuid.uuid4().hex[:10]
coffee=env.ref('moyan_dev_fixture.coffee')
warehouse=env['stock.warehouse'].search([('company_id','=',env.company.id)],limit=1)
location=env['stock.location'].create({'name':'Concurrent test '+suffix,'usage':'internal','company_id':env.company.id,'location_id':warehouse.view_location_id.id})
milk=env.ref('moyan_dev_fixture.milk')
count=env['moyan.stock.count'].create({'name':'Concurrency setup '+suffix,'product_id':milk.id,'location_id':location.id,'counted':11,'reason':'Dedicated test'})
count.action_record(); count.action_apply()
user=env['res.users'].with_context(no_reset_password=True).create({'name':'Concurrency '+suffix,'login':'concurrency_'+suffix,
 'email':'concurrency_'+suffix+'@moyan.example.invalid','notification_type':'inbox',
 'groups_id':[(6,0,[env.ref('moyan_operations.group_cashier').id])]})
used=set(env['moyan.order'].search([('warehouse_id','=',warehouse.id),('state','in',['draft','paid','ready'])]).mapped('pager'))
pager=next(('%02d'%p for p in range(99,0,-1) if '%02d'%p not in used),None)
assert pager,'All pager numbers are active; use a fresh disposable database'
order=env['moyan.order'].with_user(user).create({'pager':pager,'warehouse_id':warehouse.id,'location_id':location.id,
 'payment_method':'qris','amount_tendered':50000,'line_ids':[(0,0,{'product_id':coffee.id,'quantity':2})]})
order.action_pay()
ident,uid,company=order.id,user.id,env.company.id
env.cr.commit()
barrier=threading.Barrier(2)

def confirm(_):
 # Mirrors Odoo service retry on PostgreSQL repeatable-read serialization failures.
 from psycopg2 import errors
 for attempt in range(3):
  try:
   with env.registry.cursor() as cr:
    worker=api.Environment(cr,uid,{'allowed_company_ids':[company]})
    target=worker['moyan.order'].browse(ident)
    if attempt==0: barrier.wait(timeout=30)
    target.action_confirm_simulation(); cr.commit()
   return True
  except errors.SerializationFailure:
   if attempt==2: raise
with ThreadPoolExecutor(max_workers=2) as pool:
 assert all(pool.map(confirm,range(2)))
with env.registry.cursor() as cr:
 check=api.Environment(cr,SUPERUSER_ID,{})
 target=check['moyan.order'].browse(ident)
 assert check['moyan.payment'].search_count([('order_id','=',ident)])==1
 assert len(target.consumption_ids)==1
 assert abs(milk.with_env(check).with_context(location=location.id).qty_available-10.6)<.00001
print('PASS: two concurrent confirmations; one payment, one consumption set, stock 10.60')

# Second concurrency boundary: two Warehouse requests for the same approved PR.
env.invalidate_all()
actors={}
for group in ['warehouse','manager','finance']:
 actors[group]=env['res.users'].with_context(no_reset_password=True).create({'name':'RFQ '+group+' '+suffix,
  'login':'rfq_'+group+'_'+suffix,'email':'rfq_'+group+'_'+suffix+'@moyan.example.invalid','notification_type':'inbox',
  'groups_id':[(6,0,[env.ref('moyan_operations.group_'+group).id])]})
pr=env['moyan.pr'].with_user(actors['warehouse']).create({'name':'Concurrent PR '+suffix,'product_id':milk.id,
 'location_id':warehouse.lot_stock_id.id,'quantity':10,'vendor_id':env.ref('moyan_dev_fixture.vendor').id,'unit_price':20000})
pr.action_submit(); pr.with_user(actors['manager']).action_manager()
finance=pr.with_user(actors['finance']); finance.budget=1000000; finance.action_finance()
pr_id,warehouse_uid=pr.id,actors['warehouse'].id
env.cr.commit()
rfq_barrier=threading.Barrier(2)

def make_rfq(_):
 from psycopg2 import errors
 for attempt in range(3):
  try:
   with env.registry.cursor() as cr:
    worker=api.Environment(cr,warehouse_uid,{'allowed_company_ids':[company]})
    if attempt==0: rfq_barrier.wait(timeout=30)
    worker['moyan.pr'].browse(pr_id).action_po(); cr.commit()
   return True
  except errors.SerializationFailure:
   if attempt==2: raise
with ThreadPoolExecutor(max_workers=2) as pool:
 assert all(pool.map(make_rfq,range(2)))
with env.registry.cursor() as cr:
 check=api.Environment(cr,SUPERUSER_ID,{})
 assert check['purchase.order'].search_count([('moyan_pr_id','=',pr_id)])==1
 assert check['moyan.pr'].browse(pr_id).state=='rfq'
print('PASS: two concurrent RFQ actions produce exactly one linked RFQ')
