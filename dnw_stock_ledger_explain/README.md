# Stock vs Ledger Explained

Shows why the stock value and the stock account in the ledger differ, per product and document, and what is open on the interim accounts. Odoo 18, Community and Enterprise.

It explains. It never books, changes or corrects anything.

## What it does

- A report **Stock and Ledger Differences** under **Accounting > Reporting**. In Community the app is called **Invoicing**.
- **Stock accounts:** Stock Value, Ledger Value and Difference, split by reason. Each stock move is compared with its own journal entry.
- **Interim accounts:** what is open on the stock input and output accounts, split by reason. The goods of each order are compared with its bills or invoices.
- Behind each amount: the product, the document and a button to open it.
- A short hint **What to do** for each reason.

## Set up

1. Install **Stock vs Ledger Explained**. It also installs Purchase, Sales and Inventory.
2. Give the people who need it accounting rights: **Administrator** in Community, **Administrator** in Enterprise, and in Enterprise also **Read-only** or **Bookkeeper**. A user with only **Invoicing** rights does not see the menu.
3. Open **Accounting > Reporting > Stock and Ledger Differences**.

There is nothing to configure.

## How to read the screen

The report is calculated when you open it. Press **Calculate** after you change something or choose another **Date**. An empty date means now.

| Figure | Meaning |
|---|---|
| Stock Value | What Inventory says the stock is worth |
| Ledger Value | The balance of the stock valuation accounts |
| Difference | Stock Value minus Ledger Value. A positive amount means the stock is higher than the ledger |
| Interim Accounts | The balance of the stock input and output accounts |

The first table adds up to the Difference. The second table adds up to Interim Accounts. A negative open amount is a credit, for example goods received that wait for a bill.

**Open** on a row shows only its lines. **Stock Lines** and **Interim Lines** show all of them. You can filter, group, use the pivot view and use Odoo's normal export.

All reasons with examples are in the [user guide](../docs/user-guide.md).

## Limits

- It explains and never books anything.
- It is made for **Automated** inventory valuation. A product with manual valuation shows one amount, **Valuation is not automated**.
- The interim part needs Anglo-Saxon accounting on the company. Without it, bills and invoices do not use the interim accounts and that part stays empty.
- The interim part looks at the stock input and stock output accounts of the product categories. An account that is no longer on a category is not included.
- Lines on interim accounts that Odoo has fully reconciled are not shown. They add up to zero.
- A Point of Sale line is per session, not per order.
- For a past date the stock value uses the day Odoo recorded the stock move.
- Opening a document uses your own rights. You may see a document name but not be allowed to open it.
- Products valued by lot are shown per product, not per lot.
- Installing it also installs Purchase, Sales and Inventory.
- In Community, Odoo itself has no setting to turn on automated valuation. It is behind the technical right **Stock Accounting Automatic**. In Enterprise it is the setting **Automatic Accounting**.
- Speed: 100,000 stock moves with their journal entries and 5,000 open interim lines: about 2 seconds on a test database. A database where thousands of orders are open was not measured.

## Technical notes

- Temporary models only: `dnw.stock.ledger.report`, `dnw.stock.ledger.line`, `dnw.stock.ledger.summary`. The module stores nothing else and changes no Odoo method.
- Stock accounts: `stock.valuation.layer` is compared with the posted `account.move.line` of its entry, per entry, product and account.
- Interim accounts: `account.move.line` that are not fully reconciled, grouped per document and product.
- The calculation runs with system rights, because accountants may not read all stock documents. It is limited to the chosen company, which must be one of the user's companies. Record rules limit all three models to the user's companies.
- Manufacturing, landed costs, dropshipping and Point of Sale are handled when they are installed. They are not required.

## Tests

```
odoo-bin -d TEST_DATABASE -i dnw_stock_ledger_explain --test-tags /dnw_stock_ledger_explain --stop-after-init
```

The tests for manufacturing, landed costs, dropshipping and Point of Sale are skipped when those modules are not installed.

## Support and licence

[hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev), https://danielwidjojo.dev

LGPL-3. Author: Daniel Widjojo.
