# Kopi Moyan Operations — Odoo 17 Community

Backend cashier with guarded payment workflow, exact cash, labelled electronic
simulation, native BOM/UoM consumption and stock moves, receipt report, station
queues, procurement approvals, CSV imports, reconciliation, inventory counts,
report/export and immutable operational audit.

Install core first, then optional DEV fixture. Optional `moyan_pos_bridge` adds
native POS pager/receipt assets and forwards supported paid orders to this
backend; it does not provide Enterprise Preparation Display or a bank connector.

New flow: cashier → pending/confirmed payment → atomic ingredient moves →
production → Checker/manual pager → Service. Legacy paid orders are preserved
without retroactive stock moves. Upgrade migration version: 17.0.2.0.0.

Repository documentation (paths relative to this README):

- [Implementation status](../../docs/moyan/M5_IMPLEMENTATION_STATUS.md)
- [Install, upgrade, acceptance tests and demonstration](../../docs/moyan/M5_DEMO_GUIDE.md)
- [Feature/UC/FR screenshot routes](../../docs/moyan/SCREENSHOT_ROUTES.md)

Regenerate views/security with `python scripts/moyan/build_views.py` from root.
Run `python scripts/moyan/test_local.py`; then Odoo tests with `--dev=xml`.
Docker/ORM/OWL/PDF acceptance was **not available** on the 30 November session;
see status for exact verification limits. No accounts/demo transactions in core.
