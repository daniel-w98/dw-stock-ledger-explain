# Stock vs Ledger Explained: functional tests

These tests show that the module does its job. Use a test database, never your real one.

## Before you start

1. Use an empty test company with a chart of accounts and no stock.
2. Install **Stock vs Ledger Explained**. In Enterprise also install **Accounting**.
3. "You" means a user with accounting rights (**Administrator** in Community, **Administrator** in Enterprise) who may also use Purchase, Sales and Inventory.
4. Turn on automated valuation. **Enterprise:** in **Accounting > Configuration > Settings**, turn on **Automatic Accounting**. **Community:** Odoo has no setting for this. Turn on developer mode, open **Settings > Users & Companies > Groups** and add your user to **Technical / Stock Accounting Automatic** and **Technical / Show Full Accounting Features**.
5. **Product category:** create "Test average" with **Costing Method** Average Cost (AVCO) and **Inventory Valuation** Automated. Choose a stock valuation account, a stock input account and a stock output account. The last two must allow reconciliation.
6. **For each test, make a new product:** Product Type **Goods**, tick **Track Inventory**, category "Test average", **Cost** 10, no sales or purchase taxes. **Control Policy** On received quantities and **Invoicing Policy** Delivered quantities, unless the test says otherwise.
7. **Buy:** create a purchase order with price 10, confirm it, open the receipt and validate it.
8. **Sell:** create a sales order with price 100, confirm it, open the delivery and validate it.

**How to check:** open **Accounting > Reporting > Stock and Ledger Differences** (Community: **Invoicing > Reporting**), press **Calculate**, then **Stock Lines** or **Interim Lines**. Find the line of your document. "No line" means there is no line for that product.

The expected amounts are per line. The figures at the top add up all tests you have done.

## Tests

### FT-LED-01 Nothing is open
Requirements: LED-02
- Steps: buy 10, create and confirm the bill. Sell 4, create and confirm the invoice.
- Expected: no line in both lists.

### FT-LED-02 Entry set to draft
Requirements: LED-03
- Steps: buy 10. Open the receipt, press **Valuation**, open the journal entry and press **Reset to Draft**. Check. Post it. Check.
- Expected: first Entry not posted, Difference 100, document is the receipt. Then no line in Stock Lines.

### FT-LED-03 Entry changed
Requirements: LED-03
- Steps: buy 10. Set its entry to draft, change both amounts to 80, post it.
- Expected: Entry with another amount, Stock Value 100, Ledger Value 80, Difference 20.

### FT-LED-04 Entry reversed
Requirements: LED-03
- Steps: buy 10. Reverse its entry with **Reverse Entry**.
- Expected: Entry was reversed, Difference 100. The note names the first entry.

### FT-LED-05 Manual valuation
Requirements: LED-06
- Steps: make a category with **Inventory Valuation** Manual and a product in it with cost 10. Count 6 pieces.
- Expected: Valuation is not automated, Difference 60.

### FT-LED-06 Journal entry by hand (Enterprise)
Requirements: LED-07
- Steps: create a journal entry that debits the stock valuation account with 25, against an expense account, and post it.
- Expected: Journal entry by hand, Difference -25, document is the entry.

### FT-LED-07 Received, not billed
Requirements: LED-08, LED-13
- Steps: buy 10. Check. Create the bill and leave it in draft. Check. Confirm the bill. Check.
- Expected: first Received, not billed, Open Quantity 10, Open Amount -100. Then the same with note "A draft bill exists". Then no line. The button next to the document opens the purchase order.

### FT-LED-08 Partly billed
Requirements: LED-08
- Steps: buy 10. Bill only 4 and confirm.
- Expected: Received, not billed, Open Quantity 6, Open Amount -60.

### FT-LED-09 Billed, not received
Requirements: LED-08
- Steps: set **Control Policy** to On ordered quantities. Confirm an order of 10, do not receive. Create and confirm the bill. Check. Validate the receipt. Check.
- Expected: first Billed, not received, Open Quantity -10, Open Amount 100. Then no line.

### FT-LED-10 Return to the vendor
Requirements: LED-08
- Steps: buy 10, confirm the bill. On the receipt, press **Return**, return 3 and validate. Check. Create a credit note on the bill for 3 and confirm it. Check.
- Expected: first Return without a credit note, Open Amount 30. Then no line.

### FT-LED-11 Delivered, not invoiced
Requirements: LED-09
- Steps: buy 10 and confirm the bill. Sell 4. Check. Create and confirm the invoice. Check.
- Expected: first Delivered, not invoiced, Open Quantity 4, Open Amount 40. Then no line.

### FT-LED-12 Invoiced, not delivered
Requirements: LED-09
- Steps: set **Invoicing Policy** to Ordered quantities. Buy 10 and confirm the bill. Confirm a sales order of 4, do not deliver. Create and confirm the invoice. Check. Validate the delivery. Check.
- Expected: first Invoiced, not delivered, Open Amount -40. Then no line.

### FT-LED-13 Past date
Requirements: LED-04
- Steps: buy 10 today. Set **Date** to yesterday and press **Calculate**.
- Expected: no line for this product. The figures at the top are those of yesterday.

### FT-LED-14 Who sees the report
Requirements: LED-12
- Steps: log in as a user with Sales and Inventory rights but no accounting rights. Then as a user with only **Invoicing** rights.
- Expected: neither sees the menu Stock and Ledger Differences.

### FT-LED-15 Nothing is booked
Requirements: LED-01
- Steps: note the number of journal entries. Open the report and press **Calculate** a few times.
- Expected: no new or changed entry.
