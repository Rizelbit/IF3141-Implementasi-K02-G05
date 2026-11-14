from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    moyan_kind = fields.Selection([('menu', 'Menu'), ('ingredient', 'Bahan')], string='Jenis Kopi Moyan')
    moyan_station = fields.Selection([('bar', 'Bar'), ('kitchen', 'Kitchen')], string='Stasiun penyiapan')
    moyan_available = fields.Boolean(string='Tersedia di menu', default=True)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    moyan_pr_id = fields.Many2one('moyan.pr', string='PR Kopi Moyan', readonly=True)
