def migrate(cr, version):
    # Create the column before ORM schema initialisation so the new UI default
    # 'integrated' can never opt old paid rows into automatic consumption.
    cr.execute('ALTER TABLE moyan_order ADD COLUMN IF NOT EXISTS flow_version varchar')
    cr.execute("UPDATE moyan_order SET flow_version='legacy' WHERE flow_version IS NULL")
