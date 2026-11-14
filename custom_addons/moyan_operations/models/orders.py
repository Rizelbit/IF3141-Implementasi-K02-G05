from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


def require_role(env, *roles):
    if not env.su and not any(env.user.has_group('moyan_operations.group_' + r) for r in roles):
        raise AccessError('Peran Kopi Moyan tidak mengizinkan aksi ini.')


class Order(models.Model):
    _name = 'moyan.order'
    _description = 'Prototype kasir Kopi Moyan (bukan POS native)'
    _inherit = ['mail.thread']
    _order = 'ordered_at desc, id desc'

    name = fields.Char(required=True)
    notice = fields.Char(default='PROTOTYPE backend — pembayaran simulasi; pager dipanggil manual oleh Checker.', readonly=True)
    pager = fields.Char(string='Nomor pager', required=True)
    ordered_at = fields.Datetime(default=fields.Datetime.now, required=True)
    state = fields.Selection([('draft', 'Belum dibayar'), ('paid', 'Lunas simulasi'),
                              ('ready', 'Siap diambil'), ('delivered', 'Diserahkan')], default='draft', required=True, tracking=True)
    payment_method = fields.Selection([('cash', 'Tunai simulasi'), ('qris', 'QRIS simulasi'), ('debit', 'Debit simulasi')], default='qris', required=True)
    payment_status = fields.Selection([('pending', 'Tertunda'), ('failed', 'Gagal'), ('paid', 'Lunas simulasi')], default='pending', required=True, tracking=True)
    payment_ref = fields.Char(string='Referensi simulasi')
    amount_tendered = fields.Float(string='Nominal pembayaran')
    total = fields.Float(compute='_compute_total', store=True, string='Total (IDR)')
    line_ids = fields.One2many('moyan.order.line', 'order_id', string='Item pesanan')
    receipt = fields.Text(compute='_compute_receipt', string='Struk simulasi')
    handed_at = fields.Datetime(readonly=True)

    @api.depends('line_ids.subtotal')
    def _compute_total(self):
        for rec in self:
            rec.total = sum(rec.line_ids.mapped('subtotal'))

    @api.depends('payment_status', 'state', 'name', 'pager', 'line_ids.subtotal', 'payment_ref')
    def _compute_receipt(self):
        for rec in self:
            rec.receipt = ('KOPI MOYAN — STRUK SIMULASI\n%s | Pager %s\n%s\nTOTAL IDR %.0f\nLUNAS SIMULASI | %s' % (
                rec.name, rec.pager, '\n'.join('%s x %g = %.0f' % (l.product_id.name, l.quantity, l.subtotal) for l in rec.line_ids), rec.total, rec.payment_ref or '-')) if rec.payment_status == 'paid' else 'Belum ada struk lunas: pembayaran tertunda/gagal.'

    def action_pay(self):
        require_role(self.env, 'cashier')
        for rec in self:
            if rec.state != 'draft' or not rec.line_ids or rec.total <= 0 or rec.amount_tendered < rec.total:
                raise UserError('Isi item dan nominal minimal total; hanya pesanan belum dibayar dapat dilunasi.')
            rec._guarded_write({'payment_status': 'paid', 'state': 'paid', 'payment_ref': 'SIM-' + rec.name})

    def action_failed(self):
        require_role(self.env, 'cashier')
        for rec in self:
            if rec.state != 'draft':
                raise UserError('Pesanan telah dibayar.')
            rec._guarded_write({'payment_status': 'failed'})

    def action_ready(self):
        require_role(self.env, 'checker')
        for rec in self:
            if rec.state != 'paid' or not rec.line_ids or any(l.state != 'done' for l in rec.line_ids):
                raise UserError('Semua item Bar/Kitchen harus selesai dan pembayaran lunas.')
            rec._guarded_write({'state': 'ready'})

    def action_deliver(self):
        require_role(self.env, 'checker')
        for rec in self:
            if rec.state != 'ready':
                raise UserError('Verifikasi kelengkapan sebelum menyerahkan pesanan.')
            rec._guarded_write({'state': 'delivered', 'handed_at': fields.Datetime.now()})

    def write(self, vals):
        details = {'name', 'ordered_at', 'pager', 'line_ids', 'amount_tendered', 'payment_method'}
        if details & vals.keys() and not self.env.su:
            require_role(self.env, 'cashier')
        if details & vals.keys() and any(r.state != 'draft' for r in self):
            raise UserError('Detail pesanan lunas tidak dapat diubah.')
        # State changes are only accepted through guarded actions, not RPC write.
        if {'state', 'payment_status', 'payment_ref', 'handed_at'} & vals.keys() and not self.env.su:
            raise AccessError('Status hanya dapat diubah melalui aksi prototype.')
        return super().write(vals)

    def _guarded_write(self, vals):
        # Access rights are checked before elevation; actions validate role and transition.
        self.check_access_rights('write')
        self.check_access_rule('write')
        return self.sudo().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            require_role(self.env, 'cashier')
            if any(v.get('state', 'draft') != 'draft' or v.get('payment_status', 'pending') != 'pending' for v in vals_list):
                raise AccessError('Pesanan baru harus belum dibayar.')
        return super().create(vals_list)


