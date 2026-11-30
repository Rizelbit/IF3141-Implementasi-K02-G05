{
    'name': 'Kopi Moyan Operations',
    'version': '17.0.2.0.0',
    'license': 'LGPL-3',
    'category': 'Operations',
    'depends': ['mail', 'mrp', 'purchase_stock', 'web'],
    'data': ['security/groups.xml', 'security/ir.model.access.csv', 'security/rules.xml', 'data/config.xml',
             'views/orders.xml', 'views/master.xml', 'views/operations.xml',
             'views/m5.xml', 'reports/receipt.xml', 'views/menus.xml'],
    'assets': {'web.assets_backend': ['moyan_operations/static/src/queue.js']},
    'application': True,
    'installable': True,
}
