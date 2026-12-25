from odoo import Command, fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestReasons(LedgerCase):

    def test_01_received_then_billed(self):
        product = self._product()
        order = self._purchase(product)
        report = self.assertRows([("received_not_billed", order, 100)])
        self.assertEqual(report.line_ids.quantity, 10)
        self.assertEqual((report.stock_value, report.ledger_value), (100, 0))
        bill = self._bill(order, post=False)
        report = self.assertRows([("received_not_billed", order, 100)])
        self.assertEqual(report.line_ids.note, "A draft bill exists")
        bill.action_post()
        self.assertRows([])

    def test_02_billed_before_receipt(self):
        product = self._product(purchase_method="purchase")
        order = self._purchase(product, receive=0)
        self._bill(order)
        self.assertRows([("billed_not_received", order, -100)])
        self._transfer(order.picking_ids, 10)
        self.assertRows([])

    def test_03_partly_billed(self):
        product = self._product()
        order = self._purchase(product)
        self._bill(order, quantity=6)
        self.assertRows([("received_not_billed", order, 40)])

    def test_04_vendor_return(self):
        product = self._product()
        order = self._purchase(product)
        bill = self._bill(order)
        self._return(order.picking_ids, 3)
        self.assertRows([("return_no_credit", order, -30)])
        self._credit(bill, quantity=3)
        self.assertRows([])

    def test_05_price_credit_without_return(self):
        product = self._product()
        order = self._purchase(product)
        self._credit(self._bill(order), price=2)
        self.assertRows([("credit_no_return", order, 20)])

    def test_06_delivered_then_invoiced(self):
        product = self._product()
        self._bill(self._purchase(product))
        order = self._sale(product)
        self.assertRows([("delivered_not_invoiced", order, -40)])
        self._invoice(order)
        self.assertRows([])

    def test_07_invoiced_before_delivery(self):
        product = self._product(invoice_policy="order")
        self._bill(self._purchase(product))
        order = self._sale(product, deliver=0)
        self._invoice(order)
        self.assertRows([("invoiced_not_delivered", order, 40)])
        self._transfer(order.picking_ids, 4)
        self.assertRows([])

    def test_08_customer_return(self):
        product = self._product()
        self._bill(self._purchase(product))
        order = self._sale(product)
        invoice = self._invoice(order)
        self._return(order.picking_ids, 1)
        self.assertRows([("return_no_credit", order, 10)])
        self._credit(invoice, quantity=1)
        self.assertRows([])

    def test_09_customer_credit_without_return(self):
        product = self._product()
        self._bill(self._purchase(product))
        order = self._sale(product)
        self._credit(self._invoice(order), quantity=1)
        self.assertRows([("credit_no_return", order, -10)])

    def test_10_other_line_of_the_same_order(self):
        """Delivered on one line and invoiced on another line cancel each other."""
        product = self._product(invoice_policy="order")
        self._bill(self._purchase(product))
        order = self._sale(product, quantity=4, deliver=0)
        order.order_line = [Command.create({"product_id": product.id, "product_uom_qty": 4, "price_unit": 100})]
        moves = order.picking_ids.move_ids
        moves[0].quantity = 4
        moves[0].picked = True
        order.picking_ids.with_context(skip_backorder=True).button_validate()
        invoice = self._invoice(order, post=False)
        invoice.invoice_line_ids[0].unlink()
        invoice.action_post()
        self.assertRows([])

    def test_11_no_orders(self):
        product = self._product()
        bill = self.env["account.move"].create({
            "move_type": "in_invoice", "partner_id": self.vendor.id, "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({"product_id": product.id, "quantity": 5, "price_unit": 10})],
        })
        bill.action_post()
        invoice = self.env["account.move"].create({
            "move_type": "out_invoice", "partner_id": self.customer.id, "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({"product_id": product.id, "quantity": 3, "price_unit": 100})],
        })
        invoice.action_post()
        entry = self._entry(25)
        self.assertRows([
            ("bill_no_order", bill, -50), ("invoice_no_order", invoice, 30), ("by_hand", entry, -25)])

    def test_12_counts_and_transfers(self):
        product = self._product()
        self._count(product, 10)
        count = self.env["stock.move"].search([("product_id", "=", product.id)])
        self.assertRows([("stock_change", count, 100)])
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.out_type_id.id,
            "location_id": self.warehouse.lot_stock_id.id,
            "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            "move_ids": [Command.create({
                "product_id": product.id, "product_uom_qty": 2, "location_id": self.warehouse.lot_stock_id.id,
                "location_dest_id": self.env.ref("stock.stock_location_customers").id})],
        })
        picking.action_confirm()
        self._transfer(picking, 2)
        self.assertRows([("stock_change", count, 100), ("transfer", picking, -20)])

    def test_13_loss_account(self):
        """A count that books itself through the account of the location is not open."""
        location = self.env["stock.location"].search(
            [("usage", "=", "inventory"), ("company_id", "=", self.company.id)], limit=1)
        location.valuation_account_id = self.env["account.account"].search(
            [("account_type", "=", "expense")], limit=1)
        product = self._product()
        self._bill(self._purchase(product))
        self._count(product, 8)
        self.assertRows([])

    def test_14_two_companies(self):
        product = self._product()
        order = self._purchase(product)
        other = self.env["res.company"].create({"name": "Other", "country_id": self.env.ref("base.us").id})
        self.env.user.company_ids += other
        env = self.env(context=dict(self.env.context, allowed_company_ids=[other.id, self.company.id]))
        env["account.chart.template"].try_loading("generic_coa", company=other, install_demo=False)
        order_2 = env["purchase.order"].with_company(other).create({
            "partner_id": self.vendor.id, "company_id": other.id,
            "order_line": [Command.create({"product_id": product.id, "product_qty": 7, "price_unit": 20})]})
        order_2.button_confirm()
        order_2.picking_ids.move_ids.quantity = 7
        order_2.picking_ids.move_ids.picked = True
        order_2.picking_ids.button_validate()
        self.assertRows([("received_not_billed", order, 100)])
        report = env["dnw.stock.ledger.report"].create({"company_id": self.company.id})
        report.action_compute()
        self.assertEqual(report.difference, 100)
        self.assertEqual(report.line_ids.mapped("amount"), [100])

    def test_15_bill_account_changed(self):
        product = self._product()
        order = self._purchase(product)
        bill = self._bill(order, post=False)
        bill.invoice_line_ids.account_id = self.env["account.account"].search(
            [("account_type", "=", "expense")], limit=1)
        bill.action_post()
        self.assertRows([("other_account", order, 100)])

    def test_16_category_account_changed(self):
        product = self._product()
        order = self._purchase(product)
        self._bill(order)
        account = self.stock_account.copy({"code": "110199"})
        self.categories["average"].property_stock_valuation_account_id = account
        # another category keeps the old account in use
        self._product("Other", "fifo")
        # Odoo remembers the accounts of a product until the end of the transaction
        self.env.cr.cache.pop("account_product_accounts", None)
        report = self.assertRows([("other_account", order, 100), ("other_account", order, -100)])
        self.assertEqual(set(report.line_ids.account_id.ids), {account.id, self.stock_account.id})

    def test_17_not_tracked_any_more(self):
        product = self._product()
        order = self._purchase(product)
        self._bill(order)
        self._product("Other")
        product.active = False
        self.assertRows([("not_tracked", product, -100)])

    def test_18_periodic(self):
        category = self.env["product.category"].create({
            "name": "Periodic", "property_cost_method": "average", "property_valuation": "periodic"})
        product = self._product(categ_id=category.id)
        self._bill(self._purchase(product))
        self.assertRows([("periodic", product, 100)])
        self._close()
        self.assertRows([])
        self._sale(product)
        self.assertRows([("periodic", product, -40)])

    def test_19_dozens(self):
        product = self._product()
        order = self._purchase(product, quantity=2, price=120, receive=24, uom_id=self.env.ref("uom.product_uom_dozen").id)
        report = self.assertRows([("received_not_billed", order, 240)])
        self.assertEqual(report.line_ids.quantity, 24)
        self._bill(order, quantity=1)
        report = self.assertRows([("received_not_billed", order, 120)])
        self.assertEqual(report.line_ids.quantity, 12)
