"""Deterministic source of groups/ACL/rules/views/menus for Kopi Moyan."""
from pathlib import Path
import xml.etree.ElementTree as E

ROOT = Path('custom_addons/moyan_operations')
PREFIX = 'moyan_operations.'


def write(path, elements):
    root = E.Element('odoo')
    root.extend(elements)
    E.indent(root, space='    ')
    # In particular, arch.text must be whitespace, not None (--dev=xml).
    (ROOT / path).write_text(E.tostring(root, encoding='unicode')+'\n', encoding='utf-8')


def record(ident, model, values):
    rec = E.Element('record', id=ident, model=model)
    for key, value in values.items():
        field = E.SubElement(rec, 'field', name=key)
        if isinstance(value, tuple):
            field.set(value[0], value[1])
        else:
            field.text = str(value)
    return rec


def view(ident, model, arch, inherit=None):
    rec = record(ident, 'ir.ui.view', {'name': ident, 'model': model})
    if inherit:
        E.SubElement(rec, 'field', name='inherit_id', ref=inherit)
    field = E.SubElement(rec, 'field', name='arch', type='xml')
    field.append(E.fromstring(arch))
    return rec


def fs(*names):
    return ''.join('<field name="%s"/>' % n for n in names)


def btn(method, label, groups, condition='False'):
    el = E.Element('button', name=method, type='object', string=label, groups=','.join(PREFIX+r for r in groups.split(',')), invisible=condition)
    return E.tostring(el, encoding='unicode')


def action(key, title, model, modes='tree,form', domain='[]', context='{}'):
    return record('action_'+key, 'ir.actions.act_window', {'name': title, 'res_model': model, 'view_mode': modes, 'domain': domain, 'context': context})


roles = {
 'reader': ('Operational Reference Reader', []),
 'cashier': ('Petugas Kasir', []), 'production': ('Produksi gabungan (kompatibilitas legacy)', []),
 'bar': ('Barista â€” Bar', []), 'kitchen': ('Staf Kitchen', []),
 'checker': ('Checker / Service gabungan (legacy)', []), 'verifier': ('Checker â€” verifikasi', []),
 'service': ('Service Team â€” penyerahan', []),
 'warehouse': ('Admin Gudang', ['stock.group_stock_user','purchase.group_purchase_user']),
 'leader': ('Bar Department Leader', ['mrp.group_mrp_user','stock.group_stock_user']),
 'manager': ('Store Manager', ['purchase.group_purchase_user','mrp.group_mrp_user']),
 'finance': ('Finance Director', ['purchase.group_purchase_user']),
 'reviewer': ('Manajemen Peninjau', []), 'consultant': ('Konsultan Odoo', []),
}
groups = [record('category_moyan','ir.module.category', {'name':'Kopi Moyan'})]
for key,(label,native) in roles.items():
    refs = ['base.group_user'] + native + ([PREFIX+'group_reader'] if key != 'reader' else [])
    groups.append(record('group_'+key,'res.groups', {'name':label,'category_id':('ref','category_moyan'),
        'implied_ids':('eval','['+','.join("(4,ref('%s'))" % r for r in refs)+']')}))
write('security/groups.xml',groups)

permissions = {
 'moyan.order': {'cashier':'1110','production':'1000','bar':'1000','kitchen':'1000','checker':'1100','verifier':'1100','service':'1100','reviewer':'1000','finance':'1000','warehouse':'1000','manager':'1000'},
 'moyan.order.line': {'cashier':'1111','production':'1100','bar':'1100','kitchen':'1100','checker':'1000','verifier':'1000','service':'1000','reviewer':'1000','warehouse':'1000','finance':'1000','manager':'1000'},
 'moyan.pr': {'warehouse':'1110','manager':'1100','finance':'1100','reviewer':'1000'},
 'moyan.import': {'warehouse':'1110','finance':'1110'},
 'moyan.reconciliation': {'finance':'1110'},
 'moyan.incident': {'consultant':'1110','reviewer':'1000'},
 'moyan.payment': {'cashier':'1000','finance':'1000','reviewer':'1000','warehouse':'1000','manager':'1000'},
 'moyan.consumption': {'cashier':'1000','warehouse':'1000','reviewer':'1000','finance':'1000'},
 'moyan.audit': {'reviewer':'1000','consultant':'1000'},
 'moyan.stock.count': {'warehouse':'1110','reviewer':'1000'},
 'moyan.import.item': {'warehouse':'1000','finance':'1000'},
 'moyan.history': {'warehouse':'1000','reviewer':'1000'},
 'moyan.report.export': {'warehouse':'1111','reviewer':'1111','manager':'1111','finance':'1111'},
}
lines = ['id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink']
for model,rights in permissions.items():
    for group,bits in rights.items():
        token=model.replace('.','_')
        lines.append(','.join(['access_'+token+'_'+group,model+' '+group,'model_'+token,'group_'+group]+list(bits)))
