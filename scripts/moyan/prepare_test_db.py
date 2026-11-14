"""Optional screenshot setup, ONLY for this task's disposable database.

Uses existing administrator; never creates users or sets passwords.
"""
assert env.cr.dbname == 'moyan_test_k02g05_20261114', 'Wrong database'
assert not env['account.move'].search_count([('state', '=', 'posted')]), 'Company already has posted accounting data'
env.company.currency_id = env.ref('base.IDR')
admin = env.ref('base.user_admin')
roles = ['cashier','production','checker','warehouse','leader','manager','finance','reviewer','consultant']
admin.write({'groups_id': [(4, env.ref('moyan_operations.group_'+r).id) for r in roles]})
env.cr.commit()
print('Prepared disposable Moyan database: IDR; existing administrator can review all Moyan menus. No passwords set or users created.')
