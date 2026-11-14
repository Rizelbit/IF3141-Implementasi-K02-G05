"""Build deterministic addon XML/ACL. Run from repo root; no database changes."""
from pathlib import Path
import re
from xml.sax.saxutils import escape

ROOT = Path('custom_addons/moyan_operations')
roles = {
    'cashier': ('Petugas Kasir', []),
    'production': ('Barista / Staf Kitchen', []),
    'checker': ('Checker / Service Team', []),
    'warehouse': ('Admin Gudang', ['stock.group_stock_user', 'purchase.group_purchase_user']),
    'leader': ('Bar Department Leader', ['mrp.group_mrp_user', 'stock.group_stock_user']),
    'manager': ('Store Manager', ['purchase.group_purchase_user', 'mrp.group_mrp_user']),
    'finance': ('Finance Director', ['purchase.group_purchase_user']),
    'reviewer': ('Manajemen Peninjau', []),
    'consultant': ('Konsultan Odoo', []),
}
xml = ['<odoo><record id="category_moyan" model="ir.module.category"><field name="name">Kopi Moyan</field></record>']
for key, (label, implied) in roles.items():
    refs = ['base.group_user'] + implied
    xml.append(f'<record id="group_{key}" model="res.groups"><field name="name">{label}</field><field name="category_id" ref="category_moyan"/><field name="implied_ids" eval="{[(4, "REF_" + r) for r in refs]}"/></record>'.replace('&', '&amp;'))
    for r in refs:
        xml[-1] = xml[-1].replace("'REF_" + r + "'", "ref('" + r + "')")
xml.append('</odoo>')
(ROOT / 'security/groups.xml').write_text('\n'.join(xml), encoding='utf-8')
permissions = {
    'moyan.order': {'cashier':'1110','production':'1000','checker':'1100','reviewer':'1000','finance':'1000','warehouse':'1000'},
    'moyan.order.line': {'cashier':'1110','production':'1100','checker':'1000','reviewer':'1000','warehouse':'1000','finance':'1000'},
    'moyan.pr': {'warehouse':'1110','manager':'1100','finance':'1100','reviewer':'1000'},
    'moyan.import': {'warehouse':'1110'},
    'moyan.reconciliation': {'finance':'1110'},
    'moyan.incident': {'consultant':'1110','reviewer':'1000'},
}
acl = ['id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink']
for model, groups in permissions.items():
    for role, bits in groups.items():
        ident = model.replace('.', '_')
        acl.append(f'access_{ident}_{role},{model} {role},model_{ident},group_{role},' + ','.join(bits))
(ROOT / 'security/ir.model.access.csv').write_text('\n'.join(acl)+'\n', encoding='utf-8')

def view(ident, model, arch):
    arch = re.sub(r'groups="([^"]+)"', lambda m: 'groups="' + ','.join('moyan_operations.' + g if '.' not in g else g for g in m[1].split(',')) + '"', arch)
    arch = arch.replace('class="alert alert-warning"', 'class="alert alert-warning" role="status"')
    # Odoo 17 --dev=xml concatenates field_arch.text with the child XML.
    # Preserve leading whitespace so field_arch.text is not None.
    return f'<record id="{ident}" model="ir.ui.view"><field name="name">{ident}</field><field name="model">{model}</field><field name="arch" type="xml">\n{arch}\n</field></record>'

def action(ident, name, model, domain='[]', modes='tree,form', context='{}'):
    return f'<record id="{ident}" model="ir.actions.act_window"><field name="name">{escape(name)}</field><field name="res_model">{model}</field><field name="view_mode">{modes}</field><field name="domain">{escape(domain)}</field><field name="context">{escape(context)}</field></record>'

def fields(*names):
    return ''.join(f'<field name="{n}"/>' for n in names)

def button(method, label, role, condition):
    return f'<button name="{method}" type="object" string="{escape(label)}" groups="group_{role}" invisible="{escape(condition)}"/>'

