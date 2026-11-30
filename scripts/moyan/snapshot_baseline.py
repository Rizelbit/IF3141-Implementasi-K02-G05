"""Export committed baseline addon sources to OS temp (no database/dump/secrets).

Prints the bind-mount path; inspect the commit before using for upgrade tests.
"""
from pathlib import Path
import subprocess
import tempfile
import sys

commit=sys.argv[1] if len(sys.argv)>1 else '0ce8258'
subprocess.run(['git','cat-file','-e',commit+'^{commit}'],check=True)
paths=subprocess.check_output(['git','ls-tree','-r','--name-only',commit,'custom_addons/moyan_operations','custom_addons/moyan_dev_fixture'],text=True).splitlines()
if not paths: raise SystemExit('No baseline addons in this commit')
target=Path(tempfile.mkdtemp(prefix='moyan-upgrade-baseline-'))
for path in paths:
    dest=target/path
    if not dest.resolve().is_relative_to(target.resolve()): raise ValueError('Unexpected path')
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(subprocess.check_output(['git','show',commit+':'+path]))
print((target/'custom_addons').as_posix())
