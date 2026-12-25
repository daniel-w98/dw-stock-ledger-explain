from collections import defaultdict
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase


class LedgerCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        """Own company with a chart of accounts and perpetual valuation."""
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env["res.company"].create({
            "name": "Ledger Test", "country_id": cls.env.ref("base.us").id,
        })
        cls.env.user.company_ids += cls.company
        cls.env.user.company_id = cls.company
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=cls.company.ids))
        cls.company = cls.company.with_env(cls.env)
        cls.env["account.chart.template"].try_loading("generic_coa", company=cls.company, install_demo=False)
        cls.vendor = cls.env["res.partner"].create({"name": "Vendor"})
        cls.customer = cls.env["res.partner"].create({"name": "Customer"})
        cls.categories = {
            method: cls.env["product.category"].create({
                "name": method, "property_cost_method": method, "property_valuation": "real_time",
            }) for method in ("standard", "average", "fifo")
        }
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.company.id)], limit=1)
        cls.stock_account = cls.company.account_stock_valuation_id

    # helpers ---------------------------------------------------------------

    def _product(self, name="Pump", method="average", cost=10, **values):
        return self.env["product.product"].create({
            "name": name, "is_storable": True, "standard_price": cost, "list_price": 100,
            "categ_id": self.categories[method].id, "purchase_method": "receive", "invoice_policy": "delivery",
            "taxes_id": False, "supplier_taxes_id": False, **values,
        })

    def _purchase(self, product, quantity=10, price=10, receive=None, **line):
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "order_line": [Command.create({
                "product_id": product.id, "product_qty": quantity, "price_unit": price, **line})],
        })
        order.button_confirm()
        if receive is None:
            receive = quantity
        if receive:
            self._transfer(order.picking_ids, receive)
        return order

    def _sale(self, product, quantity=4, price=100, deliver=None):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id,
            "order_line": [Command.create({
                "product_id": product.id, "product_uom_qty": quantity, "price_unit": price})],
        })
        order.action_confirm()
        if deliver is None:
            deliver = quantity
        if deliver:
            self._transfer(order.picking_ids, deliver)
        return order

    def _transfer(self, picking, quantity):
        picking = picking.filtered(lambda p: p.state not in ("done", "cancel"))
        picking.move_ids.quantity = quantity
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(set(picking.mapped("state")), {"done"})
        return picking

    def _bill(self, order, quantity=None, price=None, post=True, date=None):
        bill = self.env["account.move"].browse(order.action_create_invoice()["res_id"])
        bill.invoice_date = date or fields.Date.today()
        line = bill.invoice_line_ids.filtered("purchase_line_id")
        if quantity is not None:
            line.quantity = quantity
        if price is not None:
            line.price_unit = price
        if post:
            bill.action_post()
        return bill

    def _invoice(self, order, post=True):
        invoice = order._create_invoices()
        if post:
            invoice.action_post()
        return invoice

    def _credit(self, move, quantity=None, price=None):
        wizard = self.env["account.move.reversal"].with_context(
            active_model="account.move", active_ids=move.ids).create({"journal_id": move.journal_id.id})
        credit = self.env["account.move"].browse(wizard.refund_moves()["res_id"])
        credit.invoice_date = fields.Date.today()
        for line in credit.invoice_line_ids:
            if quantity is not None:
                line.quantity = quantity
            if price is not None:
                line.price_unit = price
        credit.action_post()
        return credit

    def _return(self, picking, quantity):
        returned = picking._create_return()
        returned.move_ids.product_uom_qty = quantity
        returned.action_confirm()
        return self._transfer(returned, quantity)

    def _scrap(self, product, quantity, **values):
        scrap = self.env["stock.move"].create({
            "product_id": product.id, "product_uom_qty": quantity, "quantity": quantity, "is_scrap": True,
            "company_id": self.company.id, "location_id": self.warehouse.lot_stock_id.id,
            "location_dest_id": self.company.scrap_location_id.id, **values})
        scrap._action_scrap()
        return scrap

    def _count(self, product, quantity):
        self.env["stock.quant"].with_context(inventory_mode=True).create({
            "product_id": product.id, "location_id": self.warehouse.lot_stock_id.id,
            "inventory_quantity": quantity,
        }).action_apply_inventory()

    def _close(self, at_date=None, auto_post=True):
        action = self.company.action_close_stock_valuation(at_date=at_date, auto_post=auto_post)
        return self.env["account.move"].browse(action["res_id"])

    def _entry(self, amount, account=None, other=None):
        entry = self.env["account.move"].create({"move_type": "entry", "line_ids": [
            Command.create({"account_id": (account or self.stock_account).id, "balance": amount}),
            Command.create({
                "account_id": (other or self.company.expense_account_id or self.env["account.account"].search(
                    [("account_type", "=", "expense")], limit=1)).id, "balance": -amount}),
        ]})
        entry.action_post()
        return entry

    def _move_dates(self, picking, days):
        """Put a finished transfer in the past."""
        self.env.flush_all()
        date = fields.Datetime.now() - timedelta(days=days)
        self.env.cr.execute("UPDATE stock_move SET date=%s WHERE picking_id IN %s", (date, tuple(picking.ids)))
        self.env.cr.execute("UPDATE stock_move_line SET date=%s WHERE picking_id IN %s", (date, tuple(picking.ids)))
        self.env.invalidate_all()

    def _set_cost(self, product, cost):
        """Type a cost by hand. In a test everything happens in one second, so make time pass."""
        self._pass_time()
        product.standard_price = cost
        self._pass_time()

    def _pass_time(self):
        self.env.flush_all()
        for table in ("stock_move", "stock_move_line", "product_value"):
            self.env.cr.execute(
                f"UPDATE {table} SET date = date - interval '1 minute' WHERE company_id=%s AND date > '2000-01-01'",
                [self.company.id])
        self.env.invalidate_all()

    def _ago(self, days):
        return fields.Date.today() - timedelta(days=days)

    # checks ----------------------------------------------------------------

    def _report(self, date=None):
        report = self.env["dnw.stock.ledger.report"].create({"company_id": self.company.id, "date": date})
        report.action_compute()
        return report

    def _odoo_difference(self, date=None):
        """What Odoo's own closing would book, per stock account."""
        self.env.flush_all()
        self.env.invalidate_all()
        accounts = {a["valuation"].id for a in self.company._get_accounts_by_product().values()}
        result = defaultdict(float)
        for values in self.company._action_close_stock_valuation(at_date=date):
            if values["account_id"] in accounts:
                result[values["account_id"]] += values["balance"]
        return {account: round(amount, 2) for account, amount in result.items() if round(amount, 2)}

    def assertRows(self, expected, date=None, msg=None):
        """Compare all rows that change the total with [(reason, document, difference)].

        Always checks that the total per account is what Odoo's closing would book.
        """
        report = self._report(date)
        ours = defaultdict(float)
        for line in report.line_ids:
            ours[line.account_id.id] += line.difference
        ours = {account: round(amount, 2) for account, amount in ours.items() if round(amount, 2)}
        self.assertEqual(ours, self._odoo_difference(date), "total per account differs from Odoo")
        self.assertAlmostEqual(report.difference, sum(ours.values()), 2)
        rows = sorted(
            (line.reason, line.res_model or "", line.res_id or 0, round(line.difference, 2))
            for line in report.line_ids if round(line.difference, 2)
        )
        wanted = sorted(
            (reason, record._name if record else "", record.id if record else 0, float(amount))
            for reason, record, amount in expected
        )
        self.assertEqual(rows, wanted, msg)
        return report
