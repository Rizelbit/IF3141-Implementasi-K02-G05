"""Check manifests, XML references, menu actions, ACL coverage and Odoo 17 syntax."""
import ast
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path('custom_addons')
ids = set()
for file in root.glob('moyan_*/**/*.py'):
    for node in ast.walk(ast.parse(file.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '_name' for t in node.targets) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            ids.add('moyan_operations.model_'+node.value.value.replace('.', '_'))
references = []
count = 0
for name in ['moyan_operations', 'moyan_dev_fixture', 'moyan_pos_bridge']:
    addon = root / name
    manifest = ast.literal_eval((addon / '__manifest__.py').read_text(encoding='utf-8'))
    assert manifest['version'].startswith('17.0.')
    assert manifest.get('demo', []) == []
    for paths in manifest.get('assets', {}).values():
        for asset in paths:
            assert (root / asset).exists(), asset
    for filename in manifest['data']:
        file = addon / filename
        assert file.exists(), file
        if file.suffix != '.xml':
            continue
        tree = ET.parse(file)
        for el in tree.iter():
            count += 1
            if el.get('id'):
                ident = el.get('id')
                ids.add(ident if '.' in ident else name + '.' + ident)
            assert 'attrs' not in el.attrib and 'states' not in el.attrib, file
            if el.tag == 'field' and el.get('name') == 'arch' and el.get('type') == 'xml':
                assert el.text is not None, f'{file}: arch needs whitespace before child nodes for the development XML reader'
            for attr in ['ref', 'action', 'parent']:
                value = el.get(attr)
                if value:
                    references.append(value if '.' in value else name+'.'+value)
            if el.get('groups'):
                references.extend(g if '.' in g else name+'.'+g for g in el.get('groups').split(','))
for ref in references:
    if ref.startswith(('moyan_operations.', 'moyan_dev_fixture.')):
        assert ref in ids, ref
acl = list(csv.DictReader((root/'moyan_operations/security/ir.model.access.csv').open()))
for model in ['order', 'order_line', 'pr', 'import', 'reconciliation', 'incident', 'payment', 'consumption', 'audit', 'stock_count', 'import_item', 'history', 'report_export']:
    assert any(r['model_id:id'] == 'model_moyan_'+model for r in acl), model
for file in root.glob('moyan_*/**/*.py'):
    ast.parse(file.read_text(encoding='utf-8'), filename=str(file))
print(f'PASS: 3 manifests, {count} XML elements, assets, internal references, 13 model ACLs, Python syntax.')