for model,module in [('stock.warehouse','stock'),('stock.location','stock')]:
    token=model.replace('.','_')
    lines.append(','.join(['access_'+token+'_reader',model+' reference',module+'.model_'+token,'group_reader','1','0','0','0']))
for model in ['product.product', 'product.template']:
    token = model.replace('.', '_')
    for group in ['warehouse', 'manager']:
        lines.append(','.join(['access_'+token+'_'+group, model+' master management', 'product.model_'+token,
            'group_'+group, '1','1','1','0']))
(ROOT/'security/ir.model.access.csv').write_text('\n'.join(lines)+'\n',encoding='utf-8')
rules=[]
for model in permissions:
    if model=='moyan.report.export':
        continue
    token=model.replace('.','_')
    rules.append(record('rule_'+token+'_company','ir.rule',{'name':model+' allowed companies','model_id':('ref','model_'+token),'domain_force':"[('company_id','in',company_ids)]"}))
for group,domain in [('bar',"[('station','=','bar')]"),('kitchen',"[('station','=','kitchen')]")]:
    rules.append(record('rule_station_'+group,'ir.rule',{'name':group+' station','model_id':('ref','model_moyan_order_line'),
        'groups':('eval',"[(4,ref('group_%s'))]"%group),'domain_force':domain}))
for group in ['cashier','production','checker','verifier','service','reviewer','warehouse','finance','manager']:
    rules.append(record('rule_station_all_'+group,'ir.rule',{'name':group+' all items','model_id':('ref','model_moyan_order_line'),
        'groups':('eval',"[(4,ref('group_%s'))]"%group),'domain_force':"[(1,'=',1)]"}))
write('security/rules.xml',rules)
write('data/config.xml',[
 record('sequence_order','ir.sequence',{'name':'Kopi Moyan Order','code':'moyan.order','prefix':'MOY/%(year)s/','padding':6,'company_id':('eval','False')}),
 record('cron_threshold','ir.cron',{'name':'Kopi Moyan: monitor stok minimum','model_id':('ref','stock.model_stock_warehouse_orderpoint'),
    'state':'code','code':'model._moyan_check_thresholds()','interval_number':1,'interval_type':'minutes','numbercall':-1,'active':('eval','True')}),
])

