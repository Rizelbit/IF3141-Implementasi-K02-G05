# Kopi Moyan POS Bridge (optional)

Odoo 17 Community OWL ProductScreen pager, receipt pager and exact-payment
validation, plus a server bridge into `moyan.order` for native paid POS orders.
Install only after the core and configure the POS bridge flag explicitly.

Supported scope: online sync; master menu prices; no taxes/discount/refund/combo;
one payment; cash exact or electronic payment named SIMULASI (no actual bank).
Cashier requires both native POS permissions and Kopi Moyan cashier group.

Backend remains the main acceptance path. Runtime OWL/POS synchronization and
rollback-on-stock-error need validation on the group's image before claiming
this bridge verified. No Enterprise Preparation Display. See
[demo guide](../../docs/moyan/M5_DEMO_GUIDE.md).
