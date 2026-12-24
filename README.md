# Stock vs Ledger Explained for Odoo 19

The stock value in Inventory and the stock account in Accounting do not agree. This module shows which product, document and reason make up the difference. It explains and never books anything. Free and open source.

**Example** from the demo company: stock value 11,826, ledger value 11,816. The difference of 10 is made of these lines:

| Reason | Difference |
|---|---|
| Received, not billed | 2,180 |
| Delivered, not invoiced | -1,300 |
| Billed, not received | -600 |
| Journal entry by hand | -250 |
| Credit note without a return | 104 |
| Cost changed after delivery | -70 |
| Stock count or scrap | -54 |
| **Total** | **10** |

The difference here is compared with what the last closing already booked. See the [user guide](docs/user-guide.md).

## Module

| Module | What it does |
|---|---|
| [Stock vs Ledger Explained](dnw_stock_ledger_explain) | The report **Stock and Ledger Differences** under Accounting > Reporting |

## Install

1. Download this repository, branch `19.0`, and add its folder to `addons_path`.
2. Restart Odoo. Turn on developer mode and choose **Apps > Update Apps List**.
3. Remove the **Apps** filter, search for **Stock vs Ledger Explained** and press **Activate**.

It also installs Purchase, Sales and Inventory. Try new modules on a copy of your database first.

## Good to know

- It is for Odoo 19 only. Odoo 20 shows four reasons itself, but not the product and the document.
- It is made for perpetual valuation. Known limits are in the [module README](dnw_stock_ledger_explain/README.md).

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