order_buttons = btn('action_pay','Ajukan / konfirmasi tunai','group_cashier',"state != 'draft'") + btn('action_confirm_simulation','SIMULASI: konfirmasi penyedia','group_cashier',"state != 'draft' or payment_method == 'cash' or not payment_id") + btn('action_failed','SIMULASI: gagal','group_cashier',"state != 'draft' or not payment_id") + btn('action_print_receipt','Cetak Struk','group_cashier',"state == 'draft'") + btn('action_ready','Verifikasi lengkap / pager manual','group_checker,group_verifier',"state != 'paid'") + btn('action_deliver','Serahkan','group_checker,group_service',"state != 'ready'")
orders=[
 view('order_tree','moyan.order','<tree>'+fs('name','ordered_at','pager','payment_method','payment_status','total','flow_version','state')+'</tree>'),
 view('order_form','moyan.order','<form><header>'+order_buttons+'<field name="state" widget="statusbar" readonly="1"/></header><sheet><div class="alert alert-info" role="status">Kasir backend terintegrasi stok. Elektronik SIMULASI, pager manual. Legacy tidak dipotong retroaktif.</div><group>'+fs('name','notice','company_id','warehouse_id','location_id','currency_id','ordered_at','pager','flow_version','payment_method','amount_tendered','payment_status','payment_ref','paid_at','total','handed_at','handed_by')+'</group><notebook><page string="Item"><field name="line_ids" readonly="state != \'draft\'"><tree editable="bottom">'+fs('product_id','quantity','uom_id','price','station','note','subtotal','state')+'</tree></field></page><page string="Pembayaran / Struk" groups="moyan_operations.group_cashier,moyan_operations.group_finance,moyan_operations.group_reviewer,moyan_operations.group_warehouse,moyan_operations.group_manager">'+fs('payment_id','receipt')+'</page><page string="Pemakaian bahan" groups="moyan_operations.group_cashier,moyan_operations.group_finance,moyan_operations.group_reviewer,moyan_operations.group_warehouse"><field name="consumption_ids" readonly="1"><tree>'+fs('product_id','quantity','uom_id','factor','basis')+'</tree></field></page></notebook></sheet><div class="oe_chatter"><field name="message_ids"/></div></form>'),
 view('order_search','moyan.order','<search>'+fs('name','pager','paid_at')+'<filter name="period" string="Periode konfirmasi" date="paid_at"/><filter name="confirmed" string="Confirmed baru" domain="[(\'payment_status\',\'=\',\'confirmed\')]"/><group expand="0" string="Kelompok"><filter name="day" string="Hari" context="{\'group_by\':\'paid_at:day\'}"/><filter name="method" string="Metode" context="{\'group_by\':\'payment_method\'}"/></group></search>'),
 view('order_pivot','moyan.order','<pivot><field name="paid_at" type="row" interval="day"/><field name="payment_method" type="col"/><field name="total" type="measure"/><field name="transaction_minutes" type="measure"/></pivot>'),
 view('line_tree','moyan.order.line','<tree js_class="moyan_queue" create="0" delete="0">'+fs('order_id','pager','product_id','station','quantity','note','state','started_at','finished_at','minutes')+'</tree>'),
 view('line_form','moyan.order.line','<form create="0" delete="0"><header>'+btn('action_start','Mulai penyiapan','group_production,group_bar,group_kitchen',"state != 'waiting'")+btn('action_done','Selesai','group_production,group_bar,group_kitchen',"state != 'preparing'")+'<field name="state" widget="statusbar" readonly="1"/></header><sheet><group>'+''.join('<field name="%s" readonly="1"/>'%n for n in ['order_id','order_state','pager','product_id','quantity','station','note','recipe','started_at','finished_at','minutes'])+'</group></sheet></form>'),
 view('line_search','moyan.order.line','<search>'+fs('order_id','pager','station')+'<filter name="bar" string="Bar" domain="[(\'station\',\'=\',\'bar\')]"/><filter name="kitchen" string="Kitchen" domain="[(\'station\',\'=\',\'kitchen\')]"/></search>'),
 action('orders','Kasir dan Pembayaran','moyan.order'),
 action('queue','Antrean produksi (refresh 5 detik)','moyan.order.line',domain="[('order_state','in',['paid','ready'])]"),
 action('checker','Verifikasi dan Penyerahan','moyan.order',domain="[('state','!=','draft')]"),
 action('report','Laporan penjualan confirmed','moyan.order','pivot,tree,form',"[('payment_status','=','confirmed')]"),
]
write('views/orders.xml',orders)
master=[
 view('product_moyan','product.template','<xpath expr="//sheet" position="inside"><group string="Kopi Moyan">'+fs('moyan_kind','moyan_station','moyan_available')+'</group></xpath>','product.product_template_only_form_view'),
 view('po_moyan','purchase.order','<xpath expr="//field[@name=\'origin\']" position="after"><field name="moyan_pr_id" groups="moyan_operations.group_warehouse,moyan_operations.group_manager,moyan_operations.group_finance"/></xpath>','purchase.purchase_order_form'),
 action('menu','Katalog Menu','product.template',domain="[('moyan_kind','=','menu')]",context="{'default_moyan_kind':'menu'}"),
 action('bom','Resep dan BOM','mrp.bom'), action('ingredients','Bahan Baku','product.template',domain="[('moyan_kind','=','ingredient')]",context="{'default_moyan_kind':'ingredient'}"),
 action('vendors','Pemasok','res.partner',domain="[('supplier_rank','>',0)]"), action('receipts','Penerimaan PO','stock.picking',domain="[('picking_type_code','=','incoming')]"),
 action('scrap','Bahan Terbuang','stock.scrap'),action('po','Purchase Order','purchase.order'),
]
write('views/master.xml',master)

