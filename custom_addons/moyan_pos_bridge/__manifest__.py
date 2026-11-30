{
    'name': 'Kopi Moyan POS Bridge', 'version': '17.0.2.0.0', 'license': 'LGPL-3',
    'depends': ['moyan_operations', 'point_of_sale'],
    'data': ['views/settings.xml'],
    'assets': {'point_of_sale._assets_pos': ['moyan_pos_bridge/static/src/pager.js', 'moyan_pos_bridge/static/src/pager.xml']},
    'installable': True,
}
