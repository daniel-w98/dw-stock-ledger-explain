# Stock vs Ledger Explained: requirements

Odoo 20, Community and Enterprise. Module `dnw_stock_ledger_explain`.

## Background

A company has two numbers for its stock: the value in Inventory and the balance of the stock accounts in Accounting. At month end they should agree. When they do not, Odoo 20 shows totals per account, with four accruals, and books them with its closing. It does not split them by product, document and reason.

A small total can hide large items. In the demo company the difference is 180. Behind it are, among others, 4,680 of goods received without a bill and 1,300 of goods delivered without an invoice.

**Goal:** split the difference into lines with a reason, a product and a document, and show what changed since the last closing.

**Users:** accountants and bookkeepers who close the month in a company with stock.

## Gap

| Need | Standard Odoo 20 | Module adds |
|---|---|---|
| Know what the difference is made of | Totals per account and four accruals | Reason, product and document |
| Know what is new since the last closing | Nothing | A copy at each closing and a status per line |
| Know what to do | Nothing on this total | A short hint per reason |

Enterprise has lists of goods waiting for a bill or invoice. They are not split per product in the difference.

## Requirements

Amounts are Stock Value minus Ledger Value. Unless said otherwise, a product has average cost 10 and perpetual valuation.

**LED-01 Explain only** (must). The module creates and changes no journal entry, stock move or document. It stores only its own copy of the open items at each closing.
Accept: opening and calculating the report leaves the accounting as it was.

**LED-02 The total is right** (must). Per stock account, the lines add up to what Odoo's own closing would book. Accounts are shown apart.
Accept: one account with +100 and another with -100 show two lines, and the Difference at the top is 0.

**LED-03 Copy at each closing** (must). The open items are saved with every closing entry made by Odoo's closing function, also the automatic one. The copy counts only while the entry is posted and not reversed.
Accept: a draft closing entry changes nothing. After posting it, the lines are booked. After reversing it, setting it to draft or deleting it, the item of 100 is open again.

**LED-04 Status** (must). Each line is New, Changed, Solved or Already booked, compared with the last closing.
Accept: 10 received, then closing: Already booked, 100, Difference 0. Then the bill: Solved, -100. After the next closing the line is gone.

**LED-05 Finished items leave** (must). After a closing, only items that a later document can still change stay visible.
Accept: four months, each with goods received and not billed and a closing: each month shows only its own amount.

**LED-06 Purchases** (must). Received and billed quantities of the order are compared.
Accept:
- 10 received, no bill: Received, not billed, +100. A draft bill adds the note "A draft bill exists". The posted bill removes the line.
- 10 billed before receipt: Billed, not received, -100.
- 10 received, 6 billed: +40.
- 10 received and billed, 3 returned: Return without a credit note, -30.
- Price lowered by 2 with a credit note: Credit note without a return, +20.

**LED-07 Sales** (must). Delivered and invoiced quantities of the order are compared.
Accept:
- 4 delivered, not invoiced: -40.
- 4 invoiced before delivery: +40.
- 1 returned after the invoice: Return without a credit note, +10.
- 1 credited without a return: Credit note without a return, -10.
- Delivered on one line and invoiced on another line of the same order: nothing is open.

**LED-08 Without an order or stock document** (must).
Accept: a bill of 5 at 10 gives Vendor bill without an order, -50. An invoice of 3 gives Customer invoice without an order, +30. A debit of 25 on the stock account gives Journal entry by hand, -25. A count of 10 gives Stock count or scrap, +100. A transfer of 2 without an order gives Transfer without an order, -20. A scrap of 2 gives Stock count or scrap, -20, on the scrap move, also in manufacturing. A count that books itself through the loss account of the location gives nothing.

**LED-09 Accounts and tracking** (must).
Accept: a bill line moved to an expense account gives Booked on another account, +100. A changed category account shows +100 and -100 on the two accounts. An archived product with 100 booked gives Product archived or no longer tracked, -100.

**LED-10 Periodic valuation** (must). Such a product shows one amount, Booked at closing only.
Accept: 10 received gives +100. After the closing nothing. After selling 4, -40.

**LED-11 Units** (must). Quantities are shown in the product's unit.
Accept: 2 dozen ordered at 120 per dozen and received gives quantity 24, +240. After billing 1 dozen, quantity 12, +120.

**LED-12 Cost changes** (must). A gap between today's stock value and the values of the moves is split by cause.
Accept:
- 4 of 10 sold at 10, then the bill says 15: nothing is open, because Odoo 20 corrects the delivery itself (average and FIFO). Several late price changes can still give Cost changed after delivery.
- 10 in stock, cost typed from 10 to 13: Cost changed by hand, +30.
- The value of a billed receipt adjusted from 100 to 130: Cost changed by hand, +30, on the purchase order.
- Sold 4 at cost 10 before buying at 12 and billing: Stock was below zero, -8 (average).
- Standard cost 10, bought 10 at 13 and billed: Price difference, -30. With a price difference account on the category: nothing.
- Late price, typed cost and stock below zero on one product are shown apart.
- A product valued by lot shows the whole gap as Cost change of lots.

**LED-12a Shared entries** (must). One journal entry can cover several moves, orders or costs.
Accept: two orders on one bill, a count of two products in one entry and a landed cost with two cost lines leave nothing open.

**LED-13 Other apps** (should). Only when the app is installed.
Accept:
- Manufacturing: no extra cost gives nothing; extra cost 5 gives Production, +5; a work in progress entry of 60 is shown on the manufacturing order.
- Landed costs: nothing is open, also for goods already sold.
- Dropshipping: nothing is open after receipt and after the bill.
- Subcontracting: 2 at 7 received shows Received, not billed, +14 on the purchase order.
- Kits: the sales order shows the quantity of kits.
- Repairs: 2 parts used gives Transfer without an order, -20, on the repair order.
- Point of Sale: an open session with 2 sold shows -20. After closing the session the line is Solved. A session can have several entries (sales, refunds), each belongs to its session.

**LED-14 Past dates and old closings** (must). A report for a date uses the data up to that date and the last copy before it.
Accept: a closing made before installation gives one line, Older or changed closing entry, until the next closing. Twelve closings are all recognised.

**LED-15 Access** (must). Accounting Administrators, and in Enterprise also Read-only and Bookkeeper users, can use the report without Inventory, Purchase or Sales rights. Only companies of the user can be calculated. Figures of companies are never mixed.
Accept: a sales and inventory manager without accounting rights is refused. An accountant is refused for another company.

**LED-16 Screen** (must). Stock Value, Ledger Value, Difference, Last Closing and a row per account and reason with At Last Closing, Now, Difference, What to do and Lines. Open shows the lines of a row. Show All Lines shows all, with filters, grouping and pivot. A line opens its document.
Accept: the line of a purchase order shows its number, and the button opens that order.

## Out of scope and known limits

- Booking or correcting anything.
- Older Odoo versions.
- Splitting products valued by lot, or Point of Sale sessions, further.
- A full explanation for periodic valuation.
- Explaining closings made before the installation.
- A report for a past date can differ from what was seen on that day.
- Speed with large databases has not been measured on Odoo 20.
- An accrual entry of Odoo 20 covers all open orders of a kind in one sum. The report shows it as one row, **Accrual entry**, and does not split it by order.
- Installing also installs Purchase, Sales and Inventory.
