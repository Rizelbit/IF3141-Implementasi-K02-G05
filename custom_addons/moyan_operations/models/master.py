from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from .workflow import role, lock


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    moyan_kind = fields.Selection([('menu', 'Menu'), ('ingredient', 'Bahan')], string='Jenis Kopi Moyan')
    moyan_station = fields.Selection([('bar', 'Bar'), ('kitchen', 'Kitchen')], string='Stasiun penyiapan')
    moyan_available = fields.Boolean(string='Tersedia di menu', default=True)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    moyan_pr_id = fields.Many2one('moyan.pr', string='PR Kopi Moyan', readonly=True)

    _sql_constraints = [('moyan_pr_once', 'unique(moyan_pr_id)', 'Satu PR hanya dapat menghasilkan satu RFQ/PO.')]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('moyan_pr_id'):
                role(self.env, 'warehouse')
                pr = self.env['moyan.pr'].browse(vals['moyan_pr_id'])
                lock(pr)
                if not self.env.su and (pr.state != 'approved' or pr.po_id or pr.company_id.id != vals.get('company_id', self.env.company.id)):
                    raise UserError('RFQ harus berasal dari PR disetujui lengkap tanpa dokumen pembelian lain.')
                if not self.env.su:
                    commands = vals.get('order_line', [])
                    expected = {'product_id': pr.product_id.id, 'product_qty': pr.quantity,
                        'product_uom': pr.uom_id.id, 'price_unit': pr.unit_price}
                    if vals.get('partner_id') != pr.vendor_id.id or len(commands) != 1 or commands[0][0] != 0 or any(commands[0][2].get(k) != v for k, v in expected.items()):
                        raise UserError('Pemasok dan rincian RFQ harus persis sesuai PR yang disetujui.')
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and 'moyan_pr_id' in vals:
            raise AccessError('Relasi PR tidak dapat diubah langsung.')
        if not self.env.su and any(r.moyan_pr_id for r in self) and {'partner_id','company_id','order_line','currency_id','picking_type_id'}.intersection(vals):
            raise AccessError('Pemasok, company, lokasi tujuan dan rincian RFQ terkait PR terkunci.')
        if not self.env.su and any(r.moyan_pr_id for r in self) and 'state' in vals:
            role(self.env, 'warehouse')
            # Native workflow needs this write. Confirm/cancel actions enforce
            # role and approved relationship; arbitrary RPC state is not allowed.
            raise AccessError('Gunakan tombol konfirmasi/cancel native untuk PO terkait PR.')
        return super().write(vals)

    def button_confirm(self):
        self.check_access_rights('write')
        self.check_access_rule('write')
        linked = self.filtered('moyan_pr_id')
        role(self.env, 'warehouse') if linked else None
        for po in linked:
            lock(po.moyan_pr_id)
            if po.moyan_pr_id.po_id != po or po.moyan_pr_id.state not in ('rfq', 'po', 'approved'):
                raise UserError('Hubungan atau persetujuan PR belum sah.')
        # Elevation is limited to the native state transition after checks.
        result = super(PurchaseOrder, self.sudo()).button_confirm() if linked else super().button_confirm()
        for po in linked:
            if po.state in ('purchase', 'done'):
                po.moyan_pr_id._change({'state': 'po'}, 'purchase_order_confirmed')
        return result

    def button_cancel(self):
        linked = self.filtered('moyan_pr_id')
        if linked:
            role(self.env, 'warehouse')
            self.check_access_rights('write')
            self.check_access_rule('write')
            return super(PurchaseOrder, self.sudo()).button_cancel()
        return super().button_cancel()


class PurchaseLine(models.Model):
    _inherit = 'purchase.order.line'

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                order = self.env['purchase.order'].browse(vals.get('order_id'))
                if order.moyan_pr_id and (order.moyan_pr_id.po_id or order.order_line):
                    raise AccessError('RFQ terkait PR hanya boleh memuat rincian yang disetujui.')
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and {'product_id', 'product_qty', 'product_uom', 'price_unit', 'order_id', 'taxes_id'}.intersection(vals) and any(l.order_id.moyan_pr_id for l in self):
            raise AccessError('Rincian RFQ dari PR terkunci pada persetujuan; buat PR revisi untuk perubahan kebutuhan.')
        return super().write(vals)

    def unlink(self):
        if not self.env.su and any(l.order_id.moyan_pr_id for l in self):
            raise AccessError('Baris RFQ terkait PR tidak dapat dihapus.')
        return super().unlink()