configs=[
 ('pr','moyan.pr','Pengajuan dan Persetujuan PR',['name','product_id','quantity','stock','active_threshold','state','fulfillment'],['name','company_id','location_id','orderpoint_id','product_id','quantity','uom_id','stock','active_threshold','vendor_id','lead_days','unit_price','estimated_total','budget','decision','po_id','fulfillment'],
  btn('action_submit','Ajukan PR','group_warehouse',"state != 'draft'")+btn('action_manager','Setujui Manager','group_manager',"state != 'manager'")+btn('action_finance','Setujui anggaran','group_finance',"state != 'finance'")+btn('action_po','Buat RFQ','group_warehouse',"state != 'approved'")+btn('action_reject','Tolak','group_manager,group_finance',"state not in ('manager','finance')")),
 ('import','moyan.import','Impor CSV',['name','source','kind','state'],['name','company_id','source','kind','location_id','payload','preview','applied_at','applied_by'],btn('action_validate','Preview / validasi','group_warehouse,group_finance',"state == 'done'")+btn('action_apply','Apply atomik','group_warehouse,group_finance',"state != 'valid'")),
 ('recon','moyan.reconciliation','Rekonsiliasi sintetis',['name','date','method','pos_amount','external_amount','difference','state'],['name','company_id','date','method','external_amount','payment_id','pos_amount','difference','checked_at','checked_by','note'],btn('action_compare','Cocokkan','group_finance')),
 ('incident','moyan.incident','Laporan Insiden',['name','occurred_at','actor','state'],['name','notice','company_id','occurred_at','actor','activity','follow_up'],btn('action_close','Tandai ditangani','group_consultant',"state != 'open'")),
]
ops=[]
for key,model,title,columns,detail,buttons in configs:
    ops += [view(key+'_tree',model,'<tree>'+fs(*columns)+'</tree>'),
        view(key+'_form',model,'<form><header>'+buttons+'<field name="state" widget="statusbar" readonly="1"/></header><sheet><group>'+fs(*detail)+'</group></sheet></form>'),
        view(key+'_search',model,'<search>'+fs('name')+('<filter name="period" string="Periode" date="date"/>' if key=='recon' else '')+'</search>'),action(key,title,model)]
write('views/operations.xml',ops)

m5=[]
simple=[
 ('audit','moyan.audit','Audit Sistem',['occurred_at','actor_id','actor_uid','actor_name','model','res_id','name','changes']),
 ('history','moyan.history','Arsip Historis',['name','date','amount','method','source_id']),
 ('payment','moyan.payment','Pembayaran',['order_id','reference','method','amount','state','confirmed_at','confirmed_by']),
 ('consumption','moyan.consumption','Mutasi Pemakaian',['order_id','product_id','quantity','uom_id','basis','move_id']),
]
for key,model,title,columns in simple:
    m5 += [view(key+'_tree',model,'<tree create="0" edit="0" delete="0">'+fs(*columns)+'</tree>'),view(key+'_form',model,'<form create="0" edit="0" delete="0"><sheet><group>'+fs(*columns)+'</group></sheet></form>'),action(key,title,model)]
