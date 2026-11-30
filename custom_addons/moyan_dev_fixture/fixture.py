from odoo import api, models


class FixtureSetup(models.AbstractModel):
    _name = 'moyan.fixture.setup'
    _description = 'DEV ONLY — setup fixture sintetis'

    @api.model
    def initialize(self):
        if not self.env.su:
            from odoo.exceptions import AccessError
            raise AccessError('Hanya instalasi fixture oleh superuser.')
        marker = self.env['ir.config_parameter'].sudo()
        if marker.get_param('moyan_dev_fixture.initialized'):
            return
        milk = self.env.ref('moyan_dev_fixture.milk')
        stock = self.env.ref('stock.stock_location_stock')
        # Counted 5 kg opening stock, then native partial receipt adds 6 kg.
        opening = self.env['moyan.stock.count'].create({'name': 'DEV saldo awal 5 kg', 'product_id': milk.id,
            'location_id': stock.id, 'counted': 5, 'reason': 'Saldo awal sintetis pada instalasi fixture bersih'})
        opening.action_record()
        opening.action_apply()
        po = self.env.ref('moyan_dev_fixture.po_approved')
        po.button_confirm()
        picking = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))[:1]
        picking.action_assign()
        for move in picking.move_ids:
            move.quantity = 6
            move.picked = True
        picking.with_context(cancel_backorder=False)._action_done()
        quant = self.env['stock.quant'].search([('product_id', '=', milk.id), ('location_id', '=', stock.id)], limit=1)
        quant.inventory_quantity = 10  # system 11, physical 10; deliberately NOT applied
        scrap = self.env.ref('moyan_dev_fixture.scrap_milk')
        scrap.location_id = stock
        # Scrap stays draft, so native validate button can be demonstrated independently.
        marker.set_param('moyan_dev_fixture.initialized', '1')

    @api.model
    def prepare_business_demo(self):
        if not self.env.su:
            from odoo.exceptions import AccessError
            raise AccessError('Hanya setup lingkungan dev oleh sistem.')
        marker = self.env['ir.config_parameter'].sudo()
        if marker.get_param('moyan_dev_fixture.business_ready'):
            return
        milk = self.env.ref('moyan_dev_fixture.milk')
        toast = self.env.ref('moyan_dev_fixture.toast')
        if not self.env['mrp.bom']._bom_find(toast)[toast]:
            bom = self.env['mrp.bom'].create({'product_tmpl_id': toast.product_tmpl_id.id,
                'product_qty': 1, 'product_uom_id': toast.uom_id.id,
                'bom_line_ids': [(0, 0, {'product_id': milk.id, 'product_qty': .05, 'product_uom_id': milk.uom_id.id})]})
            self.env['ir.model.data'].create({'module': 'moyan_dev_fixture', 'name': 'toast_bom', 'model': 'mrp.bom', 'res_id': bom.id, 'noupdate': True})
        for kind, payload in [('menu', 'source_id,code,name,price,station,uom_xmlid\nmenu-01,IMP-MENU-01,Menu Sintetis Baru,28000,bar,uom.product_uom_unit'), ('opening','source_id,product_code,quantity\nopening-01,KM-MILK,11')]:
            batch = self.env.ref('moyan_dev_fixture.import_'+kind)
            if batch.state != 'done':
                batch.write({'payload': payload, 'location_id': self.env.ref('stock.stock_location_stock').id})
        marker.set_param('moyan_dev_fixture.business_ready', '1')