class OrderLine(models.Model):
    _name = 'moyan.order.line'
    _description = 'Antrean produksi prototype'
    _rec_name = 'product_id'

    order_id = fields.Many2one('moyan.order', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', required=True)
    pager = fields.Char(related='order_id.pager')
    order_state = fields.Selection(related='order_id.state', string='Status pesanan')
    station = fields.Selection([('bar', 'Bar'), ('kitchen', 'Kitchen')], required=True)
    quantity = fields.Float(default=1, required=True)
    price = fields.Float(required=True, string='Harga (IDR)')
    subtotal = fields.Float(compute='_compute_subtotal', store=True)
    note = fields.Char(string='Catatan')
    state = fields.Selection([('waiting', 'Menunggu'), ('preparing', 'Diproses'), ('done', 'Selesai')], default='waiting', required=True)
    started_at = fields.Datetime(readonly=True)
    finished_at = fields.Datetime(readonly=True)
    minutes = fields.Float(compute='_compute_minutes', store=True, string='Menit penyiapan')

    @api.depends('quantity', 'price')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.quantity * rec.price

    @api.depends('started_at', 'finished_at')
    def _compute_minutes(self):
        for rec in self:
            rec.minutes = (rec.finished_at - rec.started_at).total_seconds() / 60 if rec.finished_at and rec.started_at else 0

    @api.constrains('quantity', 'price')
    def _check_amount(self):
        for rec in self:
            if rec.quantity <= 0 or rec.price < 0:
                raise ValidationError('Jumlah harus positif dan harga tidak negatif.')

    def action_start(self):
        require_role(self.env, 'production')
        for rec in self:
            if rec.order_state != 'paid' or rec.state != 'waiting':
                raise UserError('Hanya item lunas yang menunggu dapat diproses.')
            rec._progress({'state': 'preparing', 'started_at': fields.Datetime.now()})

    def action_done(self):
        require_role(self.env, 'production')
        for rec in self:
            if rec.state != 'preparing':
                raise UserError('Mulai penyiapan terlebih dahulu.')
            rec._progress({'state': 'done', 'finished_at': fields.Datetime.now()})

    def _progress(self, vals):
        self.check_access_rights('write')
        self.check_access_rule('write')
        return self.sudo().write(vals)

    def write(self, vals):
        if not self.env.su:
            if {'state', 'started_at', 'finished_at'} & vals.keys():
                raise AccessError('Gunakan tombol antrean untuk mengubah status.')
            require_role(self.env, 'cashier')
            if any(r.order_state != 'draft' for r in self):
                raise UserError('Item pesanan lunas terkunci.')
        return super().write(vals)

    def unlink(self):
        if any(r.order_state != 'draft' for r in self):
            raise UserError('Item lunas tidak dapat dihapus.')
        return super().unlink()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            require_role(self.env, 'cashier')
            for vals in vals_list:
                if self.env['moyan.order'].browse(vals.get('order_id')).state != 'draft' or vals.get('state', 'waiting') != 'waiting':
                    raise UserError('Item baru hanya untuk pesanan belum dibayar.')
        return super().create(vals_list)
