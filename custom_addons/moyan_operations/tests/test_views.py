from lxml import etree

from odoo.addons.base.models.ir_ui_view import get_view_arch_from_file
from odoo.modules.module import get_module_resource
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestViewFiles(TransactionCase):
    def test_development_xml_reader(self):
        # The web server runs --dev=xml. Test its file reader explicitly:
        # database-only get_view tests do not exercise this path.
        for filename in ['orders.xml', 'master.xml', 'operations.xml', 'm5.xml']:
            path = get_module_resource('moyan_operations', 'views', filename)
            for record in etree.parse(path).xpath('//record[@model="ir.ui.view"]'):
                xmlid = 'moyan_operations.' + record.get('id')
                with self.subTest(xmlid=xmlid):
                    arch = get_view_arch_from_file(path, xmlid)
                    self.assertTrue(arch)
                    etree.fromstring(arch.encode())
