import math
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_compare
from .workflow import role, lock


require_role = role  # compatibility for existing addon imports


class Order(models.Model):
    _name = 'moyan.order'
    _description = 'Kasir Kopi Moyan'
    _inherit = ['mail.thread', 'moyan.workflow']
    _order = 'ordered_at desc, id desc'
    _protected = frozenset({'name', 'ordered_at', 'state', 'payment_status', 'payment_ref',
        'paid_at', 'payment_id', 'flow_version', 'handed_at', 'handed_by', 'notice'})

    name = fields.Char(required=True, default='New', copy=False, readonly=True)
    notice = fields.Char(default='Kasir backend. QRIS/debit memakai adapter SIMULASI; pager dipanggil manual.', readonly=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    warehouse_id = fields.Many2one('stock.warehouse', required=True,
        default=lambda self: self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1))
    location_id = fields.Many2one('stock.location', required=True,
        default=lambda self: self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id)
    currency_id = fields.Many2one(related='company_id.currency_id')
    pager = fields.Char(string='Nomor pager (01–99)', required=True)
    ordered_at = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    # pre-migrate backfills old rows as legacy; new records display integrated.
    flow_version = fields.Selection([('legacy', 'Legacy — tanpa konsumsi otomatis'), ('integrated', 'Pembayaran + stok terintegrasi')], default='integrated', required=True, readonly=True)
    state = fields.Selection([('draft', 'Belum dibayar'), ('paid', 'Lunas'), ('ready', 'Siap diambil'), ('delivered', 'Diserahkan')], default='draft', required=True, readonly=True, tracking=True)
    payment_method = fields.Selection([('cash', 'Tunai uang pas'), ('qris', 'QRIS SIMULASI'), ('debit', 'Debit SIMULASI')], default='cash', required=True)
    payment_status = fields.Selection([('pending', 'Pending'), ('failed', 'Failed'), ('confirmed', 'Confirmed'), ('paid', 'Lunas legacy')], default='pending', required=True, readonly=True, tracking=True)
    payment_ref = fields.Char(readonly=True, copy=False)
    paid_at = fields.Datetime(readonly=True, copy=False)
    payment_id = fields.Many2one('moyan.payment', readonly=True, copy=False,
        groups='moyan_operations.group_cashier,moyan_operations.group_finance,moyan_operations.group_reviewer,moyan_operations.group_warehouse,moyan_operations.group_manager')
    amount_tendered = fields.Float(string='Nominal pembayaran')
    total = fields.Float(compute='_compute_total', store=True, string='Total')
    transaction_minutes = fields.Float(compute='_compute_duration', store=True, string='Menit transaksi')
    line_ids = fields.One2many('moyan.order.line', 'order_id', string='Item pesanan')
    consumption_ids = fields.One2many('moyan.consumption', 'order_id', readonly=True,
        groups='moyan_operations.group_cashier,moyan_operations.group_finance,moyan_operations.group_reviewer,moyan_operations.group_warehouse')
    receipt = fields.Text(compute='_compute_receipt')
    handed_at = fields.Datetime(readonly=True)
    handed_by = fields.Many2one('res.users', readonly=True)

    def init(self):
        self.env.cr.execute("""CREATE UNIQUE INDEX IF NOT EXISTS moyan_active_pager
            ON moyan_order(company_id, warehouse_id, pager)
            WHERE flow_version='integrated' AND state IN ('draft','paid','ready')""")
        self.env.cr.execute("""CREATE UNIQUE INDEX IF NOT EXISTS moyan_order_number
            ON moyan_order(company_id, name) WHERE flow_version='integrated'""")

    @api.depends('line_ids.subtotal')
    def _compute_total(self):
        for rec in self:
            rec.total = sum(rec.line_ids.mapped('subtotal'))

    @api.depends('ordered_at', 'paid_at')
    def _compute_duration(self):
        for rec in self:
            rec.transaction_minutes = (rec.paid_at - rec.ordered_at).total_seconds() / 60 if rec.paid_at else 0

    @api.depends('payment_status', 'name', 'pager', 'line_ids.subtotal', 'payment_ref', 'paid_at')
    def _compute_receipt(self):
        for rec in self:
            rec.receipt = ('KOPI MOYAN\n%s | Pager %s\n%s\nTOTAL %.2f\n%s | %s | %s' % (
                rec.name, rec.pager, '\n'.join('%s x %g = %.2f' % (l.menu_name or l.product_id.name, l.quantity, l.subtotal) for l in rec.line_ids),
                rec.total, rec.payment_method, rec.payment_ref or '-', rec.paid_at or 'Legacy')) if rec.payment_status in ('confirmed', 'paid') else 'Belum ada struk lunas: pembayaran pending/gagal.'

    @api.model_create_multi
    def create(self, vals_list):
        role(self.env, 'cashier')
        prepared = []
        for values in vals_list:
            vals = dict(values)
            if not self.env.su:
                # Readonly defaults may be echoed by the web client; normalise
                # harmless initial values without accepting forged transitions.
                for key, allowed in {'name': ('New', '/'), 'state': ('draft',),
                        'payment_status': ('pending',), 'flow_version': ('integrated',)}.items():
                    if vals.get(key) in allowed:
                        vals.pop(key)
            if not self.env.su and self._protected.intersection(vals):
                raise AccessError('Nomor, waktu, dan status diisi sistem.')
            vals.setdefault('name', self.env['ir.sequence'].next_by_code('moyan.order') or 'New')
            vals.setdefault('flow_version', 'integrated')
            vals['pager'] = self._pager(vals.get('pager'))
            if vals['flow_version'] == 'integrated':
                company_id = vals.get('company_id', self.env.company.id)
                warehouse_id = vals.get('warehouse_id') or self.default_get(['warehouse_id']).get('warehouse_id')
                if self.search_count([('company_id', '=', company_id), ('warehouse_id', '=', warehouse_id),
                        ('pager', '=', vals['pager']), ('state', 'in', ['draft', 'paid', 'ready'])]):
                    raise ValidationError('Pager masih digunakan pesanan aktif. Pilih nomor lain atau selesaikan penyerahan.')
            prepared.append(vals)
        # The workflow mixin sees internal fields only after role/values were checked.
        records = self._create_prepared(prepared)
        records._validate_scope()
        return records

    @api.model
    def _pager(self, value):
        try:
            number = int(value)
            if not str(value).isdigit() or not 1 <= number <= 99:
                raise ValueError()
            return '%02d' % number
        except (ValueError, TypeError):
            raise ValidationError('Pager harus angka 01–99.')

    @api.constrains('company_id', 'warehouse_id', 'location_id', 'pager')
    def _validate_scope(self):
        for rec in self:
            if rec.company_id not in self.env.companies or rec.warehouse_id.company_id != rec.company_id:
                raise ValidationError('Pilih company dan gudang yang diizinkan.')
            if rec.location_id.usage != 'internal' or rec.location_id.company_id != rec.company_id:
                raise ValidationError('Lokasi sumber harus internal pada company transaksi.')
            if not self.env['stock.location'].search_count([('id', '=', rec.location_id.id), ('id', 'child_of', rec.warehouse_id.view_location_id.id)]):
                raise ValidationError('Lokasi sumber harus berada di gudang transaksi.')
            self._pager(rec.pager)
            if rec.flow_version == 'integrated' and rec.state != 'delivered' and self.search_count([
                    ('id', '!=', rec.id), ('company_id', '=', rec.company_id.id), ('warehouse_id', '=', rec.warehouse_id.id),
                    ('pager', '=', rec.pager), ('state', 'in', ['draft', 'paid', 'ready'])]):
                raise ValidationError('Pager masih digunakan pesanan aktif. Selesaikan penyerahan atau pilih pager lain.')

    def write(self, vals):
        details = {'pager', 'line_ids', 'amount_tendered', 'payment_method', 'company_id', 'warehouse_id', 'location_id'}
        if not self.env.su and details.intersection(vals):
            role(self.env, 'cashier')
            lock(self)
        if details.intersection(vals) and any(r.state != 'draft' for r in self):
            raise UserError('Detail pesanan lunas terkunci.')
        if 'pager' in vals:
            vals = dict(vals, pager=self._pager(vals['pager']))
        if not self.env.su and details.intersection(vals) and any(r.payment_id for r in self):
            raise UserError('Permintaan pembayaran sudah ada. Selesaikan permintaan atau buat pesanan baru; rincian tidak boleh berubah.')
        return super().write(vals)

    def action_pay(self):
        """Cash confirmation, or submit an electronic SIMULATION request."""
        role(self.env, 'cashier')
        lock(self)
        for rec in self:
            if rec.payment_status == 'confirmed':
                continue
            if rec.state != 'draft' or rec.flow_version != 'integrated':
                raise UserError('Transaksi legacy tidak dapat dikonfirmasi ulang. Buat pesanan baru.')
            if not rec.line_ids or rec.total <= 0:
                raise UserError('Tambahkan menu valid sebelum pembayaran.')
            if not math.isfinite(rec.amount_tendered) or not math.isfinite(rec.total):
                raise UserError('Nominal pembayaran dan total harus berhingga.')
            rec.line_ids._validate_menu()
            if float_compare(rec.amount_tendered, rec.total, precision_rounding=rec.currency_id.rounding) != 0:
                raise UserError('Nominal harus sama dengan tagihan (uang pas). Perbaiki nominal pembayaran.')
            payment = rec.payment_id
            if not payment:
                payment = self.env['moyan.payment'].sudo().create({'order_id': rec.id, 'method': rec.payment_method,
                    'amount': rec.total, 'reference': ('CASH-' if rec.payment_method == 'cash' else 'SIM-') + rec.name})
                rec._change({'payment_id': payment.id}, 'payment_requested')
            if rec.payment_method == 'cash':
                rec._confirm_payment()
            else:
                payment.sudo().write({'state': 'pending'})
                rec._change({'payment_status': 'pending'}, 'simulation_pending')

    def action_confirm_simulation(self):
        role(self.env, 'cashier')
        lock(self)
        for rec in self:
            if rec.state not in ('draft', 'paid', 'ready', 'delivered'):
                raise UserError('Status pesanan tidak sesuai.')
            if rec.payment_status == 'confirmed':
                continue
            if rec.payment_method == 'cash' or not rec.payment_id or rec.payment_id.state != 'pending':
                raise UserError('Ajukan pembayaran QRIS/debit simulasi terlebih dahulu.')
            rec._confirm_payment()

    def action_failed(self):
        role(self.env, 'cashier')
        lock(self)
        for rec in self:
            if rec.state != 'draft' or not rec.payment_id or rec.payment_id.state != 'pending':
                raise UserError('Hanya permintaan pembayaran pending dapat digagalkan.')
            rec.payment_id.sudo().write({'state': 'failed'})
            rec._change({'payment_status': 'failed'}, 'simulation_failed')

    def _confirm_payment(self):
        self.ensure_one()
        if self.payment_status == 'confirmed':
            return
        # One savepoint covers stock, payment, snapshot, notifications and audit.
        with self.env.cr.savepoint():
            if self.payment_id.amount != self.total or self.amount_tendered != self.total:
                raise UserError('Tagihan berubah setelah permintaan. Konfirmasi ditolak.')
            self.line_ids._validate_menu()
            self._consume()
            now = fields.Datetime.now()
            self.payment_id.sudo().write({'state': 'confirmed', 'confirmed_at': now, 'confirmed_by': self.env.uid})
            self._change({'payment_status': 'confirmed', 'state': 'paid', 'paid_at': now,
                'payment_ref': self.payment_id.reference}, 'payment_confirmed')
            self.env['stock.warehouse.orderpoint']._moyan_check_thresholds()

    def _consume(self):
        self.ensure_one()
        if self.flow_version != 'integrated' or self.consumption_ids:
            raise UserError('Konsumsi hanya untuk pembayaran baru, satu kali per pesanan.')
        requirements = []
        totals = defaultdict(float)
        for line in self.line_ids:
            bom = self.env['mrp.bom'].sudo()._bom_find(line.product_id, company_id=self.company_id.id)[line.product_id]
            if not bom or not bom.bom_line_ids or bom.product_qty <= 0:
                raise UserError('BOM aktif dengan bahan wajib tersedia untuk %s.' % line.product_id.display_name)
            factor = line.uom_id._compute_quantity(line.quantity, bom.product_uom_id, round=False) / bom.product_qty
            _, exploded = bom.explode(line.product_id, factor)
            recipe = []
            for component, data in exploded:
                product = component.product_id
                qty = component.product_uom_id._compute_quantity(data['qty'], product.uom_id, round=False)
                if product.type != 'product' or product.tracking != 'none' or qty <= 0:
                    raise UserError('Bahan %s harus storable tanpa tracking lot/serial dan takaran positif.' % product.display_name)
                if product.company_id and product.company_id != self.company_id:
                    raise UserError('Company bahan tidak sesuai transaksi.')
                requirements.append((line, bom, component, product, qty, factor))
                totals[product.id] += qty
                recipe.append('%s: %g %s' % (product.name, qty, product.uom_id.name))
            line.sudo().write({'bom_id': bom.id, 'menu_name': line.product_id.name, 'recipe': '\n'.join(recipe)})
        # Serialize our orders before reserving native quants (including initially empty stock).
        for product_id in sorted(totals):
            self.env.cr.execute('SELECT id FROM product_product WHERE id=%s FOR UPDATE', [product_id])
        dest = self.env['stock.location'].sudo().search([('usage', '=', 'production'), ('company_id', 'in', [False, self.company_id.id])], limit=1)
        if not dest:
            raise UserError('Konfigurasikan lokasi virtual Production untuk company transaksi.')
        moves = self.env['stock.move'].sudo().with_company(self.company_id)
        for line, bom, component, product, qty, factor in requirements:
            move = self.env['stock.move'].sudo().with_company(self.company_id).create({
                'name': self.name + ' / ' + product.name, 'origin': self.name, 'company_id': self.company_id.id,
                'product_id': product.id, 'product_uom_qty': qty, 'product_uom': product.uom_id.id,
                'location_id': self.location_id.id, 'location_dest_id': dest.id,
                'moyan_order_id': self.id})
            moves |= move
            self.env['moyan.consumption'].sudo().create({'order_id': self.id, 'line_id': line.id,
                'bom_id': bom.id, 'bom_line_id': component.id, 'product_id': product.id,
                'quantity': qty, 'uom_id': product.uom_id.id, 'factor': factor, 'move_id': move.id,
                'basis': '%g porsi / hasil BOM %g; takaran komponen %g %s' % (line.quantity, bom.product_qty, component.product_qty, component.product_uom_id.name)})
        moves._action_confirm(merge=False)
        moves._action_assign()
        for move in moves:
            if float_compare(move.quantity, move.product_uom_qty, precision_rounding=move.product_uom.rounding) < 0:
                raise UserError('Stok %s tidak cukup di %s. Isi stok melalui penerimaan/opname lalu coba konfirmasi lagi.' % (move.product_id.display_name, self.location_id.display_name))
        moves.write({'picked': True})
        moves._action_done()
        if any(m.state != 'done' for m in moves):
            raise UserError('Mutasi belum selesai; pembayaran dibatalkan.')

    def action_print_receipt(self):
        self.ensure_one()
        self.check_access_rights('read')
        self.check_access_rule('read')
        if self.payment_status not in ('confirmed', 'paid'):
            raise UserError('Struk lunas hanya untuk pembayaran confirmed atau arsip legacy.')
        return self.env.ref('moyan_operations.report_receipt').report_action(self)

    def action_ready(self):
        role(self.env, 'checker', 'verifier')
        lock(self)
        for rec in self:
            if rec.state != 'paid' or not rec.line_ids or any(l.state != 'done' for l in rec.line_ids):
                raise UserError('Seluruh item Bar dan Kitchen harus selesai sebelum pager dipanggil manual.')
            rec._change({'state': 'ready'}, 'checker_ready_manual_pager')

    def action_deliver(self):
        role(self.env, 'service', 'checker')  # legacy combined Checker/Service remains compatible
        lock(self)
        for rec in self:
            if rec.state != 'ready':
                raise UserError('Pesanan belum diverifikasi Checker.')
            rec._change({'state': 'delivered', 'handed_at': fields.Datetime.now(), 'handed_by': self.env.uid}, 'order_delivered')