orders = ['<odoo>']
orders.append(view('order_tree','moyan.order','<tree>'+fields('name','ordered_at','pager','payment_method','payment_status','total','state')+'</tree>'))
order_buttons = button('action_pay','P-1 Bayar simulasi','cashier',"state != 'draft'") + button('action_failed','Catat gagal simulasi','cashier',"state != 'draft'") + button('action_ready','C-1 Verifikasi lengkap / panggil pager manual','checker',"state != 'paid'") + button('action_deliver','C-2 Serahkan','checker',"state != 'ready'")
orders.append(view('order_form','moyan.order',f'''<form string="Kasir PROTOTYPE — bukan POS native"><header>{order_buttons}<field name="state" widget="statusbar"/></header><sheet><div class="alert alert-warning">PROTOTYPE backend. QRIS/debit/tunai simulasi. Tidak tersambung bank, POS native atau pager.</div><group>{fields('name','notice','ordered_at','pager','payment_method','amount_tendered','payment_status','payment_ref','total','handed_at')}</group><notebook><page string="L-06 Item pesanan"><field name="line_ids" readonly="state != 'draft'"><tree editable="bottom">{fields('product_id','station','quantity','price','subtotal','note','state')}</tree></field></page><page string="L-07 Pembayaran / L-08 Struk"><field name="receipt" readonly="1"/><p>Struk teks dapat dicetak melalui Print browser. Bukan struk fiskal atau printer POS.</p></page></notebook></sheet><div class="oe_chatter"><field name="message_ids"/></div></form>'''))
orders.append(view('order_search','moyan.order','<search>'+fields('name','pager','ordered_at')+'<filter name="period" string="Periode" date="ordered_at"/><filter name="paid" string="Lunas" domain="[(\'payment_status\',\'=\',\'paid\')]"/><group expand="0" string="Kelompok"><filter name="day" string="Hari" context="{\'group_by\':\'ordered_at:day\'}"/></group></search>'))
orders.append(view('order_pivot','moyan.order','<pivot string="L-17 Penjualan prototype simulasi"><field name="ordered_at" type="row" interval="day"/><field name="total" type="measure"/></pivot>'))
orders.append(view('line_tree','moyan.order.line','<tree create="0" delete="0">'+fields('order_id','pager','product_id','station','quantity','note','state','started_at','finished_at','minutes')+'</tree>'))
orders.append(view('line_form','moyan.order.line','<form create="0" delete="0"><header>'+button('action_start','Mulai penyiapan','production',"state != 'waiting'")+button('action_done','Selesai','production',"state != 'preparing'")+'<field name="state" widget="statusbar"/></header><sheet><group>'+''.join(f'<field name="{n}" readonly="1"/>' for n in ['order_id','order_state','pager','product_id','quantity','station','note','started_at','finished_at','minutes'])+'</group></sheet></form>'))
orders.append(view('line_search','moyan.order.line','<search>'+fields('order_id','pager')+'<filter name="bar" string="Bar" domain="[(\'station\',\'=\',\'bar\')]"/><filter name="kitchen" string="Kitchen" domain="[(\'station\',\'=\',\'kitchen\')]"/><group expand="0" string="Kelompok"><filter name="station" string="Stasiun" context="{\'group_by\':\'station\'}"/></group></search>'))
orders += [action('action_orders','L-06/07/08 Kasir & Pembayaran — PROTOTYPE','moyan.order'), action('action_queue','L-09 Antrean — PROTOTYPE','moyan.order.line',"[('order_state','in',['paid','ready'])]"),action('action_checker','L-10 Verifikasi & Penyerahan — PROTOTYPE','moyan.order',"[('state','!=','draft')]"),action('action_report','L-17 Laporan Operasional — SIMULASI','moyan.order',"[('payment_status','=','paid')]",'pivot,tree,form')]
(ROOT/'views/orders.xml').write_text('\n'.join(orders+['</odoo>']),encoding='utf-8')

master = ['<odoo>', view('product_moyan','product.template','<xpath expr="//sheet" position="inside"><group string="Kopi Moyan">'+fields('moyan_kind','moyan_station','moyan_available')+'</group></xpath>')]
master[-1] = master[-1].replace('<field name="arch"', '<field name="inherit_id" ref="product.product_template_only_form_view"/><field name="arch"')
master.append(view('po_moyan','purchase.order','<xpath expr="//field[@name=\'origin\']" position="after"><field name="moyan_pr_id" groups="group_warehouse,group_manager,group_finance"/></xpath>'))
master[-1] = master[-1].replace('<field name="arch"','<field name="inherit_id" ref="purchase.purchase_order_form"/><field name="arch"')
master += [action('action_menu','L-01 Katalog Menu','product.template',"[('moyan_kind','=','menu')]",context="{'default_moyan_kind':'menu'}"), action('action_bom','L-02 Resep / BoM','mrp.bom'), action('action_ingredients','L-03 Bahan Baku','product.template',"[('moyan_kind','=','ingredient')]",context="{'default_moyan_kind':'ingredient'}"),action('action_vendors','L-04 Pemasok','res.partner',"[('supplier_rank','>',0)]"),action('action_receipts','L-11 Penerimaan PO','stock.picking',"[('picking_type_code','=','incoming')]"),action('action_scrap','L-12 Bahan Terbuang','stock.scrap'),action('action_po','L-16 Purchase Order','purchase.order')]
(ROOT/'views/master.xml').write_text('\n'.join(master+['</odoo>']),encoding='utf-8')

