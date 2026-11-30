from odoo import api, models
from .workflow import role


def audit_changes(records, vals, allowed, event):
    keys = set(vals).intersection(allowed)
    if keys:
        for rec in records:
            rec.env['moyan.audit']._log(rec, event, {key: str(rec[key]) for key in keys})


class ProductAudit(models.Model):
    _inherit = 'product.template'

    def write(self, vals):
        if (any(p.moyan_kind for p in self) or any(k.startswith('moyan_') for k in vals)) and set(vals).intersection({'name','list_price','moyan_kind','moyan_station','moyan_available','uom_id','uom_po_id','active'}):
            role(self.env, 'warehouse', 'manager')
        result = super().write(vals)
        audit_changes(self.filtered(lambda p: p.moyan_kind), vals,
            {'name', 'list_price', 'moyan_kind', 'moyan_station', 'moyan_available', 'uom_id', 'uom_po_id', 'active'}, 'master_product_changed')
        return result

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('moyan_kind') for v in vals_list):
            role(self.env, 'warehouse', 'manager')
        records = super().create(vals_list)
        for rec in records.filtered(lambda p: p.moyan_kind):
            self.env['moyan.audit']._log(rec, 'master_product_created', {'name': rec.name})
        return records

    def unlink(self):
        for rec in self.filtered(lambda p: p.moyan_kind):
            role(self.env, 'warehouse', 'manager')
            self.env['moyan.audit']._log(rec, 'master_product_deleted', {'name': rec.name})
        return super().unlink()


class BomAudit(models.Model):
    _inherit = 'mrp.bom'

    def write(self, vals):
        if any(b.product_tmpl_id.moyan_kind == 'menu' for b in self):
            role(self.env, 'leader', 'manager')
        result = super().write(vals)
        audit_changes(self, vals, {'active', 'product_qty', 'product_uom_id', 'bom_line_ids'}, 'bom_changed')
        return result

    @api.model_create_multi
    def create(self, vals_list):
        if any(self.env['product.template'].browse(v.get('product_tmpl_id')).moyan_kind == 'menu' for v in vals_list):
            role(self.env, 'leader', 'manager')
        records = super().create(vals_list)
        for rec in records:
            self.env['moyan.audit']._log(rec, 'bom_created', {'product': rec.product_tmpl_id.id})
        return records


class BomLineAudit(models.Model):
    _inherit = 'mrp.bom.line'

    def write(self, vals):
        if any(b.bom_id.product_tmpl_id.moyan_kind == 'menu' for b in self):
            role(self.env, 'leader', 'manager')
        result = super().write(vals)
        audit_changes(self, vals, {'product_id', 'product_qty', 'product_uom_id'}, 'recipe_changed')
        return result

    @api.model_create_multi
    def create(self, vals_list):
        if any(self.env['mrp.bom'].browse(v.get('bom_id')).product_tmpl_id.moyan_kind == 'menu' for v in vals_list):
            role(self.env, 'leader', 'manager')
        records = super().create(vals_list)
        for rec in records:
            self.env['moyan.audit']._log(rec, 'recipe_component_created', {'bom': rec.bom_id.id, 'product': rec.product_id.id, 'quantity': rec.product_qty})
        return records

    def unlink(self):
        for rec in self:
            if rec.bom_id.product_tmpl_id.moyan_kind == 'menu':
                role(self.env, 'leader', 'manager')
                self.env['moyan.audit']._log(rec, 'recipe_component_deleted', {'bom': rec.bom_id.id, 'product': rec.product_id.id})
        return super().unlink()


class UsersAudit(models.Model):
    _inherit = 'res.users'

    @api.model
    def _update_last_login(self):
        result = super()._update_last_login()
        self.env['moyan.audit']._log(self.env.user, 'login_success', {}, actor=self.env.uid)
        return result

    def write(self, vals):
        result = super().write(vals)
        # Never log password/login/token values, arbitrary context or credentials.
        access_keys = [k for k in vals if k in ('active', 'groups_id', 'company_ids') or k.startswith(('in_group_', 'sel_groups_'))]
        if access_keys:
            for rec in self:
                self.env['moyan.audit']._log(rec, 'user_access_changed', {'active': rec.active, 'groups': rec.sudo().groups_id.ids})
        return result

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            self.env['moyan.audit']._log(rec, 'user_created', {'groups': rec.sudo().groups_id.ids, 'active': rec.active})
        return records


class SupplierAudit(models.Model):
    _inherit = 'product.supplierinfo'

    def write(self, vals):
        result = super().write(vals)
        audit_changes(self, vals, {'partner_id', 'price', 'delay', 'product_uom'}, 'supplier_terms_changed')
        return result


class GroupsAudit(models.Model):
    _inherit = 'res.groups'

    def write(self, vals):
        result = super().write(vals)
        audit_changes(self, vals, {'name', 'implied_ids', 'users'}, 'access_group_changed')
        return result


class UnitAudit(models.Model):
    _inherit = 'uom.uom'

    def write(self, vals):
        result = super().write(vals)
        audit_changes(self, vals, {'factor', 'factor_inv', 'rounding', 'uom_type'}, 'unit_conversion_changed')
        return result
