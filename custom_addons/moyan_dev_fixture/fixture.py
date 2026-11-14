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
        self.env['stock.quant']._update_available_quantity(milk, stock, 5)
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
