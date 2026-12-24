# Stock vs Ledger Explained: test report for Odoo 17

Date: 25 December 2026. Odoo 17.0, Community and Enterprise. Module version 17.0.1.0.0.

**Result: no wrong total was found and no functional bug is open.** No accountant outside our team has reviewed the report yet.

## Automatic tests

There are 48 tests. They cover all cost methods, damaged entries, orders, returns, credit notes, landed costs, manufacturing, dropshipping, Point of Sale, past dates, companies, access and random stock moves.

| Database | Failed | Skipped |
|---|---|---|
| Community with the related apps | 0 | 1 |
| Enterprise with the related apps | 0 | 1 |
| Only this module and what it needs | 0 | 8 |

Tests are skipped when their app is not installed. One test is about valuation by lot, which Odoo 17 does not have.

## Screens

Tested in the browser with scripts on the demo company, pictures checked. Both editions gave the same amounts.

| Case | Community | Enterprise |
|---|---|---|
| The report: 13,444 and 13,434, difference 10, interim accounts -100 | Pass | Pass |
| **Open** on a row shows only its lines, in both tables | Pass | Pass |
| The button next to a document opens it | Pass | Pass |
| **Stock Lines** and **Interim Lines**, grouping, pivot view, export to CSV | Pass | Pass |
| A past date gives other figures | Pass | Pass |
| No journal entry is created by the report | Pass | Pass |
| Read-only accounting user: sees the report, the lines and the order | Pass | Pass |
| User with only Billing, user with Sales and Inventory: no menu, access refused | Pass | Pass |

## Speed

100,000 stock moves with their journal entries and 5,000 open interim lines: about 2 seconds on a test database. The open lines in this test had no orders.

## Not tested

- Speed with thousands of open orders.
- Companies with branches.
- A real company database with years of history.
- The reasons marked "No tested example" in the [user guide](user-guide.md).
- Export to Excel. CSV was tested.
- The steps in [functional tests](functional-tests.md) were not walked through by hand. The automatic tests cover the same cases.