m5 += [view('count_tree','moyan.stock.count','<tree>'+fs('name','product_id','location_id','system_quantity','counted','difference','variance_percent','zero_basis','state')+'</tree>'),
 view('count_form','moyan.stock.count','<form><header>'+btn('action_record','Catat hitungan','group_warehouse',"state != 'draft'")+btn('action_apply','Terapkan koreksi native','group_warehouse',"state != 'recorded'")+'<field name="state" widget="statusbar" readonly="1"/></header><sheet><group>'+fs('name','company_id','product_id','location_id','counted','system_quantity','difference','variance_percent','zero_basis','reason','applied_at','applied_by')+'</group><p>Persen = (fisik - sistem) / abs(sistem) x 100. Basis nol dengan fisik nonnol: N/A, ditandai Basis nol.</p></sheet></form>'),
 action('count','Opname dan Koreksi','moyan.stock.count'),
 view('threshold_tree','stock.warehouse.orderpoint','<tree>'+fs('product_id','location_id','company_id','product_min_qty','product_max_qty','moyan_alert')+'</tree>'),
 view('threshold_form','stock.warehouse.orderpoint','<form><header>'+btn('action_moyan_check','Periksa ambang','group_warehouse')+btn('action_moyan_pr','Susun PR','group_warehouse')+'</header><sheet><group>'+fs('product_id','location_id','company_id','product_min_qty','product_max_qty','moyan_alert')+'</group></sheet><div class="oe_chatter"><field name="activity_ids"/></div></form>'),
 action('threshold','Stok Minimum','stock.warehouse.orderpoint',domain="[('product_id.moyan_kind','=','ingredient')]"),
 view('export_form','moyan.report.export','<form><group>'+fs('date_from','date_to','kind','format')+'</group><field name="summary" readonly="1"/><footer>'+btn('action_preview','Ringkasan jam / hari / menu / metode','group_reviewer,group_warehouse,group_manager,group_finance')+btn('action_export','Unduh CSV/XLSX','group_reviewer,group_warehouse,group_manager,group_finance')+'<button string="Tutup" special="cancel"/></footer></form>'),
 action('export','Ekspor Laporan','moyan.report.export','form'),
 view('line_pivot','moyan.order.line','<pivot><field name="product_id" type="row"/><field name="subtotal" type="measure"/><field name="quantity" type="measure"/><field name="minutes" type="measure"/></pivot>'),
 action('menu_report','Penjualan per menu','moyan.order.line','pivot,tree,form',"[('order_id.payment_status','=','confirmed')]"),
]
write('views/m5.xml',m5)
# Native orderpoints already have default root views. Bind both view modes so
# this action actually opens our threshold/PR buttons instead of the native form.
m5 += [record('threshold_action_tree','ir.actions.act_window.view',{'sequence':1,'view_mode':'tree','view_id':('ref','threshold_tree'),'act_window_id':('ref','action_threshold')}),
       record('threshold_action_form','ir.actions.act_window.view',{'sequence':2,'view_mode':'form','view_id':('ref','threshold_form'),'act_window_id':('ref','action_threshold')})]
write('views/m5.xml',m5)
menus=[E.Element('menuitem',id='root',name='Kopi Moyan',sequence='5')]
items=[('orders','Kasir','cashier'),('queue','Antrean Bar / Kitchen','production,bar,kitchen,checker,verifier'),('checker','Verifikasi & Penyerahan','checker,verifier,service'),('menu','Katalog Menu','warehouse,manager'),('bom','Resep dan BoM','leader,manager'),('ingredients','Bahan Baku','warehouse'),('vendors','Pemasok','warehouse'),('import','Impor CSV','warehouse,finance'),('receipts','Penerimaan PO','warehouse'),('scrap','Bahan Terbuang','warehouse,leader'),('count','Opname & Koreksi','warehouse,reviewer'),('threshold','Stok Minimum','warehouse'),('pr','Pengajuan & Persetujuan PR','warehouse,manager,finance'),('po','Purchase Order','warehouse,manager,finance'),('report','Laporan Operasional','reviewer,warehouse,manager,finance'),('menu_report','Penjualan per Menu','reviewer,warehouse,manager,finance'),('export','Ekspor CSV / XLSX','reviewer,warehouse,manager,finance'),('recon','Rekonsiliasi Sintetis','finance'),('payment','Pembayaran','cashier,finance'),('consumption','Pemakaian Bahan','warehouse,reviewer'),('history','Arsip Historis','warehouse,reviewer'),('audit','Audit Sistem','reviewer,consultant'),('incident','Laporan Insiden','reviewer,consultant')]
for seq,(key,title,groups_) in enumerate(items,1):
    menus.append(E.Element('menuitem',id='menu_'+key,name=title,parent='root',action='action_'+key,sequence=str(seq*10),groups=','.join('group_'+g for g in groups_.split(','))))
menus.append(E.Element('menuitem',id='menu_inventory',name='Stok Opname Native',parent='root',action='stock.action_view_inventory_tree',groups='group_warehouse',sequence='245'))
menus.append(E.Element('menuitem',id='menu_users',name='Akun & Hak Akses (Administrator)',parent='root',action='base.action_res_users',groups='base.group_system',sequence='250'))
write('views/menus.xml',menus)
