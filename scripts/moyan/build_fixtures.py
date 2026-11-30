"""Generate synthetic XML loaded as data, never standard Odoo demo."""
from pathlib import Path
from xml.sax.saxutils import escape

parts = ['<odoo noupdate="1">']
def rec(ident, model, values):
    text = f'<record id="{ident}" model="{model}">'
    for key, value in values.items():
        if isinstance(value, tuple):
            text += f'<field name="{key}" ref="{value[0]}"/>'
        elif isinstance(value, bool):
            text += f'<field name="{key}" eval="{value}"/>'
        else:
            text += f'<field name="{key}">{escape(str(value))}</field>'
    parts.append(text+'</record>')

rec('vendor','res.partner',dict(name='Pemasok Susu Fiktif',is_company=True,supplier_rank=1,comment='DATA SINTETIS — bukan pemasok nyata; estimasi kirim 2 hari.'))
rec('cat_menu','product.category',dict(name='Moyan Menu Sintetis'))
rec('cat_ingredient','product.category',dict(name='Moyan Bahan Sintetis'))
for ident,name,price,kind,station in [('coffee','Kopi Susu',25000,'menu','bar'),('toast','Roti Panggang',20000,'menu','kitchen'),('milk','Susu (kg)',20000,'ingredient',None)]:
    vals=dict(name=name,type='product' if kind=='ingredient' else 'consu',list_price=price,standard_price=price/2,moyan_kind=kind,categ_id=('cat_ingredient' if kind=='ingredient' else 'cat_menu',),default_code='KM-'+ident.upper())
    if station: vals['moyan_station']=station
    if kind=='ingredient': vals.update(uom_id=('uom.product_uom_kgm',),uom_po_id=('uom.product_uom_kgm',))
    rec(ident,'product.product',vals)
rec('supplier','product.supplierinfo',dict(partner_id=('vendor',),product_tmpl_id=('milk_product_template',),min_qty=1,price=20000,delay=2))
# product.product automatically generated template XML IDs are not assumed.
parts[-1] = parts[-1].replace('<field name="product_tmpl_id" ref="milk_product_template"/>','<field name="product_tmpl_id" search="[(\'default_code\',\'=\',\'KM-MILK\')]"/>')
rec('bom','mrp.bom',dict(product_tmpl_id=('coffee_product_template',),product_qty=1,type='normal'))
parts[-1] = parts[-1].replace('<field name="product_tmpl_id" ref="coffee_product_template"/>','<field name="product_tmpl_id" search="[(\'default_code\',\'=\',\'KM-COFFEE\')]"/>')
rec('bom_milk','mrp.bom.line',dict(bom_id=('bom',),product_id=('milk',),product_qty=0.2,product_uom_id=('uom.product_uom_kgm',)))
rec('reorder','stock.warehouse.orderpoint',dict(product_id=('milk',),product_min_qty=8,product_max_qty=18,location_id=('stock.stock_location_stock',),trigger='manual'))

for key,name,state,payment in [('draft','KM-002','draft','pending'),('paid','KM-001','paid','paid'),('ready','KM-003','ready','paid'),('delivered','KM-004','delivered','paid'),('failed','KM-005','draft','failed')]:
    rec('order_'+key,'moyan.order',dict(name=name,flow_version='legacy',pager={'draft':'08','paid':'07','ready':'09','delivered':'10','failed':'11'}[key],ordered_at='2026-11-14 02:00:00',state=state,payment_status=payment,payment_method='qris',amount_tendered=45000,payment_ref='SIM-'+name if payment=='paid' else ''))
    for item,station in [('coffee','bar'),('toast','kitchen')]:
        line_state = 'done' if key in ('ready','delivered') else ('preparing' if key=='paid' and item=='coffee' else 'waiting')
        vals=dict(order_id=('order_'+key,),product_id=(item,),station=station,quantity=1,price=25000 if item=='coffee' else 20000,note='Gula sedikit' if item=='coffee' else 'Potong dua',state=line_state)
        if line_state in ('preparing','done'): vals['started_at']='2026-11-14 02:01:00'
        if line_state=='done': vals['finished_at']='2026-11-14 02:05:00'
        rec('line_'+key+'_'+item,'moyan.order.line',vals)
for key,state in [('pending','manager'),('finance','finance'),('approved','approved'),('rejected','rejected')]:
    rec('pr_'+key,'moyan.pr',dict(name='PR-KM-'+key.upper(),product_id=('milk',),quantity=10,threshold=8,vendor_id=('vendor',),unit_price=20000,budget=250000,state=state,decision='Ditolak: jadwal pengiriman tidak sesuai' if key=='rejected' else 'Fixture sintetis untuk tahapan approval'))
rec('po_approved','purchase.order',dict(partner_id=('vendor',),currency_id=('base.IDR',),origin='PR-KM-APPROVED',moyan_pr_id=('pr_approved',)))
rec('po_line','purchase.order.line',dict(order_id=('po_approved',),name='Susu (kg)',product_id=('milk',),product_qty=10,product_uom=('uom.product_uom_kgm',),price_unit=20000,date_planned='2026-11-14 03:00:00'))
rec('pr_approved','moyan.pr',dict(po_id=('po_approved',)))
rec('scrap_milk','stock.scrap',dict(product_id=('milk',),scrap_qty=0.5,product_uom_id=('uom.product_uom_kgm',),origin='SIMULASI Moyan — susu melewati batas simpan'))
for key,kind,payload in [('menu','menu','source_id,code,name,price,station,uom_xmlid\nmenu-01,IMP-MENU-01,Menu Sintetis Baru,28000,bar,uom.product_uom_unit'),('opening','opening','source_id,product_code,quantity\nopening-01,KM-MILK,5')]:
    rec('import_'+key,'moyan.import',dict(name='IMP-KM-'+key.upper(),kind=kind,payload=payload))
for key,order,amount in [('match','paid',45000),('diff','ready',44000)]:
    rec('recon_'+key,'moyan.reconciliation',dict(name='SIM-KM-001' if key=='match' else 'SIM-KM-003',order_id=('order_'+order,),date='2026-11-14',external_amount=amount))
rec('incident','moyan.incident',dict(name='INC-KM-001 Selisih pembanding',occurred_at='2026-11-14 03:00:00',actor='Finance Fiktif',activity='Fixture: pembanding SIM-KM-003 berbeda IDR 1000.',follow_up='Cek ulang berkas sintetis; tidak ada bank nyata yang dihubungi.'))
parts.append('<function model="moyan.fixture.setup" name="initialize"/>')
parts.append('<function model="moyan.fixture.setup" name="prepare_business_demo"/>')
parts.append('</odoo>')
Path('custom_addons/moyan_dev_fixture/data/fixtures.xml').write_text('\n'.join(parts),encoding='utf-8')
