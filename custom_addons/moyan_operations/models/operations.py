from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .orders import require_role


class PurchaseRequest(models.Model):
    _name = 'moyan.pr'
    _description = 'Permintaan pembelian Kopi Moyan'
    _inherit = ['mail.thread']

    name = fields.Char(required=True)
    product_id = fields.Many2one('product.product', required=True)
    quantity = fields.Float(default=10, required=True)
    uom_id = fields.Many2one(related='product_id.uom_po_id')
    stock = fields.Float(related='product_id.qty_available', string='Saldo sistem')
    threshold = fields.Float(string='Ambang pemesanan', default=8)
    vendor_id = fields.Many2one('res.partner', required=True)
    unit_price = fields.Float(required=True, string='Estimasi harga satuan')
    budget = fields.Float(string='Anggaran disetujui')
    estimated_total = fields.Float(compute='_compute_total', string='Estimasi total')
    state = fields.Selection([('draft', 'Draft'), ('manager', 'Menunggu Store Manager'), ('finance', 'Verifikasi Finance'), ('approved', 'PO terbit'), ('rejected', 'Ditolak')], default='draft', required=True, tracking=True)
    decision = fields.Text(string='Catatan keputusan')
    po_id = fields.Many2one('purchase.order', readonly=True)
    simulation = fields.Char(default='PROTOTYPE approval; PO menggunakan Purchase Community. Hanya data sintetis untuk fixture.', readonly=True)

    @api.depends('quantity', 'unit_price')
    def _compute_total(self):
        for rec in self:
            rec.estimated_total = rec.quantity * rec.unit_price

    @api.constrains('quantity', 'unit_price', 'budget')
    def _check_amount(self):
        for rec in self:
            if rec.quantity <= 0 or rec.unit_price < 0 or rec.budget < 0:
                raise ValidationError('Jumlah harus positif; harga dan anggaran tidak negatif.')

    def _move(self, source, target, role):
        require_role(self.env, role)
        for rec in self:
            if rec.state != source:
                raise UserError('Tahap persetujuan tidak sesuai.')
        self._status_write({'state': target})

    def _status_write(self, vals):
        self.check_access_rights('write')
        self.check_access_rule('write')
        return self.sudo().write(vals)

    def action_submit(self):
        self._move('draft', 'manager', 'warehouse')

    def action_manager(self):
        self._move('manager', 'finance', 'manager')

    def action_reject(self):
        for rec in self:
            require_role(self.env, 'manager' if rec.state == 'manager' else 'finance')
            if rec.state not in ('manager', 'finance') or not rec.decision:
                raise UserError('Isi alasan penolakan pada PR yang menunggu persetujuan.')
        self._status_write({'state': 'rejected'})

    def action_po(self):
        require_role(self.env, 'finance')
        for rec in self:
            if rec.state != 'finance' or rec.po_id or rec.budget < rec.estimated_total:
                raise UserError('PR harus lolos Store Manager dan anggaran mencukupi; PO hanya dibuat sekali.')
            po = self.env['purchase.order'].create({
                'partner_id': rec.vendor_id.id, 'origin': rec.name, 'moyan_pr_id': rec.id,
                'currency_id': self.env.ref('base.IDR').id,
                'order_line': [(0, 0, {'product_id': rec.product_id.id, 'name': rec.product_id.name,
                    'product_qty': rec.quantity, 'product_uom': rec.uom_id.id,
                    'price_unit': rec.unit_price, 'date_planned': fields.Datetime.now()})]})
            rec._status_write({'po_id': po.id, 'state': 'approved'})

    def write(self, vals):
        if not self.env.su:
            if {'state', 'po_id'} & vals.keys():
                raise AccessError('Gunakan aksi persetujuan untuk mengubah status/PO.')
            if 'budget' in vals:
                require_role(self.env, 'finance')
            if set(vals) - {'budget', 'decision', 'message_follower_ids'} and any(r.state != 'draft' for r in self):
                raise UserError('Rincian PR yang diajukan terkunci.')
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            require_role(self.env, 'warehouse')
            if any(v.get('state', 'draft') != 'draft' or v.get('po_id') for v in vals_list):
                raise AccessError('PR baru harus draft tanpa PO.')
        return super().create(vals_list)


