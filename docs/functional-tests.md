# Stock vs Ledger Explained: functional tests

These tests show that the module does its job. Use a test database, never your real one.

## Before you start

1. Use an empty test company with a chart of accounts and no stock.
2. Install **Stock vs Ledger Explained**. In Enterprise also install **Accounting**.
3. "You" means a user with accounting **Administrator** rights who may also use Purchase, Sales and Inventory.
4. **Product category:** create "Test average" with **Costing Method** Average Cost (AVCO) and **Inventory Valuation** Perpetual (at invoicing).
5. **For each test, make a new product:** type **Goods**, tick **Track Inventory**, category "Test average", **Cost** 10, no sales or purchase taxes. **Control Policy** On received quantities and **Invoicing Policy** Delivered quantities, unless the test says otherwise.
6. **Buy:** create a purchase order with price 10, confirm it, open the receipt and validate it.
7. **Sell:** create a sales order with price 100, confirm it, open the delivery and validate it.

**How to check:** open **Accounting > Reporting > Stock and Ledger Differences** (Community: **Invoicing > Reporting**), press **Calculate**, then **Show All Lines**. Find the line of your document. "No line" means there is no line for that product.

The expected amounts are per line. The figures at the top add up all tests you have done.

## Tests

### FT-LED-01 Received, not billed
Requirements: LED-06, LED-16
- Steps: buy 10. Check. Create the bill and leave it in draft. Check. Confirm the bill. Check.
- Expected: first Received, not billed, quantity 10, Difference 100, status New. Then the same with note "A draft bill exists". Then no line. The button next to the document opens the purchase order.

### FT-LED-02 Billed, not received
Requirements: LED-06
- Setup: Control Policy **On ordered quantities**.
- Steps: confirm an order of 10, do not receive. Create and confirm the bill. Check. Validate the receipt. Check.
- Expected: first Billed, not received, quantity -10, Difference -100. Then no line.

### FT-LED-03 Partly billed
Requirements: LED-06
- Steps: buy 10. Bill only 6 and confirm.
- Expected: Received, not billed, quantity 4, Difference 40.

### FT-LED-04 Return to the vendor
Requirements: LED-06
- Steps: buy 10, confirm the bill. On the receipt, press **Return**. On the new transfer set quantity 3 and validate. Check. Create a credit note on the bill for 3 and confirm it. Check.
- Expected: first Return without a credit note, -30. Then no line.

### FT-LED-05 Price credit without a return
Requirements: LED-06
- Steps: buy 10, confirm the bill. Create a credit note on the bill, change the price to 2, confirm it.
- Expected: Credit note without a return, Difference 20.

### FT-LED-06 Delivered, not invoiced
Requirements: LED-07
- Steps: buy 10 and confirm the bill. Sell 4. Check. Create and confirm the invoice. Check.
- Expected: first Delivered, not invoiced, quantity 4, Difference -40. Then no line.

### FT-LED-07 Invoiced, not delivered
Requirements: LED-07
- Setup: Invoicing Policy **Ordered quantities**.
- Steps: buy 10 and confirm the bill. Confirm a sales order of 4, do not deliver. Create and confirm the invoice. Check. Validate the delivery. Check.
- Expected: first Invoiced, not delivered, Difference 40. Then no line.

### FT-LED-08 Stock count
Requirements: LED-08
- Steps: **Inventory > Operations > Physical Inventory**, count 10 for the new product and apply.
- Expected: Stock count or scrap, Difference 100.

### FT-LED-09 Journal entry by hand (Enterprise)
Requirements: LED-08
- Steps: create a journal entry that debits the stock account with 25, against an expense account, and post it.
- Expected: Journal entry by hand, Difference -25, document is the entry.

### FT-LED-10 The price comes after the sale
Requirements: LED-12
- Steps: buy 10 without a bill. Sell 4 and confirm the invoice. Create the bill, change the price to 15, confirm it.
- Expected: no line for the product. Odoo 20 corrects the delivery itself.

### FT-LED-11 Cost typed by hand
Requirements: LED-12
- Steps: buy 10 and confirm the bill. Wait a minute. Change the product's **Cost** to 13.
- Expected: Cost changed by hand, Difference 30.

### FT-LED-12 Price difference with standard cost
Requirements: LED-12
- Setup: a category "Test standard" with **Costing Method** Standard Price, perpetual, without a price difference account. Product in it with cost 10.
- Steps: buy 10 at price 13. Check. Confirm the bill. Check.
- Expected: first Received, not billed, 100. Then Price difference, -30.

### FT-LED-13 Closing and the next month (Enterprise)
Requirements: LED-03, LED-04, LED-05
- Steps: buy 10. **Accounting > Review > Inventory > Inventory Valuation**, press **Generate Entries**. Odoo posts the entries. Check on the same day. Confirm the bill of your order. Check. Press **Generate Entries** again. Check.
- Expected: after the first closing the order shows Received, not billed, At Last Closing 100, Now 100, Difference 0, status Already booked, and Difference at the top is 0. After the bill the line is Solved, Difference -100. After the second closing there is no line. Last Closing at the top names the newest entry.

### FT-LED-14 Who sees the report
Requirements: LED-15
- Steps: log in as a user with Sales and Inventory rights but no accounting rights. Then as a user with only Invoicing rights.
- Expected: neither sees the menu Stock and Ledger Differences.

### FT-LED-15 Nothing is booked
Requirements: LED-01
- Steps: note the number of journal entries. Open the report and press **Calculate** a few times.
- Expected: no new or changed entry.