class OrderLine(models.Model):
    _name = 'moyan.order.line'
    _description = 'Item dan antrean produksi'
    _inherit = 'moyan.workflow'
    _rec_name = 'product_id'
    _protected = frozenset({'state', 'started_at', 'finished_at', 'bom_id', 'menu_name', 'recipe'})

    order_id = fields.Many2one('moyan.order', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    product_id = fields.Many2one('product.product', required=True, domain="[('moyan_kind','=','menu'),('moyan_available','=',True)]")
    pager = fields.Char(related='order_id.pager')
    order_state = fields.Selection(related='order_id.state', string='Status pesanan')
    station = fields.Selection([('bar', 'Bar'), ('kitchen', 'Kitchen')], required=True)
    quantity = fields.Float(default=1, required=True)
    uom_id = fields.Many2one('uom.uom', required=True, default=lambda self: self.env.ref('uom.product_uom_unit'))
    price = fields.Float(required=True)
    menu_name = fields.Char(readonly=True)
    bom_id = fields.Many2one('mrp.bom', readonly=True)
    recipe = fields.Text(readonly=True)
    subtotal = fields.Float(compute='_compute_subtotal', store=True)
    note = fields.Char()
    state = fields.Selection([('waiting', 'Menunggu'), ('preparing', 'Diproses'), ('done', 'Selesai')], default='waiting', required=True, readonly=True, string='Status item')
    started_at = fields.Datetime(readonly=True)
    finished_at = fields.Datetime(readonly=True)
    minutes = fields.Float(compute='_compute_minutes', store=True)

    @api.depends('quantity', 'price')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.quantity * rec.price

    @api.depends('started_at', 'finished_at')
    def _compute_minutes(self):
        for rec in self:
            rec.minutes = (rec.finished_at - rec.started_at).total_seconds() / 60 if rec.finished_at and rec.started_at else 0

    @api.onchange('product_id')
    def _onchange_product(self):
        if self.product_id:
            self.price = self.product_id.lst_price
            self.station = self.product_id.moyan_station
            self.uom_id = self.product_id.uom_id

    def _validate_menu(self):
        for rec in self:
            p = rec.product_id
            if not p.active or p.moyan_kind != 'menu' or not p.moyan_available or not p.moyan_station:
                raise ValidationError('Menu tidak aktif/tersedia atau stasiun belum diisi.')
            if p.company_id and p.company_id != rec.company_id:
                raise ValidationError('Company menu tidak sesuai.')
            if not math.isfinite(rec.quantity) or rec.quantity <= 0 or not math.isfinite(rec.price) or rec.price < 0:
                raise ValidationError('Jumlah harus positif; harga harus nonnegatif dan berhingga.')
            if rec.uom_id != p.uom_id or rec.station != p.moyan_station:
                raise ValidationError('Satuan dan stasiun harus sesuai master menu.')
            if not self.env['mrp.bom'].sudo()._bom_find(p, company_id=rec.company_id.id)[p]:
                raise ValidationError('Buat dan aktifkan BOM menu terlebih dahulu.')

    @api.model_create_multi
    def create(self, vals_list):
        role(self.env, 'cashier')
        prepared = []
        for values in vals_list:
            vals = dict(values)
            if not self.env.su and vals.get('state') == 'waiting':
                vals.pop('state')
            order = self.env['moyan.order'].browse(vals.get('order_id'))
            order.check_access_rule('read')
            if not self.env.su:
                lock(order)
            if not self.env.su and (order.state != 'draft' or order.payment_id):
                raise UserError('Pesanan lunas terkunci.')
            p = self.env['product.product'].browse(vals.get('product_id'))
            if not self.env.su and (not p.active or p.moyan_kind != 'menu' or not p.moyan_available or not p.moyan_station):
                raise ValidationError('Pilih menu aktif dan tersedia dengan stasiun penyiapan yang valid.')
            for key, value in [('price', p.lst_price), ('station', p.moyan_station), ('uom_id', p.uom_id.id)]:
                if not self.env.su and key in vals and vals[key] != value:
                    raise ValidationError('Harga, stasiun, dan satuan berasal dari master menu.')
                vals.setdefault(key, value)
            prepared.append(vals)
        records = super().create(prepared)
        if not self.env.su:
            records._validate_menu()
        return records

    def write(self, vals):
        if not self.env.su:
            role(self.env, 'cashier')
            lock(self.order_id)
            if any(r.order_state != 'draft' for r in self):
                raise UserError('Item lunas terkunci.')
            if any(r.order_id.payment_id for r in self):
                raise UserError('Item terkunci setelah permintaan pembayaran.')
            if 'order_id' in vals:
                raise AccessError('Item tidak boleh dipindahkan ke pesanan lain.')
            if {'price', 'station', 'uom_id'}.intersection(vals) and 'product_id' not in vals:
                raise AccessError('Pilih ulang produk untuk memperbarui harga/stasiun/satuan.')
            if 'product_id' in vals:
                p = self.env['product.product'].browse(vals['product_id'])
                vals = dict(vals, price=p.lst_price, station=p.moyan_station, uom_id=p.uom_id.id)
        result = super().write(vals)
        if not self.env.su:
            self._validate_menu()
        return result

    def unlink(self):
        role(self.env, 'cashier')
        lock(self.order_id)
        if any(r.order_state != 'draft' or r.order_id.payment_id for r in self):
            raise UserError('Item lunas tidak dapat dihapus.')
        return super().unlink()

    def _production_role(self):
        for rec in self:
            role(self.env, 'production', rec.station)  # old combined production group stays supported

    def action_start(self):
        self._production_role()
        lock(self)
        for rec in self:
            if rec.order_state != 'paid' or rec.state != 'waiting':
                raise UserError('Hanya item pesanan lunas yang menunggu dapat dimulai.')
            rec._change({'state': 'preparing', 'started_at': fields.Datetime.now()}, 'production_started')

    def action_done(self):
        self._production_role()
        lock(self)
        for rec in self:
            if rec.order_state != 'paid' or rec.state != 'preparing':
                raise UserError('Mulai penyiapan terlebih dahulu.')
            rec._change({'state': 'done', 'finished_at': fields.Datetime.now()}, 'production_finished')


class Payment(models.Model):
    _name = 'moyan.payment'
    _description = 'Pembayaran kasir (elektronik SIMULASI)'
    _inherit = 'moyan.workflow'
    _protected = frozenset({'order_id', 'amount', 'method', 'reference', 'state', 'confirmed_at', 'confirmed_by'})

    order_id = fields.Many2one('moyan.order', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    amount = fields.Float(required=True)
    method = fields.Selection(related='order_id.payment_method', store=True)
    reference = fields.Char(required=True)
    state = fields.Selection([('pending', 'Pending'), ('failed', 'Failed'), ('confirmed', 'Confirmed')], default='pending', required=True)
    confirmed_at = fields.Datetime(readonly=True)
    confirmed_by = fields.Many2one('res.users', readonly=True)
    _sql_constraints = [('one_payment', 'unique(order_id)', 'Satu pesanan hanya memiliki satu pembayaran.'),
                        ('reference_unique', 'unique(company_id, reference)', 'Referensi pembayaran harus unik.')]


class Consumption(models.Model):
    _name = 'moyan.consumption'
    _description = 'Jejak perhitungan konsumsi BOM'
    _inherit = 'moyan.workflow'
    _protected = frozenset({'order_id', 'line_id', 'bom_id', 'bom_line_id', 'product_id', 'quantity', 'uom_id', 'factor', 'move_id', 'basis'})

    order_id = fields.Many2one('moyan.order', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    line_id = fields.Many2one('moyan.order.line', required=True, ondelete='restrict')
    bom_id = fields.Many2one('mrp.bom', ondelete='restrict')
    bom_line_id = fields.Many2one('mrp.bom.line', ondelete='restrict')
    product_id = fields.Many2one('product.product', required=True, ondelete='restrict')
    quantity = fields.Float(required=True, digits='Product Unit of Measure')
    uom_id = fields.Many2one('uom.uom', required=True)
    factor = fields.Float()
    basis = fields.Text()
    move_id = fields.Many2one('stock.move', required=True, ondelete='restrict')
    _sql_constraints = [('move_once', 'unique(move_id)', 'Mutasi sudah ditautkan.')]
