# Stock vs Ledger Explained: user guide

For Odoo 17, Community and Enterprise. Free, LGPL-3.

## What it does

With automated valuation, Odoo 17 books a journal entry for each stock move. The stock value in Inventory and the stock account in Accounting should then agree. They stop agreeing when an entry is missing, changed, reversed or typed by hand. Odoo does not show where. This module does: the reason, the product and the document.

It also shows why the interim accounts (stock input and stock output) are not empty. It never books anything.

The report is under **Accounting > Reporting > Stock and Ledger Differences** (in Community: **Invoicing > Reporting**). You need accounting rights: **Billing Administrator** in Community, **Accountant** in Enterprise, and in Enterprise also **Read-only** or **Bookkeeper**.

## Month-end routine

The example is the demo company Blue Harbor Supply in December.

### 1. Open the report

![The report with stock value, ledger value, difference, interim accounts and the reasons](../dnw_stock_ledger_explain/static/description/01_overview_ee.png)

It shows Stock Value 13,444, Ledger Value 13,434 and Difference 10. The 10 looks harmless. It is made of large amounts that go in both directions.

### 2. Look behind the stock accounts

Press **Stock Lines**.

![Lines of the stock accounts with document, product and amounts](../dnw_stock_ledger_explain/static/description/02_lines_ee.png)

| Document | What happened | Reason | Difference |
|---|---|---|---|
| WH/IN/00005 | 18 water pumps received, the entry was deleted | No journal entry | 4,680 |
| WH/IN/00003 | 100 ball valves received, the entry was set to draft | Entry not posted | 1,200 |
| WH/IN/00004 | 200 filters worth 900, somebody typed 90 in the entry | Entry with another amount | 810 |
| Stock entry | The entry of a delivery was reversed, the goods did not come back | Entry was reversed | -1,300 |
| Vendor bill | Freight of 600 booked straight on the stock account | Bill or invoice on stock account | -600 |
| Two entries | Customs duty 250 and a "stock correction" of 4,870 | Journal entry by hand | -5,120 |
| Carton box | A category with manual valuation | Valuation is not automated | 340 |

The Difference column adds up to 10. The "stock correction" was typed to make the total fit. It hid the real problems.

### 3. Look behind the interim accounts

Go back and press **Interim Lines**.

![Lines of the interim accounts with order, product, open quantity and open amount](../dnw_stock_ledger_explain/static/description/03_interim_ee.png)

| Document | What happened | Reason | Open amount |
|---|---|---|---|
| P00008 | 10 coils received, the bill is still a draft | Received, not billed | -850 |
| P00004 | 200 filters received, no bill. The amount is 90 because of the typing error above | Received, not billed | -90 |
| P00009 | 50 ball valves billed, not received | Billed, not received | 600 |
| S00004 | 20 ball valves delivered, not invoiced | Delivered, not invoiced | 240 |

### 4. Solve what you can

Work from the large amounts down. Open a document with the button next to its name. The column **Journal Entry** names the entry to look at. Press **Calculate** again when you are done.

- **Draft entry:** post it.
- **Changed entry:** set it to draft, correct the amount and post it.
- **Missing or reversed entry:** book it again by hand. Ask your accountant first.
- **Entry by hand:** check why it was made. Reverse it when it only covered a problem you have now solved.
- **Draft or missing bill:** check and post it.

An entry that you book by hand shows as its own line, **Journal entry by hand**, with the opposite amount. The Difference is then right, but both lines stay visible. Post or correct the original entry when you can.

### 5. Look at an earlier month

Set **Date** to the last day of the month and press **Calculate**. The report uses the stock moves and entries up to that day.

## All reasons: stock accounts

A positive amount means the stock value is higher than the ledger. The examples come from the module's automatic tests, mostly with 10 pieces at a cost of 10.

