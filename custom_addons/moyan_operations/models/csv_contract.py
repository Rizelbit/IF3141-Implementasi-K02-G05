"""CSV contract without Odoo dependencies; also exercised by local unittest."""
import csv
import hashlib
import io
import json
import math

CONTRACTS = {
    'menu': {'source_id', 'code', 'name', 'price', 'station', 'uom_xmlid'},
    'opening': {'source_id', 'product_code', 'quantity'},
    'history': {'source_id', 'date', 'reference', 'amount', 'method'},
    'reconciliation': {'source_id', 'date', 'reference', 'amount', 'method'},
}


def number(value):
    text = str(value).strip().replace(' ', '')
    if ',' in text and '.' in text:
        raise ValueError('Gunakan satu pemisah desimal, tanpa pemisah ribuan')
    result = float(text.replace(',', '.'))
    if not math.isfinite(result) or result < 0:
        raise ValueError('Angka harus nonnegatif dan berhingga')
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def parse_csv(payload, kind):
    text = (payload or '').lstrip('\ufeff')
    if len(text) > 2_000_000:
        raise ValueError('Batas CSV 2 MB')
    first = text.splitlines()[0] if text.splitlines() else ''
    delimiter = ';' if first.count(';') > first.count(',') else ','
    reader = csv.DictReader(io.StringIO(text, newline=''), delimiter=delimiter, strict=True)
    if set(reader.fieldnames or []) != CONTRACTS[kind]:
        raise ValueError('Header wajib persis: ' + ', '.join(sorted(CONTRACTS[kind])))
    result, errors, seen = [], [], set()
    try:
        for row in reader:
            line = reader.line_num
            try:
                if None in row or any(v is None or not v.strip() for v in row.values()):
                    raise ValueError('Kolom kosong/jumlah kolom salah')
                row = {k: v.strip() for k, v in row.items()}
                if row['source_id'] in seen:
                    raise ValueError('source_id ganda dalam berkas')
                seen.add(row['source_id'])
                if kind == 'menu':
                    row['price'] = number(row['price'])
                    if row['station'] not in ('bar', 'kitchen'):
                        raise ValueError('station harus bar/kitchen')
                elif kind == 'opening':
                    row['quantity'] = number(row['quantity'])
                else:
                    from datetime import datetime
                    datetime.fromisoformat(row['date'])
                    row['amount'] = number(row['amount'])
                    if row['method'] not in ('cash', 'qris', 'debit'):
                        raise ValueError('method harus cash/qris/debit')
                    if kind == 'reconciliation' and row['method'] == 'cash':
                        raise ValueError('Rekonsiliasi hanya untuk nontunai')
                row['_line'] = line
                result.append(row)
            except ValueError as exc:
                errors.append('Baris %s: %s' % (line, exc))
    except csv.Error as exc:
        errors.append('CSV: ' + str(exc))
    if not result and not errors:
        errors.append('CSV tidak berisi baris data')
    if errors:
        raise ValueError('\n'.join(errors))
    return result
