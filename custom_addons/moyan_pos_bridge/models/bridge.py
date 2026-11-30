from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.moyan_operations.models.workflow import role, lock


class PosConfig(models.Model):
    _inherit = 'pos.config'

    moyan_bridge = fields.Boolean(string='Aktifkan pager dan konsumsi BOM Kopi Moyan')


class PosSession(models.Model):
    _inherit = 'pos.session'

    def _loader_params_pos_config(self):
        result = super()._loader_params_pos_config()
        result['search_params']['fields'].append('moyan_bridge')
        return result


class PosOrder(models.Model):
    _inherit = 'pos.order'

    moyan_pager = fields.Char(readonly=True)
    moyan_order_id = fields.Many2one('moyan.order', readonly=True, copy=False, ondelete='restrict')

    _sql_constraints = [('moyan_bridge_once', 'unique(moyan_order_id)', 'Pesanan backend sudah ditautkan.')]

    @api.model
    def _order_fields(self, ui_order):
        result = super()._order_fields(ui_order)
        if self.env['pos.session'].browse(ui_order['pos_session_id']).config_id.moyan_bridge:
            result['moyan_pager'] = self.env['moyan.order']._pager(ui_order.get('moyan_pager'))
        return result

    def write(self, vals):
        if not self.env.su and 'moyan_order_id' in vals:
            raise AccessError('Relasi bridge hanya dibuat sistem.')
        return super().write(vals)

    @api.model
    def _process_order(self, order, draft, existing_order):
        session = self.env['pos.session'].browse(order['data']['pos_session_id'])
        if not session.config_id.moyan_bridge:
            return super()._process_order(order, draft, existing_order)
        role(self.env, 'cashier')
        with self.env.cr.savepoint():
            ident = super()._process_order(order, draft, existing_order)
            pos = self.browse(ident)
            if draft or pos.moyan_order_id:
                return ident
            lock(pos)
            if pos.state not in ('paid', 'done', 'invoiced') or len(pos.payment_ids) != 1:
                raise UserError('Bridge memerlukan satu pembayaran lunas tanpa split payment.')
            payment = pos.payment_ids
            method = payment.payment_method_id
            electronic = not method.is_cash_count
            if electronic and 'SIMULASI' not in method.name.upper():
                raise UserError('Metode elektronik bridge wajib berlabel SIMULASI. Belum ada integrasi bank.')
            if abs(pos.amount_paid - pos.amount_total) > pos.currency_id.rounding / 2 or pos.amount_return:
                raise UserError('Bridge hanya mendukung uang pas tanpa kembalian.')
            if pos.currency_id != pos.company_id.currency_id or not pos.lines:
                raise UserError('Gunakan mata uang company dan isi menu.')
            if any(l.tax_ids or l.discount or l.qty <= 0 or l.product_id.moyan_kind != 'menu' or l.price_unit != l.product_id.lst_price for l in pos.lines):
                raise UserError('Bridge mendukung menu master, harga tetap, tanpa pajak/diskon/refund. Gunakan backend untuk alur utama.')
            warehouse = pos.config_id.picking_type_id.warehouse_id
            backend = self.env['moyan.order'].with_company(pos.company_id).create({
                'company_id': pos.company_id.id, 'warehouse_id': warehouse.id,
                'location_id': warehouse.lot_stock_id.id, 'pager': pos.moyan_pager,
                'payment_method': ('debit' if 'DEBIT' in method.name.upper() else 'qris') if electronic else 'cash', 'amount_tendered': pos.amount_total,
                'line_ids': [(0, 0, {'product_id': l.product_id.id, 'quantity': l.qty,
                    'note': l.customer_note or ''}) for l in pos.lines]})
            backend.action_pay()
            if electronic:
                # Explicit simulation confirmation, no provider callback is claimed.
                backend.action_confirm_simulation()
            pos.sudo().write({'moyan_order_id': backend.id})
            self.env['moyan.audit']._log(pos, 'native_pos_bridged', {'backend_order': backend.id})
            return ident