| Reason | What it means | Example | What to do (hint on screen) |
|---|---|---|---|
| No journal entry | Stock changed, but there is no entry | Entry of a receipt deleted: +100 | Stock changed, but nothing was booked. Book it by hand. |
| Entry not posted | The entry is a draft or cancelled | Entry of a receipt set to draft: +100 | Post the entry. |
| Entry in another period | The stock moved before your date and the entry is later, or the other way round | Receipt today, entry dated last month, report for last month: -100 | Stock and entry have dates on two sides of your date. |
| Booked on another account | The category had another stock account at that time | Account of the category changed: +100 on the new account, -100 on the old one | The category had another account. Move the balance. |
| Entry with another amount | Somebody changed the entry | 100 changed to 80: +20 | Somebody changed the entry. Correct it. |
| Entry was reversed | The entry was reversed, the goods stayed | Entry of a receipt reversed: +100 | The stock did not go back. Book the entry again. |
| Valuation is not automated | The category has manual valuation | 6 pieces at 10: +60 | Odoo does not book these products. Book them by hand. |
| Bill or invoice on stock account | A bill or invoice line uses the stock account | Bill line of 40: -40 | Move the amount to the stock input or output account. |
| Exchange difference | An exchange entry is on the stock account | No tested example | Move the amount to the exchange account. |
| Journal entry by hand | An entry that no stock move created | Debit of 25: -25 | Check the entry. It has no stock value. |
| Rounding | Cents left from rounding | No tested example | Nothing to do. |

## All reasons: interim accounts

The amount is the balance on the account: negative is a credit, positive a debit.

| Reason | What it means | Example | What to do (hint on screen) |
|---|---|---|---|
| Received, not billed | Goods arrived, the vendor bill is missing or not posted | Receive 10 at 10: -100. Bill 4: -60 | Enter the vendor bill, or post the draft. |
| Billed, not received | The bill is posted, the goods are not here | Bill 10 before receipt: 100 | Receive the goods, or ask for a credit note. |
| Delivered, not invoiced | Goods left, the customer invoice is missing | Deliver 4 at cost 10: 40 | Create the customer invoice. |
| Invoiced, not delivered | The invoice is posted, the goods are still here | Invoice 4 before delivery: -40 | Deliver the goods, or credit the invoice. |
| Credit note without a return | A credit note is posted, the goods did not move | Vendor credits 2 of 10: -20 | Return the goods, or write the amount off. |
| Return without a credit note | Goods went back or came back, no credit note | Return 3 to the vendor: 30. Customer returns 1: -10 | Create the credit note. |
| Price or cost difference | Quantities agree, the amounts do not | Entry of a receipt changed to 90, bill of 100: 10 | Quantities agree. Reconcile and write the rest off. |
| Landed cost | Vendor bill and landed cost have other amounts, or are not linked | Bill 45, landed cost 40: 5 | Link the vendor bill to the landed cost. |
| Production | A manufacturing order without a cost account uses the interim accounts | Components 60 out, product 60 in: 60 and -60 | Set a production account on the category. |
| Point of Sale session | Goods are sold, the session is not closed | 2 sold at cost 10: 20 | Close the session. If it is closed, compare its entry. |
| Transfer without an order | Goods moved without a purchase or sales order | Receipt of 10 without an order: -100 | Goods moved without an order. Write the amount off. |
| Stock count or scrap | The loss location has no account, so Odoo uses the interim accounts | Count 5 new pieces: -50 | Set an account on the inventory loss location. |
| Bill or invoice on stock account | A bill or invoice without an order | No tested example | Bill or invoice without an order. Check the goods. |
| Journal entry by hand | An entry that no order or stock move created | Debit of 25: 25 | Check the entry. It has no stock document. |

## Questions and answers

**Does the module change my books?**
No. It only reads. It stores nothing except the temporary report on your screen.

**The difference is 0. Is everything fine?**
Not always. Amounts can cancel each other. Look at the lines.

**The interim part is empty, but the accounts have a balance.**
Check that Anglo-Saxon accounting is on for the company, and that the accounts are the stock input and output accounts of a product category.

**Every product shows "Valuation is not automated".**
The category has **Inventory Valuation** Manual. In Community, Odoo itself has no setting to turn on automated valuation. It is behind the technical right **Stock Accounting Automatic**. In Enterprise it is the setting **Automatic Accounting**. The [functional tests](functional-tests.md) list the steps. Changing the valuation of a category with stock creates journal entries, so ask your accountant first.

**The same problem shows in both tables. Is that right?**
Yes. When somebody changes the entry of a receipt, both the stock account and the interim account get another amount.

**Can I see which product is behind a Point of Sale line?**
The line names the session and the product, not the single order.

**Can the accountant open every document?**
The names are always shown. Opening needs the normal rights for that document.

**Is it the same report as on Odoo 19?**
No. Odoo 17 books every stock move. Odoo 19 books at the invoice and at the closing. The purpose is the same, the reasons are different.

## Contact

Free help by email with a problem in the module: hello@danielwidjojo.dev. Website: https://danielwidjojo.dev
