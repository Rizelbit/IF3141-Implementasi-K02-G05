# Kopi Moyan

Odoo 17 Community: product and purchase view extensions; prototype cashier,
production queue, checker, two-stage PR approval, synthetic import validation,
reconciliation and incident handling. Native login, users, BoM, purchasing,
receipts, scrap and inventory count are retained.

Install `moyan_operations` then optionally **DEV ONLY** `moyan_dev_fixture`.
No production/demo records or users are created by this core addon.

See `docs/moyan/SCREENSHOT_ROUTES.md` in repository root for all UC-01–UC-17
routes, roles, limitations and commands. Kasir is a backend prototype, not
an extension of POS OWL/assets; native POS does not carry the pager field.

Regenerate XML/ACL after changing specs with `python scripts/moyan/build_views.py`.
Then run `python scripts/moyan/check_static.py` and Odoo upgrade/tests.
