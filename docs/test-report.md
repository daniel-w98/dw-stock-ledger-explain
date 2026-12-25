# Stock vs Ledger Explained: test report for Odoo 20

Date: 25 December 2026. Odoo 20.0, Community and Enterprise. Module version 20.0.1.0.0.

**Result: all automatic tests pass.** No accountant outside our team has reviewed the report yet.

## Automatic tests

There are 65 tests. They cover all cost methods, orders, returns, credit notes, landed costs, manufacturing, repairs, Point of Sale, closings, past dates, companies and access. Every run is a new database: install, then the module tests.

| Database | Tests | Result |
|---|---|---|
| Community | 65 | 0 failures |
| Community, many apps | 65 | 0 failures |
| Enterprise, many apps | 65 | 0 failures |

## Screens

In the browser, on the demo company.

| Case | Community | Enterprise |
|---|---|---|
| The report: 11,826 and 11,646, difference 180, six reasons | Pass | Pass |
| **Open** on a row shows only its lines | Pass | Pass |
| The button next to a document opens it | Pass | Pass |
| Filter **New**, grouping, pivot view, export | Pass | Pass |
| A past date gives other figures and shows the notice | Pass | Pass |
| No journal entry is created or changed by the report | Pass | Pass |
| Who sees the menu | Pass | Pass |
| **Generate Entries**, difference 0; bill an order, line is **Solved** | No menu in Community | Pass |

## Points found, not changed

- Odoo 20 corrects the entry of a delivery itself when the bill comes later with another price. **Cost changed after delivery** does not appear for that case.
- For kits on a past date, the amount is right but the quantity is today's.
- When the cost method of a category changed after stock moves, the effect shows as **Cost changed after delivery**. The total stays right.

## Install, update and uninstall

On Community: installed alone, updated, uninstalled and installed again without errors. A comparison of tables, fields, views, menus and scheduled actions before and after showed no leftovers.

## Not tested

- Speed on Odoo 20.
- Upgrade from Odoo 19 to Odoo 20 of a database with data.
- Companies with branches.
- A real company database with years of history.
- The reasons marked "No tested example" in the [user guide](user-guide.md).
