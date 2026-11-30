"""Tests runnable without Docker/Odoo. Does not pretend to validate ORM/SQL."""
import ast
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('moyan_csv', ROOT/'custom_addons/moyan_operations/models/csv_contract.py')
csv_contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(csv_contract)


class CSVContractTests(unittest.TestCase):
    def test_quoted_comma_and_utf8_bom(self):
        rows=csv_contract.parse_csv('\ufeffsource_id,code,name,price,station,uom_xmlid\na,A,"Kopi, susu",25000,bar,uom.product_uom_unit','menu')
        self.assertEqual(rows[0]['name'],'Kopi, susu')

    def test_semicolon_decimal_comma(self):
        rows=csv_contract.parse_csv('source_id;product_code;quantity\na;MILK;"10,60"','opening')
        self.assertEqual(rows[0]['quantity'],10.6)

    def test_duplicate_identity(self):
        with self.assertRaisesRegex(ValueError,'source_id ganda'):
            csv_contract.parse_csv('source_id,product_code,quantity\na,M,1\na,M,2','opening')

    def test_invalid_values_and_error_lines(self):
        for value in ['-1','NaN','inf','1,000.50']:
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'Baris 2'):
                csv_contract.parse_csv('source_id;product_code;quantity\na;M;'+value,'opening')

    def test_missing_and_extra_headers(self):
        for payload in ['name;value\na;1','source_id,product_code,quantity,extra\na,M,1,x']:
            with self.assertRaisesRegex(ValueError,'Header wajib'):
                csv_contract.parse_csv(payload,'opening')

    def test_historical_datetime_and_method(self):
        self.assertEqual(len(csv_contract.parse_csv('source_id,date,reference,amount,method\na,2026-11-30T09:00:00+07:00,R,1,qris','history')),1)
        with self.assertRaises(ValueError):
            csv_contract.parse_csv('source_id,date,reference,amount,method\na,bad,R,1,qris','history')

    def test_empty_and_broken_quoting(self):
        for payload in ['source_id,product_code,quantity','source_id,product_code,quantity\na,"broken,1']:
            with self.assertRaises(ValueError): csv_contract.parse_csv(payload,'opening')

    def test_digest_stable_and_changed(self):
        self.assertEqual(csv_contract.digest({'a':1,'b':2}),csv_contract.digest({'b':2,'a':1}))
        self.assertNotEqual(csv_contract.digest({'a':1}),csv_contract.digest({'a':2}))


class GeneratedFilesTests(unittest.TestCase):
    def test_regeneration_is_identical(self):
        paths=list((ROOT/'custom_addons/moyan_operations').rglob('*.xml'))+[ROOT/'custom_addons/moyan_operations/security/ir.model.access.csv',ROOT/'custom_addons/moyan_dev_fixture/data/fixtures.xml']
        before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        subprocess.run([sys.executable,'scripts/moyan/build_views.py'],cwd=ROOT,check=True)
        subprocess.run([sys.executable,'scripts/moyan/build_fixtures.py'],cwd=ROOT,check=True)
        self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})

    def test_view_whitespace_and_groups_qualified(self):
        for p in (ROOT/'custom_addons').glob('moyan_*/views/*.xml'):
            for e in ET.parse(p).iter():
                if e.tag=='field' and e.get('name')=='arch': self.assertIsNotNone(e.text,str(p))
                if e.get('groups') and e.tag!='menuitem':
                    self.assertTrue(all('.' in g for g in e.get('groups').split(',')),str(p))

    def test_static_check(self):
        subprocess.run([sys.executable,'scripts/moyan/check_static.py'],cwd=ROOT,check=True)


if __name__=='__main__': unittest.main(verbosity=2)
