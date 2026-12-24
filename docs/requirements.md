# Stock vs Ledger Explained: requirements

Odoo 18, Community and Enterprise. Module `dnw_stock_ledger_explain`.

## Background

A company has two numbers for its stock: the value in Inventory and the balance of the stock accounts in Accounting. With automated valuation, Odoo 18 books one entry per stock move, so both should agree. In practice entries are deleted, changed, reversed, left in draft or typed by hand. Odoo then shows two totals and no reason.

The interim accounts have the same problem. They should become empty when an order is received and billed, or delivered and invoiced. In practice a balance stays, and nobody knows which orders it belongs to.

A small total can hide large items. In the demo company the difference is 10. Behind it are, among others, a missing entry of 4,680 and an entry by hand of 4,870.

**Goal:** split both balances into lines with a reason, a product and a document.

**Users:** accountants and bookkeepers who close the month in a company with stock.

## Gap

| Need | Standard Odoo 18 | Module adds |
|---|---|---|
| Know why stock and ledger differ | A valuation report and a ledger, not compared | Reason, product and document |
| Know what is open on the interim accounts | A list of journal items | Reason per order, with the open quantity |
| Know what to do | Nothing | A short hint per reason |

Free modules from the Odoo Community Association cover parts of this. For Odoo 18, `stock_account_valuation_report` compares stock and ledger per product, without a reason or document. `purchase_unreconciled` lists open interim items of purchase orders. We found no free module that names the reason. Our search was not complete.

## Requirements

Unless said otherwise, a product has average cost 10 and automated valuation. For stock accounts, amounts are Stock Value minus Ledger Value. For interim accounts, amounts are the balance.

**LED-01 Explain only** (must). The module creates and changes no journal entry, stock move or document.
Accept: opening and calculating the report leaves the accounting as it was.

**LED-02 The totals are right** (must). Stock Value is what Odoo shows on its products. Ledger Value is the balance of the stock accounts. The lines add up to the Difference, and the interim lines add up to the balance of the interim accounts.
Accept: many random receipts, deliveries, counts and cost changes leave no line. After ten damaged or typed entries there are exactly ten lines, and the totals still agree.

**LED-03 Damaged entries** (must).
Accept: receive 10. Delete its entry: No journal entry, +100. Set it to draft: Entry not posted, +100. Change it to 80: Entry with another amount, +20. Reverse it: Entry was reversed, +100.

**LED-04 Dates** (must). A report for a date uses the stock moves and entries up to that date.
Accept: received today, entry dated last month. The report for last month shows Entry in another period, -100. The report for now shows nothing.

**LED-05 Accounts** (must).
Accept: the stock account of a category is changed after a receipt. The report shows Booked on another account, +100 on the new and -100 on the old account. A product that moves to another category leaves nothing open.

**LED-06 Manual valuation** (must). Such a product shows one amount.
Accept: 6 pieces at 10 give Valuation is not automated, +60. After the switch to automated nothing is left.

**LED-07 Entries without stock** (must).
Accept: a debit of 25 gives Journal entry by hand, -25. A bill line on the stock account gives Bill or invoice on stock account.

**LED-08 Purchases on the interim account** (must). Received and billed quantities of the order are compared.
Accept:
- 10 received, no bill: Received, not billed, -100. A draft bill adds the note "A draft bill exists". 4 billed: -60. All billed: no line.
- 10 billed before receipt: Billed, not received, 100.
- 3 returned after the bill: Return without a credit note, 30.
- 2 credited without a return: Credit note without a return, -20.
- Same quantity, other amount: Price or cost difference.

**LED-09 Sales on the interim account** (must). Delivered and invoiced quantities of the order are compared.
Accept:
- 4 delivered, not invoiced: 40.
- 4 invoiced before delivery: -40.
- 1 returned after the invoice: Return without a credit note, -10.

**LED-10 Units** (must). Quantities are shown in the product's unit.
Accept: 2 dozen ordered at 120 per dozen and received gives quantity 24, -240. After billing 1 dozen, quantity 12, -120.

**LED-11 Other apps** (should). Only when the app is installed.
Accept:
- Landed costs: bill 45, landed cost 40: Landed cost, 5. The document of its stock lines is the landed cost.
- Manufacturing: nothing is open on the stock account. Without a production account, the interim lines name the manufacturing order.
- Dropshipping: the purchase order shows -40 and the sales order 40. After bill and invoice nothing is open.
- Point of Sale: an open session with 2 sold shows 20. After closing nothing is open.

**LED-12 Access** (must). Users with accounting rights can use the report without Inventory, Purchase or Sales rights. Only companies of the user can be calculated. Figures of companies are never mixed.
Accept: a sales and inventory manager without accounting rights is refused. An accountant is refused for another company.

**LED-13 Screen** (must). Stock Value, Ledger Value, Difference and Interim Accounts, and one table each for stock and interim accounts. Open shows the lines of a row. A line opens its document.
Accept: the line of a purchase order shows its number, and the button opens that order.

## Out of scope and known limits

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
- Booking or correcting anything.
