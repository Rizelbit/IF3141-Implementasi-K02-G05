from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Never confirm old payments, create consumption, or change stock on upgrade.
    for pr in env['moyan.pr'].search([('po_id', '!=', False)]):
        pr.write({'state': 'po' if pr.po_id.state in ('purchase', 'done') else 'rfq'})
    for batch in env['moyan.import'].search([('state', 'in', ['valid', 'invalid'])]):
        batch.write({'state': 'draft', 'preview': 'Format impor diperbarui. Gunakan header CSV dan validasi ulang.', 'validated_hash': False})
