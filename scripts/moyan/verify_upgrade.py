"""Run after upgrading a dedicated DB seeded by the previous addon version."""
assert env.cr.dbname.startswith('moyan_m5_upgrade_'), 'Upgrade test DB required'
old=env.ref('moyan_dev_fixture.order_paid')
assert old.name=='KM-001' and old.payment_status=='paid'
assert old.flow_version=='legacy' and not old.consumption_ids
assert env.ref('moyan_dev_fixture.pr_approved').po_id==env.ref('moyan_dev_fixture.po_approved')
po=env.ref('moyan_dev_fixture.po_approved')
assert po.order_line.qty_received==6
assert env.ref('moyan_dev_fixture.milk').qty_available==11
assert env.ref('moyan_dev_fixture.pr_approved').state=='po'
print('PASS: legacy paid order and IDs retained, no retroactive consumption; PO link/partial receipt retained')
env.cr.rollback()
