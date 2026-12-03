import json

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError


_STOCK_ACTOR_TOKEN = object()


def as_inventory_manager(record):
    """Private elevation after scoped count validation, not a client context flag.

    Native inventory explicitly checks the user's stock-manager group. sudo()
    preserves uid and cannot satisfy that check. Preserve the actual actor with
    an in-process identity marker that JSON/RPC cannot manufacture.
    """
    return record.with_user(SUPERUSER_ID).with_context(
        _moyan_stock_actor=record.env.uid, _moyan_stock_token=_STOCK_ACTOR_TOKEN)


def role(env, *names):
    if not env.su and not any(env.user.has_group('moyan_operations.group_' + name) for name in names):
        raise AccessError('Peran Anda tidak mengizinkan operasi ini.')


def lock(records):
    records.check_access_rights('write')
    records.check_access_rule('write')
    records.flush_recordset()
    # Table names come from registered models, never user input. Stable lock order.
    for ident in sorted(records.ids):
        records.env.cr.execute('SELECT id FROM "%s" WHERE id=%%s FOR UPDATE' % records._table, [ident])
    records.invalidate_recordset()


class Workflow(models.AbstractModel):
    _name = 'moyan.workflow'
    _description = 'Server-side workflow guards'
    _protected = frozenset()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(self._protected.intersection(v) for v in vals_list):
            raise AccessError('Atribut sistem tidak boleh diisi melalui create/RPC.')
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and self._protected.intersection(vals):
            raise AccessError('Atribut sistem hanya berubah lewat workflow.')
        return super().write(vals)

    def _create_prepared(self, vals_list):
        # Private entry after caller validates protected fields. Keep original
        # uid/ACL for nested One2many creates; never sudo a client command list.
        return super().create(vals_list)

    def _change(self, vals, event):
        self.check_access_rights('write')
        self.check_access_rule('write')
        before = {key: str(self[key]) for key in vals if key in self._fields} if len(self) == 1 else {}
        self.sudo().write(vals)
        for rec in self:
            rec._audit(event, {'before': before, 'after': vals})

    def _audit(self, event, values=None):
        for rec in self:
            self.env['moyan.audit']._log(rec, event, values)


class Audit(models.Model):
    _name = 'moyan.audit'
    _description = 'Audit otomatis Kopi Moyan'
    _order = 'occurred_at desc, id desc'

    occurred_at = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    actor_id = fields.Many2one('res.users', readonly=True)
    actor_uid = fields.Integer(readonly=True)
    actor_name = fields.Char(readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)
    model = fields.Char(readonly=True)
    res_id = fields.Integer(readonly=True)
    name = fields.Char(readonly=True)
    changes = fields.Text(readonly=True)

    @api.model
    def _log(self, record, event, values=None, actor=None):
        # Deliberate allowlist at each call site; never pass arbitrary user values.
        trusted_actor = self.env.context.get('_moyan_stock_actor') if self.env.context.get('_moyan_stock_token') is _STOCK_ACTOR_TOKEN else None
        uid = actor or trusted_actor or self.env.uid
        company = record.company_id if 'company_id' in record._fields and record.company_id else self.env.company
        return self.sudo().create({'actor_id': uid, 'actor_uid': uid, 'actor_name': self.env['res.users'].sudo().browse(uid).name,
            'company_id': company.id,
            'model': record._name, 'res_id': record.id, 'name': event,
            'changes': json.dumps(values or {}, default=str, ensure_ascii=False)})

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError('Audit hanya dapat dibuat oleh sistem.')
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError('Audit tidak dapat diubah.')

    def unlink(self):
        raise AccessError('Audit tidak dapat dihapus melalui aplikasi.')