class ImportBatch(models.Model):
    _name = 'moyan.import'
    _description = 'Prototype impor sintetis (bukan koneksi ESB)'

    name = fields.Char(required=True)
    kind = fields.Selection([('menu', 'Menu sintetis'), ('opening', 'Saldo opname sintetis')], required=True, default='menu')
    payload = fields.Text(string='CSV sintetis: nama;nilai', required=True)
    preview = fields.Text(readonly=True, string='Hasil validasi / hasil simulasi')
    state = fields.Selection([('draft', 'Draft'), ('valid', 'Valid'), ('invalid', 'Tidak valid'), ('done', 'Simulasi selesai')], default='draft', readonly=True)

    def _parse(self):
        self.ensure_one()
        rows = []
        for line in (self.payload or '').splitlines():
            name, value = line.split(';')
            number = float(value)
            if not name.strip() or number < 0:
                raise ValueError('Nama kosong atau nilai negatif')
            rows.append((name.strip(), number))
        if not rows:
            raise ValueError('CSV kosong')
        return rows

    def action_validate(self):
        require_role(self.env, 'warehouse')
        for rec in self:
            if rec.state == 'done':
                raise UserError('Batch telah selesai.')
            try:
                rows = rec._parse()
                rec.write({'state': 'valid', 'preview': '\n'.join('%s: %g' % row for row in rows)})
            except (ValueError, TypeError):
                rec.write({'state': 'invalid', 'preview': 'Format salah: setiap baris harus nama;nilai nonnegatif.'})

    def action_apply(self):
        require_role(self.env, 'warehouse')
        for rec in self:
            if rec.state != 'valid':
                raise UserError('Validasi terlebih dahulu.')
            rows = rec._parse()
            rec.write({'state': 'done', 'preview': rec.preview + '\nSIMULASI: %d baris diproses di batch ini. Tidak mengubah produk atau stok nyata.' % len(rows)})

    def write(self, vals):
        if {'payload', 'kind'} & vals.keys():
            if any(r.state == 'done' for r in self):
                raise UserError('Batch selesai terkunci; buat batch baru.')
            vals.update(state='draft', preview=False)
        return super().write(vals)


class Reconciliation(models.Model):
    _name = 'moyan.reconciliation'
    _description = 'Rekonsiliasi nontunai simulasi'

    name = fields.Char(required=True, string='Referensi simulasi')
    order_id = fields.Many2one('moyan.order', required=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    pos_amount = fields.Float(related='order_id.total', string='Nominal prototype kasir')
    external_amount = fields.Float(string='Nominal pembanding sintetis')
    difference = fields.Float(compute='_compute_difference', store=True, string='Selisih')
    state = fields.Selection([('draft', 'Belum diperiksa'), ('matched', 'Cocok'), ('difference', 'Selisih')], default='draft', readonly=True)
    note = fields.Text(default='SIMULASI — tanpa koneksi bank/QRIS/EDC. Pembanding dimasukkan manual.')

    @api.depends('pos_amount', 'external_amount')
    def _compute_difference(self):
        for rec in self:
            rec.difference = rec.external_amount - rec.pos_amount

    def action_compare(self):
        require_role(self.env, 'finance')
        for rec in self:
            if rec.order_id.payment_status != 'paid' or rec.order_id.payment_method == 'cash':
                raise UserError('Pilih transaksi nontunai lunas simulasi.')
            rec.state = 'matched' if abs(rec.difference) < 0.01 else 'difference'

    def write(self, vals):
        if {'order_id', 'external_amount'} & vals.keys():
            vals['state'] = 'draft'
        return super().write(vals)


class Incident(models.Model):
    _name = 'moyan.incident'
    _description = 'Insiden dan audit prototype (bukan audit menyeluruh)'
    _inherit = ['mail.thread']

    name = fields.Char(required=True)
    occurred_at = fields.Datetime(default=fields.Datetime.now, required=True)
    actor = fields.Char(required=True, string='Aktor / peran sintetis')
    activity = fields.Text(required=True)
    follow_up = fields.Text(string='Tindak lanjut', tracking=True)
    state = fields.Selection([('open', 'Terbuka'), ('closed', 'Ditangani')], default='open', tracking=True)
    notice = fields.Char(default='PROTOTYPE insiden; fixture audit sintetis, bukan log audit seluruh sistem.', readonly=True)

    def action_close(self):
        require_role(self.env, 'consultant')
        for rec in self:
            if rec.state != 'open' or not rec.follow_up:
                raise UserError('Isi tindak lanjut untuk insiden terbuka.')
            rec.state = 'closed'
