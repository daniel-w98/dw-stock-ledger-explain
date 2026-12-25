# Stock vs Ledger Explained: user guide

For Odoo 20, Community and Enterprise. Free, LGPL-3.

## What it does

At month end the stock value in Inventory and the stock account in Accounting should agree. When they do not, Odoo shows one total. This module splits it into lines: the reason, the product and the document. It never books anything.

The report is under **Accounting > Reporting > Stock and Ledger Differences** (in Community: **Invoicing > Reporting**). You need the accounting **Administrator** right, or in Enterprise **Read-only** or **Bookkeeper**.

## Month-end routine

The example is the demo company Blue Harbor Supply. Its last closing is dated 30 November. It booked 4,600 for goods received and not billed: purchase orders P00002 (steel coil, 3,400) and P00003 (ball valves, 1,200).

### 1. Open the report

![The report with stock value, ledger value, difference and the reasons](../dnw_stock_ledger_explain/static/description/01_overview_ee.png)

It shows Stock Value 11,826, Ledger Value 11,646 and Difference 180. The 180 looks harmless. It is made of large amounts that go in both directions.

### 2. Look behind the amounts

Press **Show All Lines**.

![All lines with document, product, amounts, status and note](../dnw_stock_ledger_explain/static/description/02_lines_ee.png)

| Document | What happened | Reason | Difference | Status |
|---|---|---|---|---|
| P00006 | 18 water pumps received, no bill | Received, not billed | 4,680 | New |
| P00004 | 200 filters received, bill still a draft | Received, not billed | 900 | New |
| P00003 | 100 ball valves, booked by the last closing | Received, not billed | 0 | Already booked |
| P00002 | 40 coils, the bill arrived after closing | Received, not billed | -3,400 | Solved |
| S00002 | 5 water pumps delivered, not invoiced | Delivered, not invoiced | -1,300 | New |
| P00005 | 50 ball valves billed, not received | Billed, not received | -600 | New |
| Journal entry | An entry by hand on the stock account | Journal entry by hand | -150 | New |
| P00001 | Price credit of 104, nothing returned | Credit note without a return | 104 | New |
| Stock count | 12 filters fewer than expected | Stock count or scrap | -54 | New |

The Difference column adds up to 180.

### 3. Solve what you can

Work from the large amounts down.

- **Draft bill (P00004):** check and post it.
- **No bill (P00006):** enter the vendor bill, or ask the vendor for it.
- **Delivered, not invoiced (S00002):** create the customer invoice.
- **Billed, not received (P00005):** receive the goods, or ask for a credit note.
- **Entry by hand:** open it and check that it belongs on the stock account.

Open a document with the button next to its name. Press **Calculate** again when you are done.

### 4. Make the closing entry

The closing is Odoo's own function. This module does not make it.

- **Enterprise:** **Accounting > Review > Inventory > Inventory Valuation**, choose the date and press **Generate Entries**. Odoo posts the entries itself, the closing entry and its accrual entries.
- **Community:** we found no menu for this screen in Odoo 20 Community. Close as you do today. Odoo's automatic closing is also covered.

The module saves a copy of the open items when the closing entry is created. Do not edit its amounts. An edited entry shows as **Older or changed closing entry**.

### 5. Check after closing

Open the report again on the same day. With the entry posted, the Difference is 0. Lines that can still be solved show **Already booked**. Next month they show **Solved** when the bill or invoice arrives.

Odoo 20's **Generate Entries** also books accrual entries for open orders and takes them back on the next day. The report shows such an entry as **Accrual entry** until then. The open orders stay in the list. If Odoo also made a closing entry, the row **Accrual entry** changes to **Solved** when the entry is taken back, and stays until the next closing.

To see a month end later, set **Date** to the last day of the month and press **Calculate**. Bills that arrive later also change old stock values, so the figures can differ from what you saw on that day.

## All reasons

A positive amount means the stock value is higher than the ledger. The examples come from the module's automatic tests, mostly with 10 pieces at a cost of 10. "No tested example" means we have none yet.

