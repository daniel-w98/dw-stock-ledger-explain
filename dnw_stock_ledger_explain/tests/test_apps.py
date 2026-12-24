from odoo import Command
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestApps(LedgerCase):
    """Apps that are not required. A test is skipped when its app is not installed."""

    def test_01_bill_with_another_price(self):
        for method in ("standard", "average", "fifo"):
            product = self._product(method, method)
            order = self._purchase(product)
            self._deliver(product, 4)
            self._bill(order, price=13)
        self.assertRows([])

    def test_02_bill_without_its_correction(self):
        """The entry of the price difference is a draft. The document is the bill."""
        product = self._product()
        bill = self._bill(self._purchase(product), price=13)
        layer = product.stock_valuation_layer_ids.filtered("account_move_line_id")
        self.assertEqual(layer.value, 30)
        if layer.account_move_id == bill:
            self.skipTest("the bill itself is the entry")
        layer.account_move_id.button_draft()
        self.assertRows([("not_posted", bill, 30)])

    def test_03_bill_in_another_currency(self):
        euro = self.env.ref("base.EUR")
        euro.active = True
        self.env["res.currency.rate"].create({
            "currency_id": euro.id, "company_id": self.company.id, "name": "2020-01-01", "rate": 0.5})
        for method in ("standard", "average", "fifo"):
            product = self._product(method, method, cost=20)
            order = self._purchase(product, currency=euro)
            euro.rate_ids.filtered(lambda r: r.company_id == self.company).rate = 0.4
            self._bill(order)
            euro.rate_ids.filtered(lambda r: r.company_id == self.company).rate = 0.5
        report = self.assertRows(None)
        self.assertFalse(self._stock_lines(report), self._stock_lines(report).mapped(lambda l: (l.reason, l.document, l.difference)))

    def test_04_landed_cost(self):
        self._need("stock_landed_costs")
        first, second = self._product("First"), self._product("Second", "fifo")
        pickings = self._receive(first) + self._receive(second, 5)
        service = self.env["product.product"].create({
            "name": "Freight", "detailed_type": "service", "landed_cost_ok": True,
            "categ_id": self.categories["average"].id})
        cost = self.env["stock.landed.cost"].create({
            "picking_ids": [Command.set(pickings.ids)],
            "account_journal_id": self.categories["average"].property_stock_journal.id,
            "cost_lines": [Command.create({
                "name": "Freight", "product_id": service.id, "price_unit": 45, "split_method": "by_quantity",
                "account_id": self.expense_account.id})]})
        cost.compute_landed_cost()
        cost.button_validate()
        self.assertRows([])
        cost.account_move_id.button_draft()
        self.assertRows([("not_posted", cost, 30), ("not_posted", cost, 15)])

    def test_05_production(self):
        self._need("mrp_account")
        part, product = self._product("Part"), self._product("Machine", cost=0)
        self._receive(part, 20)
        order = self.env["mrp.production"].create({
            "product_id": product.id, "product_qty": 2,
            "move_raw_ids": [Command.create({
                "name": part.name, "product_id": part.id, "product_uom_qty": 6, "product_uom": part.uom_id.id,
                "location_id": self.warehouse.lot_stock_id.id,
                "location_dest_id": product.with_company(self.company).property_stock_production.id})]})
        order.action_confirm()
        order.qty_producing = 2
        order.move_raw_ids.quantity = 6
        order.move_raw_ids.picked = True
        order.button_mark_done()
        self.assertEqual(order.state, "done")
        self.assertRows([])
        self._layers(order.move_finished_ids).account_move_id.button_draft()
        self.assertRows([("not_posted", order, 60)])

    def test_06_dropship(self):
        self._need("stock_dropshipping")
        product = self._product()
        self._transfer(product, 3, self.env.ref("stock.stock_location_suppliers"),
                       self.env.ref("stock.stock_location_customers"), 10)
        self.assertRows([])

    def test_07_lots(self):
        if "lot_valuated" not in self.env["product.template"]._fields:
            self.skipTest("no valuation by lot in this version")
        product = self._product(tracking="lot", lot_valuated=True)
        lots = self.env["stock.lot"].create([{"name": name, "product_id": product.id} for name in ("A", "B")])
        for lot, cost in zip(lots, (10, 12)):
            self.env["stock.quant"].with_context(inventory_mode=True).create({
                "product_id": product.id, "location_id": self.warehouse.lot_stock_id.id, "lot_id": lot.id,
                "inventory_quantity": 5}).action_apply_inventory()
            lot.standard_price = cost
        self.assertRows([])
