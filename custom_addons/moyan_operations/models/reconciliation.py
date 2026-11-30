from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from .workflow import role, lock


class Reconciliation(models.Model):
    _name = 'moyan.reconciliation'
    _description = 'Rekonsiliasi pembanding sintetis'
    _inherit = 'moyan.workflow'
    _protected = frozenset({'state', 'payment_id', 'checked_at', 'checked_by'})

    name = fields.Char(required=True, string='Referensi pembanding')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    order_id = fields.Many2one('moyan.order', string='Pesanan legacy (arsip)')
    payment_id = fields.Many2one('moyan.payment', readonly=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    method = fields.Selection([('qris', 'QRIS SIMULASI'), ('debit', 'Debit SIMULASI')], default='qris', required=True)
    pos_amount = fields.Float(compute='_compute_values', store=True)
    external_amount = fields.Float(required=True)
    difference = fields.Float(compute='_compute_values', store=True)
    state = fields.Selection([('draft', 'Perlu diperiksa'), ('matched', 'Cocok'), ('difference', 'Selisih'),
        ('duplicate', 'Referensi duplikat'), ('missing', 'Referensi tidak ditemukan')], default='draft', readonly=True)
    checked_at = fields.Datetime(readonly=True)
    checked_by = fields.Many2one('res.users', readonly=True)
    note = fields.Text(default='Pembanding sintetis. Tidak ada koneksi bank/QRIS/EDC.')

    @api.constrains('external_amount')
    def _check_amount(self):
        import math
        if any(not math.isfinite(r.external_amount) or r.external_amount < 0 for r in self):
            raise ValidationError('Nominal pembanding harus nonnegatif dan berhingga.')

    @api.depends('payment_id.amount', 'external_amount')
    def _compute_values(self):
        for rec in self:
            rec.pos_amount = rec.payment_id.amount
            rec.difference = rec.external_amount - rec.pos_amount

    def action_compare(self):
        role(self.env, 'finance')
        lock(self)
        for rec in self:
            payments = self.env['moyan.payment'].search([('company_id', '=', rec.company_id.id), ('reference', '=', rec.name), ('state', '=', 'confirmed')])
            duplicates = self.search_count([('company_id', '=', rec.company_id.id), ('name', '=', rec.name)]) > 1
            state = 'duplicate' if duplicates or len(payments) > 1 else 'missing' if not payments else 'difference'
            if len(payments) == 1 and not duplicates:
                payment_date = fields.Datetime.context_timestamp(rec, payments.confirmed_at).date()
                if abs(payments.amount - rec.external_amount) < rec.company_id.currency_id.rounding / 2 and payments.method == rec.method and payment_date == rec.date:
                    state = 'matched'
            rec._change({'payment_id': payments.id if len(payments) == 1 else False,
                'state': state, 'checked_at': fields.Datetime.now(), 'checked_by': self.env.uid}, 'reconciliation_checked')

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._invalidate_peers()
        return records

    def _invalidate_peers(self):
        for rec in self:
            peers = self.sudo().search([('company_id', '=', rec.company_id.id), ('name', '=', rec.name)])
            peers.sudo().write({'state': 'draft', 'payment_id': False, 'checked_at': False, 'checked_by': False})

    def write(self, vals):
        inputs = {'name', 'date', 'method', 'external_amount', 'company_id', 'order_id'}
        if not self.env.su:
            role(self.env, 'finance')
            if self._protected.intersection(vals):
                raise AccessError('Hasil rekonsiliasi hanya diubah oleh workflow pencocokan.')
        if inputs.intersection(vals):
            self._invalidate_peers()
        result = super().write(vals)
        if inputs.intersection(vals):
            self._invalidate_peers()
        return result
