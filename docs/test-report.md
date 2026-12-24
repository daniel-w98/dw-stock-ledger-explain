# Stock vs Ledger Explained: test report for Odoo 19

Date: 25 December 2026. Odoo 19.0, Community and Enterprise. Module version 19.0.1.0.0.

**Result: no wrong total was found and no functional bug is open.** No accountant outside our team has reviewed the report yet.

## Automatic tests

There are 60 tests. They cover all cost methods, orders, returns, credit notes, landed costs, manufacturing, repairs, Point of Sale, closings, past dates, companies and access.

| Database | Failed | Skipped |
|---|---|---|
| Community with the related apps | 0 | 1 |
| Enterprise with the related apps | 0 | 1 |
| Only this module and what it needs | 0 | 12 |

Tests are skipped when their app is not installed. The repair test was run separately with **Repairs** installed: 0 failed.

## Screens

Tested in the browser with scripts on the demo company, pictures checked. Both editions gave the same amounts.

| Case | Community | Enterprise |
|---|---|---|
| The report: 11,826 and 11,816, difference 10, seven reasons | Pass | Pass |
| **Open** on a row shows only its lines | Pass | Pass |
| The button next to a document opens it | Pass | Pass |
| Filter **New**, grouping, pivot view, export to CSV | Pass | Pass |
| A past date gives other figures and shows the notice | Pass | Pass |
| No journal entry is created or changed by the report | Pass | Pass |
| Read-only accounting user: sees the report, the lines and the order | Pass | Pass |
| User with only Invoicing, user with Sales and Inventory: no menu, access refused | Pass | Pass |
| **Generate Entry**, post, difference 0; bill an order, line is **Solved**; close again, difference 0 | No menu in Community | Pass |

## Speed

10,000 products, 200,000 stock moves and 250,000 journal items: 12 seconds, up to 1.9 GB of memory.

## Points found, not changed

- For kits on a past date, the amount is right but the quantity is today's.
- When the cost method of a category changed after stock moves, the effect shows as **Cost changed after delivery**. The total stays right.

## Not tested

- Companies with branches.
- A real company database with years of history.
- The reasons marked "No tested example" in the [user guide](user-guide.md).
- Export to Excel. CSV was tested.
