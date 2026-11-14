# DEV ONLY — synthetic Kopi Moyan fixtures

Install only on a disposable development/screenshot database after the core
addon. XML is loaded from manifest `data` despite `--without-demo=all`.
Stable XML IDs, noupdate and the setup marker prevent duplicate initial stock,
PO or receipts during upgrades. The helper uses native purchase and stock
methods to confirm a 10 kg PO and receive 6 kg with a 4 kg backorder.

No users, passwords, genuine suppliers, genuine ESB or payment data are seeded.
Changes made while exercising screens persist; upgrading does not reset them.
Never use uninstall/reinstall as a reset on a database containing other work.

See repository `docs/moyan/SCREENSHOT_ROUTES.md` for fixture states and limits.
