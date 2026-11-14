"""Run via Odoo shell on the named disposable test DB. Always rollback."""
from lxml import etree

assert env.cr.dbname == 'moyan_test_k02g05_20261114', 'Wrong database'
fixture = lambda ident: env.ref('moyan_dev_fixture.' + ident)
po = fixture('po_approved')
assert po.state == 'purchase'
assert po.order_line.product_qty == 10
assert po.order_line.qty_received == 6
backorder = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
assert len(backorder) == 1
assert sum(backorder.move_ids.mapped('product_uom_qty')) == 4
milk = fixture('milk')
assert milk.qty_available == 11
quant = env['stock.quant'].search([('product_id', '=', milk.id), ('location_id', '=', env.ref('stock.stock_location_stock').id)], limit=1)
assert quant.inventory_quantity == 10
assert fixture('bom').bom_line_ids.product_uom_id == milk.uom_id
counts = (len(po.picking_ids), milk.qty_available, env['purchase.order'].search_count([]))
env['moyan.fixture.setup'].initialize()
assert counts == (len(po.picking_ids), milk.qty_available, env['purchase.order'].search_count([]))
for ident, expected in [('recon_match', 'matched'), ('recon_diff', 'difference')]:
    rec = fixture(ident)
    rec.action_compare()
    assert rec.state == expected
assert fixture('order_failed').receipt.startswith('Belum ada struk')
assert 'Pager 07' in fixture('order_paid').receipt

actions = {
    'cashier': ['orders'], 'production': ['queue'], 'checker': ['queue','checker'],
    'warehouse': ['menu','ingredients','vendors','import','receipts','scrap','pr','po','report'],
    'leader': ['bom','scrap'], 'manager': ['menu','bom','pr','po'],
    'finance': ['pr','po','recon'], 'reviewer': ['report','incident'], 'consultant': ['incident'],
}
for role, names in actions.items():
    user = env['res.users'].with_context(no_reset_password=True).create({
        'name': 'Moyan smoke ' + role, 'login': 'moyan_smoke_' + role,
        'groups_id': [(6, 0, [env.ref('moyan_operations.group_'+role).id])]})
    assert not user.has_group('base.group_system')
    for name in names:
        action = env.ref('moyan_operations.action_'+name)
        model = env[action.res_model].with_user(user)
        model.check_access_rights('read')
        model.get_views([(False, kind) for kind in action.view_mode.split(',')] + [(False, 'search')],
                        options={'toolbar': True, 'load_filters': True, 'action_id': action.id})
        for kind in action.view_mode.split(','):
            result = model.get_view(view_type=kind)
            etree.fromstring(result['arch'].encode())
        model.search([], limit=1).read(['display_name'])
    if role == 'warehouse':
        env['stock.quant'].with_user(user).get_view(view_id=env.ref('stock.view_stock_quant_tree_inventory_editable').id, view_type='tree')
        quant.with_user(user).read(['quantity', 'inventory_quantity', 'inventory_diff_quantity'])
print('PASS: native PO 10/6/backorder4; stock11/count10; fixture idempotence; reconciliation; receipt; all role action views/ACL, no global Settings.')
env.cr.rollback()
