from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .workflow import role, lock


class PurchaseRequest(models.Model):
    _name = 'moyan.pr'
    _description = 'Permintaan pembelian Kopi Moyan'
    _inherit = ['mail.thread', 'moyan.workflow']
    _protected = frozenset({'state', 'po_id'})

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    location_id = fields.Many2one('stock.location', required=True,
        default=lambda self: self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1).lot_stock_id)
    orderpoint_id = fields.Many2one('stock.warehouse.orderpoint')
    product_id = fields.Many2one('product.product', required=True)
    quantity = fields.Float(default=10, required=True)
    uom_id = fields.Many2one(related='product_id.uom_po_id')
    stock = fields.Float(compute='_compute_stock')
    # Old numeric field retained for external XML and history; operational threshold
    # comes exclusively from native orderpoint (one per material/location/company).
    threshold = fields.Float(default=8, string='Ambang legacy (arsip)')
    active_threshold = fields.Float(related='orderpoint_id.product_min_qty')
    vendor_id = fields.Many2one('res.partner', required=True)
    unit_price = fields.Float(required=True)
    lead_days = fields.Integer(default=2)
    budget = fields.Float()
    estimated_total = fields.Float(compute='_compute_total')
    state = fields.Selection([('draft', 'Draft'), ('manager', 'Menunggu Store Manager'),
        ('finance', 'Verifikasi Finance'), ('approved', 'Disetujui lengkap'),
        ('rfq', 'RFQ dibuat'), ('po', 'PO dikonfirmasi'), ('rejected', 'Ditolak')], default='draft', required=True, readonly=True, tracking=True)
    decision = fields.Text()
    po_id = fields.Many2one('purchase.order', readonly=True, ondelete='restrict')
    fulfillment = fields.Selection([('none', 'Belum diterima'), ('partial', 'Sebagian'), ('complete', 'Lengkap')], compute='_compute_fulfillment')
    simulation = fields.Char(default='Approval internal; RFQ/PO dan penerimaan menggunakan Purchase Community.', readonly=True)

    @api.depends('product_id', 'location_id')
    def _compute_stock(self):
        for rec in self:
            rec.stock = rec.product_id.with_context(location=rec.location_id.id).qty_available

    @api.depends('quantity', 'unit_price', 'product_id.supplier_taxes_id',
        'product_id.supplier_taxes_id.amount', 'product_id.supplier_taxes_id.price_include',
        'company_id', 'vendor_id', 'vendor_id.property_account_position_id')
    def _compute_total(self):
        for rec in self:
            taxes = rec.product_id.supplier_taxes_id.filtered(lambda tax: tax.company_id == rec.company_id)
            fiscal_position = rec.vendor_id.with_company(rec.company_id).property_account_position_id
            if fiscal_position:
                taxes = fiscal_position.map_tax(taxes)
            rec.estimated_total = taxes.compute_all(rec.unit_price, currency=rec.company_id.currency_id,
                quantity=rec.quantity, product=rec.product_id, partner=rec.vendor_id)['total_included']

    @api.depends('po_id.order_line.qty_received', 'po_id.order_line.product_qty')
    def _compute_fulfillment(self):
        for rec in self:
            lines = rec.po_id.order_line.filtered(lambda l: not l.display_type)
            rec.fulfillment = ('complete' if lines and all(l.qty_received >= l.product_qty for l in lines)
                else 'partial' if any(l.qty_received > 0 for l in lines) else 'none')

    @api.constrains('quantity', 'unit_price', 'budget', 'company_id', 'location_id', 'orderpoint_id', 'lead_days')
    def _check_values(self):
        import math
        for rec in self:
            if not all(math.isfinite(x) for x in (rec.quantity, rec.unit_price, rec.budget)) or rec.quantity <= 0 or min(rec.unit_price, rec.budget) < 0:
                raise ValidationError('Jumlah positif, harga/anggaran nonnegatif dan berhingga diperlukan.')
            if rec.lead_days < 0:
                raise ValidationError('Estimasi waktu kirim tidak boleh negatif.')
            if rec.company_id not in self.env.companies or rec.location_id.company_id != rec.company_id or rec.location_id.usage != 'internal':
                raise ValidationError('Company/lokasi PR tidak sesuai.')
            if rec.orderpoint_id and (rec.orderpoint_id.product_id != rec.product_id or rec.orderpoint_id.location_id != rec.location_id or rec.orderpoint_id.company_id != rec.company_id):
                raise ValidationError('Aturan stok tidak cocok dengan bahan/lokasi/company PR.')

    @api.model_create_multi
    def create(self, vals_list):
        role(self.env, 'warehouse')
        if not self.env.su and any(v.get('budget') for v in vals_list):
            raise AccessError('Hanya Finance menetapkan anggaran setelah review Manager.')
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if 'budget' in vals:
                role(self.env, 'finance')
                if any(r.state != 'finance' for r in self):
                    raise UserError('Anggaran hanya dapat ditetapkan pada tahap Finance.')
            if set(vals) - {'budget', 'decision', 'message_follower_ids'}:
                role(self.env, 'warehouse')
                if any(r.state != 'draft' for r in self):
                    raise UserError('Rincian PR yang telah diajukan terkunci.')
        return super().write(vals)

    def _transition(self, source, target, required_role):
        role(self.env, required_role)
        lock(self)
        for rec in self:
            if rec.state != source:
                raise UserError('Tahap persetujuan tidak sesuai.')
            rec._change({'state': target}, 'pr_' + target)

    def action_submit(self):
        self._transition('draft', 'manager', 'warehouse')

    def action_manager(self):
        self._transition('manager', 'finance', 'manager')

    def action_finance(self):
        role(self.env, 'finance')
        lock(self)
        for rec in self:
            if rec.state != 'finance' or rec.budget < rec.estimated_total:
                raise UserError('PR harus lolos Manager dan anggaran harus mencukupi estimasi biaya.')
            rec._change({'state': 'approved'}, 'pr_budget_approved')

    def action_reject(self):
        lock(self)
        for rec in self:
            role(self.env, 'manager' if rec.state == 'manager' else 'finance')
            if rec.state not in ('manager', 'finance') or not rec.decision:
                raise UserError('Isi alasan penolakan untuk PR yang sedang direview.')
            rec._change({'state': 'rejected'}, 'pr_rejected')

    def action_po(self):
        """Compatibility method name; now Warehouse creates an RFQ, not Finance."""
        role(self.env, 'warehouse')
        lock(self)
        for rec in self:
            if rec.po_id:
                continue
            if rec.state != 'approved':
                raise UserError('Selesaikan persetujuan Manager dan Finance sebelum membuat RFQ.')
            warehouse = self.env['stock.warehouse'].search([('company_id', '=', rec.company_id.id), ('lot_stock_id', '=', rec.location_id.id)], limit=1)
            if not warehouse:
                raise UserError('Pilih lokasi stok utama gudang agar tujuan penerimaan RFQ jelas.')
            with self.env.cr.savepoint():
                po = self.env['purchase.order'].with_company(rec.company_id).create({
                    'partner_id': rec.vendor_id.id, 'company_id': rec.company_id.id, 'origin': rec.name,
                    'moyan_pr_id': rec.id, 'currency_id': rec.company_id.currency_id.id,
                    'picking_type_id': warehouse.in_type_id.id,
                    'order_line': [(0, 0, {'product_id': rec.product_id.id, 'name': rec.product_id.name,
                        'product_qty': rec.quantity, 'product_uom': rec.uom_id.id, 'price_unit': rec.unit_price,
                        'date_planned': fields.Datetime.add(fields.Datetime.now(), days=rec.lead_days)})]})
                if po.amount_total > rec.budget:
                    raise UserError('Total RFQ termasuk pajak melebihi anggaran. Buat PR revisi dan ajukan persetujuan ulang.')
                rec._change({'po_id': po.id, 'state': 'rfq'}, 'pr_rfq_created')


class Incident(models.Model):
    _name = 'moyan.incident'
    _description = 'Laporan insiden manual (terpisah dari audit otomatis)'
    _inherit = ['mail.thread', 'moyan.workflow']
    _protected = frozenset({'state', 'occurred_at'})

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True)
    occurred_at = fields.Datetime(default=fields.Datetime.now, readonly=True)
    actor = fields.Char(string='Pelapor / konteks', required=True)
    activity = fields.Text(required=True)
    follow_up = fields.Text(tracking=True)
    state = fields.Selection([('open', 'Terbuka'), ('closed', 'Ditangani')], default='open', readonly=True, tracking=True)
    notice = fields.Char(default='Laporan manual. Audit otomatis ada pada menu Audit Sistem.', readonly=True)

    def action_close(self):
        role(self.env, 'consultant')
        lock(self)
        for rec in self:
            if rec.state != 'open' or not rec.follow_up:
                raise UserError('Isi tindak lanjut untuk insiden terbuka.')
            rec._change({'state': 'closed'}, 'incident_closed')