| Reason | What it means | Example | What to do (hint on screen) |
|---|---|---|---|
| Received, not billed | Goods arrived, the vendor bill is missing or not posted | Receive 10 at 10: +100. Bill 6: +40 | Enter the vendor bill, or post the draft. |
| Billed, not received | The bill is posted, the goods are not here | Bill 10 before receipt: -100 | Receive the goods, or ask for a credit note. |
| Delivered, not invoiced | Goods left, the customer invoice is missing | Deliver 4 at cost 10: -40 | Create the customer invoice. |
| Invoiced, not delivered | The invoice is posted, the goods are still here | Invoice 4 before delivery: +40 | Deliver the goods, or credit the invoice. |
| Credit note without a return | A credit note is posted, the goods did not move | Vendor lowers a price by 2 on 10: +20. Credit 1 sold item to the customer: -10 | Return the goods, or leave it for the closing. |
| Return without a credit note | Goods came back or went back, no credit note | Return 3 to the vendor: -30. Customer returns 1: +10 | Create the credit note. |
| Price difference | Quantities agree, the bill has another value than the stock | Standard cost 10, bought 10 at 13: -30 | Compare the bill with the receipt. |
| Invoice booked another cost | Quantities agree, the customer invoice booked a cost unlike the delivery | No tested example | Compare the invoice with the delivery. |
| Invoice booked no cost | Quantities agree, the invoice booked no cost | No tested example | The product had no cost or no stock account. |
| Booked on another account | The goods are on one account and the booking on another | A bill line moved to an expense account: +100 | Check the account of the bill and the category. |
| Cost changed after delivery | The price became known after the goods had left, and Odoo did not correct the delivery. For one late bill Odoo 20 corrects it itself | Several late price changes over months | The price came later. The closing books it. |
| Stock was below zero | Goods were delivered before they were in stock | Sell 4 at cost 10, then buy at 12 and bill: -8 | Goods left too early. The closing books it. |
| Cost changed by hand | Someone typed a new cost for goods in stock | 10 pieces, cost 10 changed to 13: +30. Value of a receipt adjusted from 100 to 130: +30 | Somebody typed a cost. The closing books it. |
| Production | A manufactured product has another value than its components | Extra cost of 5 on a manufacturing order: +5 | Work cost or standard cost of the product. |
| Unbuild | Taking a product apart gave another value | No tested example | Product and components have another value. |
| Work in progress entry | A work in progress entry is on the stock account | Entry of 60 linked to a manufacturing order: +60 | Check that the entry was reversed. |
| Point of Sale session is open | Goods are sold, the session is not closed | 2 sold at cost 10: -20 | Close the session. |
| Point of Sale session | A closed session still leaves an amount | No tested example | Compare the session entry with the deliveries. |
| Transfer without an order | Goods moved without a purchase or sales order, also parts used in a repair | 2 pieces sent to a customer by a transfer: -20. 2 parts used in a repair: -20 | Goods moved without an order. Check why. |
| Stock count or scrap | A stock change with no document | Count 10 new pieces at 10: +100. Scrap 2 at cost 10: -20 | The closing books it. Check large amounts. |
| Vendor bill without an order | The product was typed on a bill with no purchase order | Bill 5 at 10: -50 | Check the receipt. There is no purchase order. |
| Customer invoice without an order | The product was typed on an invoice with no sales order | Invoice 3 at cost 10: +30 | Check the delivery. There is no sales order. |
| Tax booked on the stock account | A tax line of a bill or invoice is on the stock account | No tested example | Tax you cannot deduct. Odoo leaves it out of stock. |
| Booked at closing only | The product has periodic valuation | 10 received at 10: +100. After closing, 4 sold: -40 | Odoo books these products only at closing. |
| Product archived or no longer tracked | Odoo no longer counts the product, the ledger still has its value | 100 booked, then the product is archived: -100 | Odoo ignores the product, the ledger does not. |
| Journal entry by hand | An entry that no stock or order document created | Debit of 25 on the stock account: -25 | Check the entry. It has no stock document. |
| Accrual entry | Odoo booked an entry for open orders with **Generate Entries**, until it is taken back | 10 received, not billed: Received, not billed +100 and Accrual entry -100 | Odoo takes it back on the next day. |
| Cost change of lots | A cost gap on a product valued by lot | No tested example | Products valued by lot are not split further. |
| Older or changed closing entry | A closing entry the module has no matching copy for | Closing made before installation, bill of 100 afterwards: -100 | The next closing starts clean. |
| Rounding | Cents left from rounding | Six months of late bills on six products: less than 2 in total | Nothing to do. |
| Not explained | The module could not find the reason | No tested example | This module could not find the reason. |

## Questions and answers

**Does the module change my books?**
No. It reads. The only thing it saves is its own copy of the open items at each closing.

**The difference is 0. Is everything fine?**
Not always. Amounts can cancel each other. Look at the lines.

**I installed it today and see "Older or changed closing entry".**
Closings from before the installation have no copy. You get one line per account until the next closing.

**Why did a line disappear after closing?**
The closing booked it, and no later document can change it, for example a stock count or a price difference.

**Every product shows "Booked at closing only".**
Your products use periodic valuation. The module is made for perpetual valuation.

**Can I see which product is behind a Point of Sale line?**
No. A Point of Sale line is per session. A session can have several entries, for example sales and refunds. Each belongs to its session.

**Can the accountant open every document?**
The names are always shown. Opening needs the normal rights for that document.

**Odoo 20 already shows some reasons. Why this module?**
Odoo 20 shows four reasons itself, as totals. It does not split the difference by product and document. This version of the module is for Odoo 20 only.

## Contact

Free help by email with a problem in the module: hello@danielwidjojo.dev. Website: https://danielwidjojo.dev
