"""Pipe to docker compose exec -T web python3 before creating test DBs."""
import os
import psycopg2

targets=['moyan_m5_clean_k02g05_20261130','moyan_m5_upgrade_k02g05_20261130']
with psycopg2.connect(host=os.environ['HOST'],user=os.environ['USER'],password=os.environ['PASSWORD'],dbname='postgres') as conn:
 with conn.cursor() as cur:
  cur.execute('SELECT datname FROM pg_database WHERE datname=ANY(%s)',[targets])
  used=[row[0] for row in cur.fetchall()]
if used:
 raise SystemExit('STOP: target already exists: '+', '.join(used)+'. Verify ownership or choose fresh names; never reset automatically.')
print('Available disposable database names:',', '.join(targets))