ops = ['<odoo>']
configs = [
 ('pr','moyan.pr','L-14/15 Pengajuan & Persetujuan PR',['name','product_id','quantity','stock','threshold','estimated_total','state'],['name','simulation','product_id','quantity','uom_id','stock','threshold','vendor_id','unit_price','estimated_total','budget','decision','po_id'], button('action_submit','Ajukan PR','warehouse',"state != 'draft'")+button('action_manager','Setujui Store Manager','manager',"state != 'manager'")+button('action_po','Verifikasi anggaran & Terbitkan PO','finance',"state != 'finance'")+button('action_reject','Tolak','manager',"state != 'manager'")+button('action_reject','Tolak','finance',"state != 'finance'")),
 ('import','moyan.import','L-05 Impor — SIMULASI',['name','kind','state'],['name','kind','payload','preview'],button('action_validate','Pratinjau validasi','warehouse',"state == 'done'")+button('action_apply','Jalankan simulasi','warehouse',"state != 'valid'")),
 ('recon','moyan.reconciliation','L-18 Rekonsiliasi — SIMULASI',['name','date','order_id','pos_amount','external_amount','difference','state'],['name','date','order_id','pos_amount','external_amount','difference','note'],button('action_compare','Bandingkan nominal','finance','False')),
 ('incident','moyan.incident','L-21 Audit / Insiden — PROTOTYPE',['name','occurred_at','actor','state'],['name','notice','occurred_at','actor','activity','follow_up'],button('action_close','Tandai ditangani','consultant',"state != 'open'")),
]
for key, model, label, cols, detail, buttons in configs:
    ops.append(view(key+'_tree',model,'<tree>'+fields(*cols)+'</tree>'))
    ops.append(view(key+'_form',model,'<form><header>'+buttons+'<field name="state" widget="statusbar" readonly="1"/></header><sheet><group>'+fields(*detail)+'</group></sheet></form>'))
    ops.append(view(key+'_search',model,'<search>'+fields('name')+ ('<field name="date"/><filter name="period" string="Periode" date="date"/>' if key=='recon' else '')+'</search>'))
    ops.append(action('action_'+key,label,model))
(ROOT/'views/operations.xml').write_text('\n'.join(ops+['</odoo>']),encoding='utf-8')

menus = ['<odoo><menuitem id="root" name="Kopi Moyan" sequence="5"/>']
items = [ ('orders','Kasir prototype','cashier'),('queue','Antrean Bar / Kitchen','production,checker'),('checker','Verifikasi & Penyerahan','checker'),('menu','Katalog Menu','warehouse,manager'),('bom','Resep dan BoM','leader,manager'),('ingredients','Bahan Baku','warehouse'),('vendors','Pemasok','warehouse'),('import','Impor Sintetis','warehouse'),('receipts','Penerimaan PO','warehouse'),('scrap','Bahan Terbuang','warehouse,leader'),('pr','Pengajuan & Persetujuan PR','warehouse,manager,finance'),('po','Purchase Order','warehouse,manager,finance'),('report','Laporan Operasional','reviewer,warehouse'),('recon','Rekonsiliasi Simulasi','finance'),('incident','Audit & Insiden Prototype','reviewer,consultant') ]
for seq,(key,label,groups) in enumerate(items,1):
    groups = ','.join('group_'+r for r in groups.split(','))
    menus.append(f'<menuitem id="menu_{key}" name="{escape(label)}" parent="root" action="action_{key}" groups="{groups}" sequence="{seq*10}"/>')
menus.append('<menuitem id="menu_inventory" name="Stok Opname" parent="root" action="stock.action_view_inventory_tree" groups="group_warehouse" sequence="105"/>')
menus.append('<menuitem id="menu_users" name="Akun &amp; Hak Akses (Administrator berwenang)" parent="root" action="base.action_res_users" groups="base.group_system" sequence="200"/>')
(ROOT/'views/menus.xml').write_text('\n'.join(menus+['</odoo>']),encoding='utf-8')
