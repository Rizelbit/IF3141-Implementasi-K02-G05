import base64
import csv
import io
from datetime import datetime, time, timedelta
import pytz
from collections import defaultdict

from odoo import fields, models
from odoo.exceptions import UserError
from .workflow import role


class Export(models.TransientModel):
    _name = 'moyan.report.export'
    _description = 'Ekspor laporan penjualan dan opname'

    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True, default=fields.Date.context_today)
    kind = fields.Selection([('sales', 'Penjualan per item + KPI'), ('count', 'Selisih opname')], default='sales', required=True)
    format = fields.Selection([('csv', 'CSV'), ('xlsx', 'XLSX')], default='csv', required=True)
    file = fields.Binary(readonly=True, attachment=False)
    filename = fields.Char(readonly=True)
    summary = fields.Text(readonly=True)

    def action_preview(self):
        self.ensure_one()
        rows = self._rows()
        if self.kind == 'count':
            text = '\n'.join(' | '.join(str(v) for v in row) for row in rows)
        else:
            totals = defaultdict(float)
            for row in rows[1:]:
                totals[(row[1], row[2], row[3], row[4])] += row[7]
            text = 'Tanggal lokal | Jam lokal | Menu | Metode | Penjualan\n' + '\n'.join(
                '%s | %s | %s | %s | %.2f' % (*key, value) for key, value in sorted(totals.items()))
        self.summary = text
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def _rows(self):
        self.ensure_one()
        role(self.env, 'reviewer', 'warehouse', 'finance', 'manager')
        if self.date_from > self.date_to:
            raise UserError('Tanggal awal harus sebelum tanggal akhir.')
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        start = tz.localize(datetime.combine(self.date_from, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        end = tz.localize(datetime.combine(self.date_to + timedelta(days=1), time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        if self.kind == 'count':
            role(self.env, 'warehouse', 'reviewer')
            records = self.env['moyan.stock.count'].search([('state', 'in', ['recorded', 'applied']), ('create_date', '>=', start), ('create_date', '<', end)])
            return [['Opname', 'Bahan', 'Lokasi', 'Sistem', 'Fisik', 'Selisih', 'Persen', 'Basis nol', 'Status']] + [[r.name, r.product_id.name, r.location_id.display_name, r.system_quantity, r.counted, r.difference, r.variance_percent if not r.zero_basis else 'N/A', r.zero_basis, r.state] for r in records]
        records = self.env['moyan.order.line'].search([('order_id.payment_status', '=', 'confirmed'), ('order_id.paid_at', '>=', start), ('order_id.paid_at', '<', end)])
        rows = [['Pesanan', 'Tanggal lokal', 'Jam lokal', 'Menu', 'Metode', 'Jumlah', 'Harga', 'Subtotal', 'Menit transaksi', 'Menit produksi']]
        for line in records:
            local = fields.Datetime.context_timestamp(self, line.order_id.paid_at)
            rows.append([line.order_id.name, local.date().isoformat(), local.strftime('%H:00'), line.menu_name,
                line.order_id.payment_method, line.quantity, line.price, line.subtotal, line.order_id.transaction_minutes, line.minutes])
        return rows

    def action_export(self):
        self.ensure_one()
        rows = self._rows()
        # Prevent spreadsheet formula execution from user-entered names/notes.
        rows = [["'" + v if isinstance(v, str) and v.startswith(('=', '+', '-', '@')) else v for v in row] for row in rows]
        buffer = io.BytesIO()
        if self.format == 'xlsx':
            import xlsxwriter
            workbook = xlsxwriter.Workbook(buffer, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False})
            sheet = workbook.add_worksheet('Kopi Moyan')
            for index, row in enumerate(rows):
                sheet.write_row(index, 0, row)
            workbook.close()
            payload = buffer.getvalue()
        else:
            text = io.StringIO(newline='')
            csv.writer(text).writerows(rows)
            payload = text.getvalue().encode('utf-8-sig')
        self.write({'file': base64.b64encode(payload), 'filename': 'kopi_moyan_%s.%s' % (self.kind, self.format)})
        return {'type': 'ir.actions.act_url', 'url': '/web/content?model=moyan.report.export&id=%s&field=file&filename_field=filename&download=true' % self.id, 'target': 'self'}
