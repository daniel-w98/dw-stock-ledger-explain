from odoo import Command, fields
from odoo.tests import TransactionCase


class LedgerCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        """Own company with a chart of accounts and automated valuation."""
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls._new_company("Ledger Test")
        cls.env.user.company_id = cls.company
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=cls.company.ids))
        cls.company = cls.company.with_env(cls.env)
        cls.stock_account = cls._account("110100", "Stock Valuation", "asset_current")
        cls.input_account = cls._account("110200", "Stock Input", "liability_current", reconcile=True)
        cls.output_account = cls._account("110300", "Stock Output", "asset_current", reconcile=True)
        cls.expense_account = cls._account("600100", "Stock Expense", "expense")
        cls.categories = {method: cls._category(method) for method in ("standard", "average", "fifo")}
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.company.id)], limit=1)
        cls.vendor = cls.env["res.partner"].create({"name": "Vendor"})

    @classmethod
    def _new_company(cls, name):
        company = cls.env["res.company"].create({"name": name, "country_id": cls.env.ref("base.us").id})
        cls.env.user.company_ids += company
        cls.env["account.chart.template"].try_loading("generic_coa", company=company, install_demo=False)
        return company

    @classmethod
    def _account(cls, code, name, account_type, **values):
        return cls.env["account.account"].create({
            "code": f"{code}77", "name": name, "account_type": account_type, **values})

    @classmethod
    def _category(cls, method, valuation="real_time", account=None):
        journal = cls.env["account.journal"].search(
            [("company_id", "=", cls.company.id), ("type", "=", "general")], limit=1)
        return cls.env["product.category"].create({
            "name": f"{method} {valuation}", "property_cost_method": method, "property_valuation": valuation,
            "property_stock_valuation_account_id": (account or cls.stock_account).id,
            "property_stock_account_input_categ_id": cls.input_account.id,
            "property_stock_account_output_categ_id": cls.output_account.id,
            "property_stock_journal": journal.id,
        })

    # helpers ---------------------------------------------------------------

    def _product(self, name="Pump", method="average", cost=10, **values):
        return self.env["product.product"].create({
            "name": name, "detailed_type": "product", "standard_price": cost,
            "categ_id": self.categories[method].id, **values})

    def _transfer(self, product, quantity, source, target, price=None):
        """A finished transfer with one product."""
        picking_type = self.warehouse.in_type_id if source.usage == "supplier" else self.warehouse.out_type_id
        picking = self.env["stock.picking"].create({
            "picking_type_id": picking_type.id, "location_id": source.id, "location_dest_id": target.id,
            "move_ids": [Command.create({
                "name": product.name, "product_id": product.id, "product_uom_qty": quantity,
                "product_uom": product.uom_id.id, "location_id": source.id, "location_dest_id": target.id,
                **({"price_unit": price} if price is not None else {}),
            })],
        })
        picking.action_confirm()
        picking.move_ids.quantity = quantity
        picking.move_ids.picked = True
        picking.button_validate()
        self.assertEqual(picking.state, "done")
        return picking

    def _receive(self, product, quantity=10, price=10):
        return self._transfer(
            product, quantity, self.env.ref("stock.stock_location_suppliers"), self.warehouse.lot_stock_id, price)

    def _deliver(self, product, quantity=4):
        return self._transfer(
            product, quantity, self.warehouse.lot_stock_id, self.env.ref("stock.stock_location_customers"))

    def _count(self, product, quantity):
        self.env["stock.quant"].with_context(inventory_mode=True).create({
            "product_id": product.id, "location_id": self.warehouse.lot_stock_id.id,
            "inventory_quantity": quantity,
        }).action_apply_inventory()

    def _layers(self, record):
        moves = record if record._name == "stock.move" else record.move_ids
        return moves.stock_valuation_layer_ids

    def _entry(self, amount, account=None, product=None):
        """Journal entry by hand on the stock account."""
        entry = self.env["account.move"].create({"move_type": "entry", "line_ids": [
            Command.create({"account_id": account_id, "balance": balance, "product_id": product and product.id})
            for account_id, balance in (
                ((account or self.stock_account).id, amount), (self.expense_account.id, -amount))
        ]})
        entry.action_post()
        return entry

    def _change_amount(self, entry, amount):
        """What a user does: reset to draft, type another amount, post."""
        entry.button_draft()
        entry.write({"line_ids": [
            Command.update(line.id, {"balance": amount if line.balance > 0 else -amount}) for line in entry.line_ids]})
        entry.action_post()

    def _need(self, *modules):
        installed = self.env["ir.module.module"]._installed()
        for module in modules:
            if module not in installed:
                self.skipTest(f"{module} is not installed")

    def _purchase(self, product, quantity=10, price=10, currency=None, receive=True, unit=None):
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id, "currency_id": (currency or self.company.currency_id).id,
            "order_line": [Command.create({
                "product_id": product.id, "product_qty": quantity, "price_unit": price, "taxes_id": False,
                "product_uom": (unit or product.uom_id).id})]})
        order.button_confirm()
        if receive:
            self._finish(order.picking_ids, order.picking_ids.move_ids.product_uom_qty)
        return order

    def _bill(self, order, price=None, quantity=None):
        order.action_create_invoice()
        bill = order.invoice_ids.sorted("id")[-1]
        bill.invoice_date = fields.Date.today()
        if price is not None:
            bill.invoice_line_ids.price_unit = price
        if quantity is not None:
            bill.invoice_line_ids.quantity = quantity
        bill.action_post()
        return bill

    def _sale(self, product, quantity=4, price=20, deliver=True):
        order = self.env["sale.order"].create({
            "partner_id": self.vendor.id, "company_id": self.company.id, "order_line": [Command.create({
                "product_id": product.id, "product_uom_qty": quantity, "price_unit": price, "tax_id": False})]})
        order.action_confirm()
        if deliver:
            self._finish(order.picking_ids, quantity)
        return order

    def _finish(self, picking, quantity):
        picking.move_ids.quantity = quantity
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, "done")

    def _invoice(self, order):
        invoice = order._create_invoices()
        invoice.action_post()
        return invoice

    def _return(self, picking, quantity):
        wizard = self.env["stock.return.picking"].with_context(
            active_id=picking.id, active_ids=picking.ids, active_model="stock.picking").create({"picking_id": picking.id})
        wizard.product_return_moves.write({"quantity": quantity, "to_refund": True})
        action = wizard.action_create_returns() if hasattr(wizard, "action_create_returns") else wizard.create_returns()
        back = self.env["stock.picking"].browse(action["res_id"])
        self._finish(back, quantity)
        return back

    def _credit(self, invoice, quantity=None, price=None):
        wizard = self.env["account.move.reversal"].with_context(
            active_model="account.move", active_ids=invoice.ids).create({"journal_id": invoice.journal_id.id})
        credit = self.env["account.move"].browse(wizard.refund_moves()["res_id"])
        credit.invoice_date = fields.Date.today()
        if quantity is not None:
            credit.invoice_line_ids.quantity = quantity
        if price is not None:
            credit.invoice_line_ids.price_unit = price
        credit.action_post()
        return credit

    # checks ----------------------------------------------------------------

    def _report(self, date=None):
        report = self.env["dnw.stock.ledger.report"].create({"company_id": self.company.id, "date": date})
        report.action_compute()
        return report

    def _ledger_balance(self, accounts, date=None):
        domain = [("account_id", "in", accounts.ids), ("parent_state", "=", "posted")]
        items = self.env["account.move.line"].search(domain + ([("date", "<=", date)] if date else []))
        return sum(items.mapped("balance"))

    def assertRows(self, expected, date=None, msg=None):
        """Compare all lines with [(reason, document, difference)].

        Always checks the totals: stock value is what Odoo shows on its products, ledger value the
        balance of the stock accounts, and the lines add up to the difference.
        """
        self.env.flush_all()
        self.env.invalidate_all()
        report = self._report(date)
        if not date:
            products = self.env["product.product"].with_context(active_test=False).search(
                [("stock_valuation_layer_ids", "!=", False)])
            self.assertAlmostEqual(report.stock_value, sum(products.mapped("value_svl")), 2, msg)
            accounts = self.env["product.category"].search([]).property_stock_valuation_account_id
            self.assertAlmostEqual(report.ledger_value, self._ledger_balance(accounts), 2, msg)
        self.assertAlmostEqual(report.difference, report.stock_value - report.ledger_value, 2, msg)
        lines = report.line_ids.filtered(lambda line: line.section == "stock")
        self.assertAlmostEqual(report.difference, sum(lines.mapped("difference")), 2, msg)
        self.assertAlmostEqual(report.difference, sum(report.summary_ids.mapped("difference")), 2, msg)
        if expected is not None:
            self.assertEqual(
                sorted((line.reason, line.res_model or "", line.res_id or 0, round(line.difference, 2))
                       for line in lines),
                sorted((reason, record._name if record else "", record.id if record else 0, float(amount))
                       for reason, record, amount in expected), msg)
        return report

    def _stock_lines(self, report):
        return report.line_ids.filtered(lambda line: line.section == "stock")

    def assertInterim(self, expected, date=None, msg=None):
        """Compare all interim lines with [(reason, document, open quantity, open amount)].

        Always checks that the lines add up to the balance of the interim accounts.
        """
        self.env.flush_all()
        self.env.invalidate_all()
        report = self._report(date)
        lines = report.line_ids.filtered(lambda line: line.section == "interim")
        balance = self._ledger_balance(self.input_account + self.output_account, date)
        self.assertAlmostEqual(report.interim_value, balance, 2, msg)
        self.assertAlmostEqual(sum(lines.mapped("ledger_value")), balance, 2, msg)
        self.assertAlmostEqual(sum(report.interim_summary_ids.mapped("ledger_value")), balance, 2, msg)
        if expected is not None:
            self.assertEqual(
                sorted((line.reason, line.res_model, line.res_id, round(line.quantity, 2), round(line.ledger_value, 2))
                       for line in lines),
                sorted((reason, record._name, record.id, float(quantity), float(amount))
                       for reason, record, quantity, amount in expected), msg)
        return report
