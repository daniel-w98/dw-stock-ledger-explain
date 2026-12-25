# Stock vs Ledger Explained

Shows why the stock value and the stock account in the ledger differ, per product and document. Odoo 20, Community and Enterprise.

It explains. It never books, changes or corrects anything.

## What it does

- A report **Stock and Ledger Differences** under **Accounting > Reporting**. In Community the app is called **Invoicing**.
- Three figures: **Stock Value**, **Ledger Value** and **Difference**.
- The difference per stock account and reason, with a short hint **What to do**.
- Behind each amount: the product, the document and a button to open it.
- A copy of the open items at each stock closing, so the next report shows what is new, changed or solved.

## Set up

1. Install **Stock vs Ledger Explained**. It also installs Purchase, Sales and Inventory.
2. Give the people who need it accounting rights: **Administrator** in Community and Enterprise, or **Read-only** or **Bookkeeper** in Enterprise. A user with only Invoicing rights does not see the menu.
3. Open **Accounting > Reporting > Stock and Ledger Differences**.

There is nothing to configure. The module is made for products with **Perpetual (at invoicing)** valuation.

## How to read the screen

The report is calculated when you open it. Press **Calculate** after you change something or choose another **Date**. An empty date means now.

| Figure | Meaning |
|---|---|
| Stock Value | What Inventory says the stock is worth |
| Ledger Value | The balance of the stock accounts |
| Difference | Stock Value minus Ledger Value. A positive amount means the stock is higher than the ledger |
| Last Closing | The closing entry that the report compares with |

In the list:

| Column | Meaning |
|---|---|
| At Last Closing | What was open for this line when the last closing was made, and so was booked by it |
| Now | What is open for this line now |
| Difference | Now minus At Last Closing. Together these make the Difference at the top |
| Quantity | For purchase and sales orders: received or delivered minus billed or invoiced |
| Status | See below |
| Note | For example "A draft bill exists" |

| Status | Meaning |
|---|---|
| New | Nothing was booked for this line at the last closing |
| Changed | The amount is not the same as at the last closing |
| Solved | It was open at the last closing and is now gone |
| Already booked | Still open, but the last closing has booked it. Its Difference is 0 |

After a closing, a line stays visible only when a later document can still change it: goods, bills, invoices, returns or credit notes still to come, an open Point of Sale session, or work in progress. Other lines, such as a price difference or a stock count, are finished when the closing books them.

**Show All Lines** gives the full list. You can filter, group by account, reason, product or status, use the pivot view and use Odoo's normal export. **Open** on a row shows only its lines.

All reasons with examples are in the [user guide](../docs/user-guide.md).

## Limits

- It explains and never books anything.
- It is for Odoo 20 only. Odoo 20 shows four reasons itself, but does not split the difference by product and document.
- Odoo 20 corrects the entry of a delivery itself when the bill comes later with another price. **Cost changed after delivery** does not appear for that case. It can still appear with several late price changes.
- Odoo 20's **Generate Entries** also books accrual entries for open orders and takes them back on the next day. The report shows such an entry as **Accrual entry** until then. The open orders stay in the list.
- It is made for perpetual valuation. With periodic valuation every product shows one amount, **Booked at closing only**.
- A closing made before the installation gives one line per account, **Older or changed closing entry**, until the next closing.
- Products valued by lot are not split further.
- A report for a past date can differ from what you saw on that day, because bills that arrive later also change old stock values.
- Installing it also installs Purchase, Sales and Inventory.
- Opening a document uses your own rights. You may see a document name but not be allowed to open it.
- For kits on a past date, the amount is right but the quantity is today's.
- When the cost method of a category changed after stock moves, the effect shows as **Cost changed after delivery**. The total stays right.
- Speed was not measured on Odoo 20. For large databases, check the memory limits of your server first.

## Technical notes

- Temporary models: `dnw.stock.ledger.report`, `dnw.stock.ledger.line`, `dnw.stock.ledger.summary`.
- Stored models: `dnw.stock.ledger.snapshot`, `dnw.stock.ledger.snapshot.line` (the copy made at each closing).
- Extended method: `res.company.action_close_stock_valuation`, which also covers the automatic closing.
- Closing entries are recognised by the mark Odoo 20 sets on them.
- The calculation runs with system rights, because accountants may not read all stock documents. It is limited to the chosen company, which must be one of the user's companies. Access rules limit all five models to the user's companies.
- Manufacturing, repairs, Point of Sale and landed costs are handled when they are installed. They are not required.

## Tests

```
odoo-bin -d TEST_DATABASE -i dnw_stock_ledger_explain --test-tags /dnw_stock_ledger_explain --stop-after-init
```

The tests for manufacturing, repairs, landed costs, dropshipping, subcontracting, kits and Point of Sale are skipped when those modules are not installed.

## Support and licence

hello@danielwidjojo.dev

LGPL-3. Author: Daniel Widjojo.
