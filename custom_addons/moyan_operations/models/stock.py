from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .workflow import role, lock, as_inventory_manager


class StockMove(models.Model):
    _inherit = 'stock.move'

    moyan_order_id = fields.Many2one('moyan.order', readonly=True, index=True, ondelete='restrict')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(v.get('moyan_order_id') for v in vals_list):
            raise AccessError('Relasi konsumsi hanya dibuat oleh pembayaran.')
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and ('moyan_order_id' in vals or any(m.moyan_order_id for m in self)):
            raise AccessError('Mutasi konsumsi tidak dapat diubah langsung. Gunakan koreksi stok terpisah.')
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        result = super()._action_done(cancel_backorder=cancel_backorder)
        for rec in result:
            if rec.product_id.moyan_kind == 'ingredient':
                self.env['moyan.audit']._log(rec, 'stock_move_done', {'product': rec.product_id.id,
                    'quantity': rec.quantity, 'source': rec.location_id.id, 'destination': rec.location_dest_id.id})
        return result


class Orderpoint(models.Model):
    _name = 'stock.warehouse.orderpoint'
    _inherit = ['stock.warehouse.orderpoint', 'mail.thread', 'mail.activity.mixin']

    moyan_alert = fields.Boolean(readonly=True, copy=False)

    def write(self, vals):
        if not self.env.su and 'moyan_alert' in vals:
            raise AccessError('Status notifikasi dikelola sistem.')
        result = super().write(vals)
        if {'product_min_qty', 'product_max_qty'}.intersection(vals):
            for rec in self:
                self.env['moyan.audit']._log(rec, 'threshold_changed', {'minimum': rec.product_min_qty, 'maximum': rec.product_max_qty})
        return result

    @api.constrains('product_id', 'location_id', 'company_id', 'active', 'product_min_qty', 'product_max_qty')
    def _moyan_unique_threshold(self):
        for rec in self:
            if rec.product_id.moyan_kind == 'ingredient' and (rec.product_min_qty < 0 or rec.product_max_qty < rec.product_min_qty):
                raise ValidationError('Ambang minimal harus nonnegatif; maksimum tidak boleh di bawah minimum.')
            if rec.active and rec.product_id.moyan_kind == 'ingredient' and self.search_count([
                    ('id', '!=', rec.id), ('product_id', '=', rec.product_id.id), ('location_id', '=', rec.location_id.id), ('company_id', '=', rec.company_id.id)]) > 0:
                raise ValidationError('Gunakan satu ambang aktif per bahan, lokasi, dan company.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any('moyan_alert' in v for v in vals_list):
            raise AccessError('Status notifikasi dikelola sistem.')
        for product_id in sorted({v.get('product_id') for v in vals_list if v.get('product_id')}):
            self.env.cr.execute('SELECT id FROM product_product WHERE id=%s FOR UPDATE', [product_id])
        return super().create(vals_list)

    @api.model
    def _moyan_check_thresholds(self):
        domain = [('product_id.moyan_kind', '=', 'ingredient')]
        if not self.env.su:
            domain.append(('company_id', 'in', self.env.companies.ids))
        rules = self.sudo().search(domain)
        warehouse_group = self.env.ref('moyan_operations.group_warehouse')
        todo = self.env.ref('mail.mail_activity_data_todo')
        model_id = self.env['ir.model']._get_id('stock.warehouse.orderpoint')
        for rec in rules.sorted('id'):
            lock(rec)
            low = rec.product_id.with_company(rec.company_id).with_context(location=rec.location_id.id).qty_available <= rec.product_min_qty
            if low and not rec.moyan_alert:
                users = warehouse_group.users.filtered(lambda u: u.active and rec.company_id in u.company_ids)
                for user in users:
                    action = self.env.ref('moyan_operations.action_threshold', raise_if_not_found=False)
                    link = '/web#model=stock.warehouse.orderpoint&amp;id=%s&amp;view_type=form%s' % (rec.id, '&amp;action=%s' % action.id if action else '')
                    self.env['mail.activity'].sudo().create({'res_model_id': model_id, 'res_id': rec.id,
                        'activity_type_id': todo.id, 'user_id': user.id, 'summary': 'Stok minimum Kopi Moyan',
                        'note': 'Saldo mencapai/di bawah ambang. <a href="%s">Buka aturan dan Susun PR</a>.' % link})
                if users:
                    rec.moyan_alert = True
            elif not low and rec.moyan_alert:
                self.env['mail.activity'].sudo().search([('res_model_id', '=', model_id), ('res_id', '=', rec.id), ('summary', '=', 'Stok minimum Kopi Moyan')]).unlink()
                rec.moyan_alert = False

    def action_moyan_check(self):
        role(self.env, 'warehouse')
        self._moyan_check_thresholds()

    def action_moyan_pr(self):
        role(self.env, 'warehouse')
        self.ensure_one()
        self.check_access_rule('read')
        vendor = self.product_id.seller_ids.filtered(lambda s: not s.company_id or s.company_id == self.company_id)[:1]
        if not vendor:
            raise UserError('Isi pemasok dan estimasi waktu kirim pada tab Purchase bahan terlebih dahulu.')
        return {'type': 'ir.actions.act_window', 'res_model': 'moyan.pr', 'view_mode': 'form', 'target': 'current',
            'context': {'default_name': 'PR / ' + self.product_id.display_name, 'default_product_id': self.product_id.id,
                'default_location_id': self.location_id.id, 'default_company_id': self.company_id.id,
                'default_orderpoint_id': self.id, 'default_vendor_id': vendor.partner_id.id,
                'default_unit_price': vendor.price, 'default_lead_days': vendor.delay,
                'default_quantity': max(self.product_max_qty - self.product_id.with_context(location=self.location_id.id).qty_available, 1)}}


class Quant(models.Model):
    _inherit = 'stock.quant'

    moyan_variance_percent = fields.Float(compute='_compute_moyan_variance')
    moyan_zero_basis = fields.Boolean(compute='_compute_moyan_variance')

    @api.depends('quantity', 'inventory_quantity')
    def _compute_moyan_variance(self):
        for rec in self:
            rec.moyan_variance_percent = (rec.inventory_quantity - rec.quantity) / abs(rec.quantity) * 100 if rec.quantity else 0
            rec.moyan_zero_basis = not rec.quantity and rec.inventory_quantity != 0


class StockCount(models.Model):
    _name = 'moyan.stock.count'
    _description = 'Pencatatan dan penerapan opname native'
    _inherit = 'moyan.workflow'
    _protected = frozenset({'state', 'system_quantity', 'applied_at', 'applied_by'})

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    product_id = fields.Many2one('product.product', required=True)
    location_id = fields.Many2one('stock.location', required=True)
    counted = fields.Float(required=True)
    system_quantity = fields.Float(readonly=True)
    difference = fields.Float(compute='_compute_variance')
    variance_percent = fields.Float(compute='_compute_variance')
    zero_basis = fields.Boolean(compute='_compute_variance')
    reason = fields.Text(required=True)
    state = fields.Selection([('draft', 'Hitung fisik'), ('recorded', 'Dicatat, belum dikoreksi'), ('applied', 'Koreksi diterapkan')], default='draft', readonly=True)
    applied_at = fields.Datetime(readonly=True)
    applied_by = fields.Many2one('res.users', readonly=True)

    @api.depends('system_quantity', 'counted')
    def _compute_variance(self):
        for rec in self:
            rec.difference = rec.counted - rec.system_quantity
            rec.variance_percent = rec.difference / abs(rec.system_quantity) * 100 if rec.system_quantity else 0
            rec.zero_basis = not rec.system_quantity and rec.counted != 0

    def _quant(self):
        self.ensure_one()
        import math
        if not math.isfinite(self.counted):
            raise ValidationError('Jumlah hitung harus berhingga.')
        if self.company_id not in self.env.companies or self.location_id.company_id != self.company_id or self.location_id.usage != 'internal' or self.product_id.type != 'product' or self.product_id.tracking != 'none' or self.counted < 0:
            raise ValidationError('Opname memerlukan bahan storable tanpa lot, lokasi internal company yang diizinkan, dan hitungan nonnegatif.')
        quant = self.env['stock.quant'].sudo().with_company(self.company_id).search([
            ('product_id', '=', self.product_id.id), ('location_id', '=', self.location_id.id),
            ('lot_id', '=', False), ('package_id', '=', False), ('owner_id', '=', False)], limit=1)
        if not quant:
            quant = self.env['stock.quant'].sudo().with_context(inventory_mode=True).create({'product_id': self.product_id.id, 'location_id': self.location_id.id})
        return quant

    def action_record(self):
        role(self.env, 'warehouse')
        lock(self)
        for rec in self:
            if rec.state != 'draft':
                raise UserError('Hitungan telah dicatat.')
            rec._change({'system_quantity': rec._quant().quantity, 'state': 'recorded'}, 'inventory_count_recorded')

    def action_apply(self):
        role(self.env, 'warehouse')
        lock(self)
        for rec in self:
            if rec.state == 'applied':
                continue
            if rec.state != 'recorded':
                raise UserError('Catat hitungan terlebih dahulu.')
            quant = rec._quant()
            lock(quant)
            if quant.quantity != rec.system_quantity:
                raise UserError('Stok berubah setelah pencatatan. Buat hitungan baru sebelum koreksi.')
            quant.with_context(inventory_mode=True).write({'inventory_quantity': rec.counted})
            result = as_inventory_manager(quant).with_context(inventory_name=rec.name).action_apply_inventory()
            if isinstance(result, dict):
                raise UserError('Inventory meminta pemeriksaan tambahan; gunakan alur native Inventory.')
            rec._change({'state': 'applied', 'applied_at': fields.Datetime.now(), 'applied_by': self.env.uid}, 'inventory_adjusted')

    def write(self, vals):
        if not self.env.su and any(r.state != 'draft' for r in self):
            raise UserError('Hitungan tercatat terkunci. Buat hitungan baru untuk revisi.')
        return super().write(vals)
