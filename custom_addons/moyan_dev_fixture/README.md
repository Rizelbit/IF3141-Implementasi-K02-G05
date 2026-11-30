# Kopi Moyan DEV fixture — synthetic data only

Install after `moyan_operations` on a disposable database. Stable XML IDs and
noupdate/initialization markers prevent upgrade from repeating stock setup.
Core is independent of this addon and creates no example transactions.

Existing KM-001–KM-005 are legacy examples, not evidence of integrated stock.
New MOY-DEMO-NEW is a draft integrated cash order for two coffees: with 11 kg
starting stock, 0.20 kg per portion consumes 0.40 kg when payment is confirmed.
Native PO fixture: 10 kg ordered, 6 received and 4 backordered. Receipt/count
setup uses native inventory workflows. Do not reset these records by upgrading.

No fixed credentials, genuine suppliers, real ESB/payment data or external bank
connections. Create short-lived role accounts only in the dev environment.

[Demo guide](../../docs/moyan/M5_DEMO_GUIDE.md) and
[screenshot routes](../../docs/moyan/SCREENSHOT_ROUTES.md).
