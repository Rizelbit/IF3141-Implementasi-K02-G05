import json
from datetime import datetime, timezone

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from .csv_contract import parse_csv, digest
from .workflow import role, lock


class ImportBatch(models.Model):
    _name = 'moyan.import'
    _description = 'Impor CSV dengan preview dan apply atomik'
    _inherit = 'moyan.workflow'
    _protected = frozenset({'state', 'preview', 'validated_hash', 'applied_at', 'applied_by'})

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    source = fields.Char(required=True, default='synthetic', string='Sistem sumber')
    kind = fields.Selection([('menu', 'Menu'), ('opening', 'Saldo awal'), ('history', 'Arsip historis'), ('reconciliation', 'Pembanding pembayaran sintetis')], required=True, default='menu')
    location_id = fields.Many2one('stock.location', string='Lokasi saldo awal')
    payload = fields.Text(required=True, string='CSV (header wajib)')
    preview = fields.Text(readonly=True)
    validated_hash = fields.Char(readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('valid', 'Valid'), ('invalid', 'Tidak valid'), ('done', 'Diterapkan')], default='draft', readonly=True)
    applied_at = fields.Datetime(readonly=True)
    applied_by = fields.Many2one('res.users', readonly=True)

    def _require(self):
        for rec in self:
            role(self.env, 'finance' if rec.kind == 'reconciliation' else 'warehouse')
            if rec.company_id not in self.env.companies:
                raise UserError('Company impor tidak diizinkan.')

    def _fingerprint(self):
        return digest([self.payload, self.source, self.kind, self.company_id.id, self.location_id.id])

    def _rows(self):
        self.ensure_one()
        rows = parse_csv(self.payload, self.kind)
        seen_codes = set()
        for row in rows:
            existing = self.env['moyan.import.item'].sudo().search([('company_id', '=', self.company_id.id), ('source', '=', self.source), ('kind', '=', self.kind), ('source_id', '=', row['source_id'])], limit=1)
            signature = digest({k: v for k, v in row.items() if k != '_line'})
            if existing and existing.signature != signature:
                raise ValueError('Baris %s: identitas sumber sudah dipakai dengan isi berbeda; koreksi harus melalui batch/kode sumber baru.' % row['_line'])
            if self.kind == 'menu':
                unit = self.env.ref(row['uom_xmlid'], raise_if_not_found=False)
                if not unit or unit._name != 'uom.uom':
                    raise ValueError('Baris %s: satuan XML ID tidak ditemukan' % row['_line'])
                if not existing and self.env['product.product'].search_count([('default_code', '=', row['code'])]):
                    raise ValueError('Kode produk sudah ada; impor tidak menimpa master yang ada.')
            elif self.kind == 'opening':
                if not self.location_id or self.location_id.company_id != self.company_id or self.location_id.usage != 'internal':
                    raise ValueError('Pilih lokasi internal company untuk saldo awal')
                product = self.env['product.product'].search([('default_code', '=', row['product_code']), ('moyan_kind', '=', 'ingredient')])
                if len(product) != 1 or product.tracking != 'none':
                    raise ValueError('Baris %s: kode bahan tidak unik/ditemukan atau memakai tracking' % row['_line'])
            code = row.get('code') or row.get('product_code')
            if code and code in seen_codes:
                raise ValueError('Kode produk/bahan tidak boleh ganda dalam satu batch')
            seen_codes.add(code)
        return rows

    def action_validate(self):
        self._require()
        lock(self)
        for rec in self:
            if rec.state == 'done':
                raise UserError('Batch telah diterapkan.')
            try:
                rows = rec._rows()
                rec._change({'state': 'valid', 'validated_hash': rec._fingerprint(), 'preview': json.dumps(rows, ensure_ascii=False, indent=2)}, 'import_validated')
            except ValueError as exc:
                rec._change({'state': 'invalid', 'validated_hash': False, 'preview': str(exc)}, 'import_invalid')

    def action_apply(self):
        self._require()
        lock(self)
        for rec in self:
            if rec.state == 'done':
                continue
            if rec.state != 'valid' or rec.validated_hash != rec._fingerprint():
                raise UserError('Preview tidak berlaku. Validasi ulang payload dan konfigurasi.')
            # Serialize batches with same source in this company, including absent ledger rows.
            self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ['moyan.import/%s' % rec.company_id.id])
            with self.env.cr.savepoint():
                try:
                    rows = rec._rows()
                except ValueError as exc:
                    raise UserError(str(exc)) from exc
                applied = skipped = 0
                for row in rows:
                    ledger = self.env['moyan.import.item'].sudo()
                    domain = [('company_id', '=', rec.company_id.id), ('source', '=', rec.source), ('kind', '=', rec.kind), ('source_id', '=', row['source_id'])]
                    if ledger.search_count(domain):
                        skipped += 1
                        continue
                    target = rec._apply_row(row)
                    ledger.create({'company_id': rec.company_id.id, 'source': rec.source, 'kind': rec.kind,
                        'source_id': row['source_id'], 'signature': digest({k: v for k, v in row.items() if k != '_line'}),
                        'batch_id': rec.id, 'target_model': target._name, 'target_id': target.id})
                    applied += 1
                rec._change({'state': 'done', 'applied_at': fields.Datetime.now(), 'applied_by': self.env.uid,
                    'preview': '%d baris diterapkan; %d identitas sumber identik dilewati.' % (applied, skipped)}, 'import_applied')

    def _apply_row(self, row):
        if self.kind == 'menu':
            return self.env['product.product'].with_company(self.company_id).create({'name': row['name'],
                'default_code': row['code'], 'list_price': row['price'], 'type': 'consu', 'company_id': self.company_id.id,
                'uom_id': self.env.ref(row['uom_xmlid']).id, 'uom_po_id': self.env.ref(row['uom_xmlid']).id,
                'moyan_kind': 'menu', 'moyan_station': row['station'], 'moyan_available': False})
        if self.kind == 'opening':
            product = self.env['product.product'].search([('default_code', '=', row['product_code'])], limit=1)
            count = self.env['moyan.stock.count'].create({'name': self.name + '/' + row['source_id'], 'company_id': self.company_id.id,
                'product_id': product.id, 'location_id': self.location_id.id, 'counted': row['quantity'], 'reason': 'Impor saldo awal / ' + self.source})
            count.action_record()
            count.action_apply()
            return count
        if self.kind == 'history':
            date = datetime.fromisoformat(row['date'])
            if date.tzinfo:
                date = date.astimezone(timezone.utc).replace(tzinfo=None)
            return self.env['moyan.history'].sudo().create({'name': row['reference'], 'company_id': self.company_id.id,
                'date': fields.Datetime.to_string(date), 'amount': row['amount'], 'method': row['method'], 'source_id': row['source_id']})
        return self.env['moyan.reconciliation'].create({'name': row['reference'], 'company_id': self.company_id.id,
            'date': row['date'][:10], 'external_amount': row['amount'], 'method': row['method']})

    def write(self, vals):
        if {'payload', 'source', 'kind', 'location_id', 'company_id'}.intersection(vals):
            self._require()
            if any(r.state == 'done' for r in self):
                raise UserError('Batch yang telah diterapkan tidak dapat diubah.')
            result = super().write(vals)
            self.sudo().write({'state': 'draft', 'preview': False, 'validated_hash': False})
            return result
        return super().write(vals)


class ImportItem(models.Model):
    _name = 'moyan.import.item'
    _description = 'Ledger identitas sumber impor'

    company_id = fields.Many2one('res.company', required=True)
    source = fields.Char(required=True, string='Sistem sumber')
    kind = fields.Char(required=True)
    source_id = fields.Char(required=True, string='ID sumber')
    signature = fields.Char(required=True)
    batch_id = fields.Many2one('moyan.import', required=True, ondelete='restrict')
    target_model = fields.Char()
    target_id = fields.Integer()
    _sql_constraints = [('source_unique', 'unique(company_id, source, kind, source_id)', 'Identitas sumber sudah diimpor.')]


class History(models.Model):
    _name = 'moyan.history'
    _description = 'Arsip historis — tidak memicu produksi atau stock moves'

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True)
    date = fields.Datetime(required=True)
    amount = fields.Float(required=True)
    method = fields.Selection([('cash', 'Tunai'), ('qris', 'QRIS'), ('debit', 'Debit')], required=True)
    source_id = fields.Char(required=True)
