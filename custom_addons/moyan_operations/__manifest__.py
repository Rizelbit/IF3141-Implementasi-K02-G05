{
    'name': 'Kopi Moyan Operations',
    'version': '17.0.1.0.0',
    'license': 'LGPL-3',
    'category': 'Operations',
    'depends': ['mail', 'mrp', 'purchase_stock'],
    'data': ['security/groups.xml', 'security/ir.model.access.csv',
             'views/orders.xml', 'views/master.xml', 'views/operations.xml',
             'views/menus.xml'],
    'application': True,
    'installable': True,
}
