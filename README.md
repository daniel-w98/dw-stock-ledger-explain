# Stock vs Ledger Explained for Odoo 17

The stock value in Inventory and the stock account in Accounting do not agree. This module shows which product, document and reason make up the difference. It also shows what is open on the interim accounts, per order. It explains and never books anything. Free and open source.

**Example** from the demo company: stock value 13,444, ledger value 13,434. The difference of 10 is made of these lines:

| Reason | Difference |
|---|---|
| Journal entry by hand | -5,120 |
| No journal entry | 4,680 |
| Entry was reversed | -1,300 |
| Entry not posted | 1,200 |
| Entry with another amount | 810 |
| Bill or invoice on stock account | -600 |
| Valuation is not automated | 340 |
| **Total** | **10** |

The interim accounts show a balance of -100. Behind it:

| Reason | Open amount |
|---|---|
| Received, not billed | -940 |
| Billed, not received | 600 |
| Delivered, not invoiced | 240 |
| **Total** | **-100** |

## Module

| Module | What it does |
|---|---|
| [Stock vs Ledger Explained](dnw_stock_ledger_explain) | The report **Stock and Ledger Differences** under Accounting > Reporting |

## Install

1. Download this repository, branch `17.0`, and add its folder to `addons_path`.
2. Restart Odoo. Turn on developer mode and choose **Apps > Update Apps List**.
3. Remove the **Apps** filter, search for **Stock vs Ledger Explained** and press **Activate**.

It also installs Purchase, Sales and Inventory. Try new modules on a copy of your database first.

## Good to know

- This branch is for Odoo 17, Community and Enterprise. Odoo 19 books stock in another way, so the report on branch `19.0` has other reasons.
- It is made for **Automated** inventory valuation. Known limits are in the [module README](dnw_stock_ledger_explain/README.md).

## Documents

- [Requirements](docs/requirements.md)
- [User guide](docs/user-guide.md)
- [Functional tests](docs/functional-tests.md)
- [Test report](docs/test-report.md)
- [How we work](docs/TEAM.md)

## Help and contact

Found a problem or missing something? Write to [hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev). Please add your Odoo version, the edition and the steps.

Need an Odoo implementation, a custom module or training? See [danielwidjojo.dev](https://danielwidjojo.dev).

## Licence

[LGPL-3](LICENSE). Odoo is a trademark of Odoo S.A. This module is not made or endorsed by Odoo S.A.
