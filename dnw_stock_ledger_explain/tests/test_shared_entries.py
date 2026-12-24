from odoo import Command, fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestSharedEntries(LedgerCase):
    """One journal entry that covers several moves, orders or costs."""

    def _need(self, module):
        if self.env["ir.module.module"]._get(module).state != "installed":
            self.skipTest(f"{module} is not installed")

    def _expense(self):
        return self.env["account.account"].search([("account_type", "=", "expense")], limit=1)

    def _landed_cost(self, picking, amounts):
        freight = self.env["product.product"].create({
            "name": "Freight", "type": "service", "landed_cost_ok": True})
        cost = self.env["stock.landed.cost"].create({
            "picking_ids": [Command.set(picking.ids)],
            "account_journal_id": self.company.account_stock_journal_id.id,
            "cost_lines": [Command.create({
                "product_id": freight.id, "price_unit": amount, "split_method": "equal", "name": "Freight",
                "account_id": self._expense().id}) for amount in amounts],
        })
        cost.compute_landed_cost()
        cost.button_validate()

    def _two_lines(self, products, quantity=5):
        order = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "order_line": [Command.create({
                "product_id": product.id, "product_qty": quantity, "price_unit": 10}) for product in products],
        })
        order.button_confirm()
        order.picking_ids.move_ids.write({"quantity": quantity, "picked": True})
        order.picking_ids.button_validate()
        self._bill(order)
        return order

    def test_01_landed_cost_with_two_costs(self):
        self._need("stock_landed_costs")
        product = self._product()
        order = self._purchase(product)
        self._bill(order)
        self._landed_cost(order.picking_ids, [30, 20])
        self.assertRows([])
        self._invoice(self._sale(product))
        self._landed_cost(order.picking_ids, [30, 20])
        self.assertRows([])

    def test_02_landed_cost_on_two_moves(self):
        self._need("stock_landed_costs")
        product = self._product()
        order = self._two_lines([product, product])
        self.assertEqual(len(order.picking_ids.move_ids), 2)
        self._landed_cost(order.picking_ids, [30])
        self.assertRows([])

    def test_03_count_of_two_products(self):
        location = self.env["stock.location"].search(
            [("usage", "=", "inventory"), ("company_id", "=", self.company.id)], limit=1)
        location.valuation_account_id = self._expense()
        products = self._product("A"), self._product("B")
        for product in products:
            self._bill(self._purchase(product))
        self.env["stock.quant"].with_context(inventory_mode=True).create([{
            "product_id": product.id, "location_id": self.warehouse.lot_stock_id.id, "inventory_quantity": quantity,
        } for product, quantity in zip(products, (8, 7))]).action_apply_inventory()
        entries = self.env["stock.move"].search([
            ("product_id", "in", [product.id for product in products]), ("is_out", "=", True)]).account_move_id
        self.assertEqual(len(entries), 1, "the test needs one entry for both products")
        self.assertRows([])

    def test_04_one_product_twice_in_an_entry(self):
        location = self.env["stock.location"].search(
            [("usage", "=", "inventory"), ("company_id", "=", self.company.id)], limit=1)
        location.valuation_account_id = self._expense()
        product = self._product()
        self._bill(self._purchase(product))
        shelf = self.env["stock.location"].create({
            "name": "Shelf", "usage": "internal", "location_id": self.warehouse.lot_stock_id.id})
        self.env["stock.quant"].with_context(inventory_mode=True).create([{
            "product_id": product.id, "location_id": place.id, "inventory_quantity": quantity,
        } for place, quantity in ((self.warehouse.lot_stock_id, 7), (shelf, 2))]).action_apply_inventory()
        self.assertRows([])

    def _difference_account(self):
        self.categories["standard"].property_price_difference_account_id = self.env["account.account"].create({
            "name": "Price Difference", "code": "600999", "account_type": "expense"})

    def test_05_two_orders_on_one_bill(self):
        self._difference_account()
        product = self._product(method="standard")
        orders = self._purchase(product, price=12) | self._purchase(product, price=15)
        orders.action_create_invoice()
        self.assertEqual(len(orders.invoice_ids), 1)
        orders.invoice_ids.invoice_date = fields.Date.today()
        orders.invoice_ids.action_post()
        self.assertRows([])

    def test_06_order_line_and_manual_line_on_one_bill(self):
        self._difference_account()
        product = self._product(method="standard")
        order = self._purchase(product, price=12)
        bill = self._bill(order, post=False)
        bill.invoice_line_ids = [Command.create({"product_id": product.id, "quantity": 3, "price_unit": 16})]
        bill.action_post()
        self.assertRows([("bill_no_order", bill, -30)])

    def test_07_receipt_value_adjusted(self):
        for method in ("average", "fifo"):
            order = self._purchase(self._product(method=method))
            self._bill(order)
            order.picking_ids.move_ids.value_manual = 130
            self.assertRows([("cost_manual", order, 30)])
            order.picking_ids.move_ids.value_manual = 100
            self.assertRows([])

    def test_08_scrap(self):
        product = self._product()
        self._bill(self._purchase(product))
        scrap = self.env["stock.scrap"].create({
            "product_id": product.id, "scrap_qty": 2, "company_id": self.company.id,
            "location_id": self.warehouse.lot_stock_id.id})
        scrap.action_validate()
        self.assertRows([("stock_change", scrap, -20)])

    def test_09_scrap_in_production(self):
        self._need("mrp")
        part, machine = self._product("Part"), self._product("Machine", cost=0)
        self._bill(self._purchase(part))
        order = self.env["mrp.production"].create({
            "product_id": machine.id, "product_qty": 1, "company_id": self.company.id,
            "move_raw_ids": [Command.create({"product_id": part.id, "product_uom_qty": 6})]})
        order.action_confirm()
        order.qty_producing = 1
        order._set_qty_producing()
        order.move_raw_ids.write({"quantity": 6, "picked": True})
        order.button_mark_done()
        scrap = self.env["stock.scrap"].create({
            "product_id": part.id, "scrap_qty": 2, "production_id": order.id, "company_id": self.company.id,
            "location_id": self.warehouse.lot_stock_id.id})
        scrap.action_validate()
        self.assertRows([("stock_change", scrap, -20)])

    def test_10_repair(self):
        self._need("repair")
        part = self._product("Part")
        self._bill(self._purchase(part))
        repair = self.env["repair.order"].create({
            "product_id": self._product("Device").id, "partner_id": self.customer.id, "company_id": self.company.id,
            "move_ids": [Command.create({
                "product_id": part.id, "product_uom_qty": 2, "repair_line_type": "add"})]})
        repair.action_validate()
        repair.action_repair_start()
        repair.move_ids.write({"quantity": 2, "picked": True})
        repair.action_repair_end()
        self.assertRows([("transfer", repair, -20)])

    def test_11_closing_reversed_twice(self):
        order = self._purchase(self._product())
        closing = self._close()
        values = [{"date": fields.Date.today()}]
        reversal = closing._reverse_moves(default_values_list=values, cancel=True)
        self.assertRows([("received_not_billed", order, 100)])
        reversal._reverse_moves(default_values_list=values, cancel=True)
        self.assertRows([])
