from odoo import Command, fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestApps(LedgerCase):

    def _need(self, module):
        if self.env["ir.module.module"]._get(module).state != "installed":
            self.skipTest(f"{module} is not installed")

    def _production(self, extra_cost=0):
        part, product = self._product("Part"), self._product("Machine", cost=0)
        self._bill(self._purchase(part))
        order = self.env["mrp.production"].create({
            "product_id": product.id, "product_qty": 1, "company_id": self.company.id,
            "move_raw_ids": [Command.create({"product_id": part.id, "product_uom_qty": 6})],
        })
        order.action_confirm()
        if extra_cost:
            order.extra_cost = extra_cost
        order.qty_producing = 1
        order._set_qty_producing()
        order.move_raw_ids.quantity = 6
        order.move_raw_ids.picked = True
        order.button_mark_done()
        self.assertEqual(order.state, "done")
        return order

    def test_01_production(self):
        self._need("mrp_account")
        self._production()
        self.assertRows([])

    def test_02_production_with_extra_cost(self):
        self._need("mrp_account")
        order = self._production(extra_cost=5)
        self.assertRows([("production", order, 5)])
        order = self.env["mrp.unbuild"].create({
            "mo_id": order.id, "product_id": order.product_id.id, "product_qty": 1, "company_id": self.company.id})
        order.action_unbuild()
        report = self._report()
        self.assertFalse(set(report.line_ids.mapped("reason")) - {"production", "unbuild", "cost_after"})
        self.assertEqual(report.difference, round(sum(self._odoo_difference().values()), 2))

    def test_03_wip_entry(self):
        self._need("mrp_account")
        part, product = self._product("Part"), self._product("Machine", cost=0)
        self._bill(self._purchase(part))
        order = self.env["mrp.production"].create({
            "product_id": product.id, "product_qty": 1, "company_id": self.company.id,
            "move_raw_ids": [Command.create({"product_id": part.id, "product_uom_qty": 6})],
        })
        order.action_confirm()
        entry = self._entry(-60)
        entry.wip_production_ids = order
        self.assertRows([("wip", order, 60)])

    def test_04_landed_cost(self):
        self._need("stock_landed_costs")
        product = self._product()
        purchase = self._purchase(product)
        self._bill(purchase)
        freight = self.env["product.product"].create({
            "name": "Freight", "type": "service", "landed_cost_ok": True})
        cost = self.env["stock.landed.cost"].create({
            "picking_ids": [Command.set(purchase.picking_ids.ids)],
            "account_journal_id": self.company.account_stock_journal_id.id,
            "cost_lines": [Command.create({
                "product_id": freight.id, "price_unit": 30, "split_method": "equal", "name": "Freight",
                "account_id": self.env["account.account"].search([("account_type", "=", "expense")], limit=1).id})],
        })
        cost.compute_landed_cost()
        cost.button_validate()
        self.assertRows([])
        sale = self._sale(product)
        self._invoice(sale)
        self.assertRows([])
        cost = cost.copy({"picking_ids": [Command.set(purchase.picking_ids.ids)]})
        cost.compute_landed_cost()
        cost.button_validate()
        # 4 of 10 already left, Odoo books their 12 of the 30 as an expense at once
        self.assertRows([])

    def test_05_dropship(self):
        self._need("stock_dropshipping")
        product = self._product(route_ids=[Command.link(self.env.ref("stock_dropshipping.route_drop_shipping").id)])
        self.env["product.supplierinfo"].create({
            "partner_id": self.vendor.id, "product_tmpl_id": product.product_tmpl_id.id, "price": 10})
        sale = self._sale(product, deliver=0)
        purchase = self.env["purchase.order"].search([("partner_id", "=", self.vendor.id)], order="id desc", limit=1)
        purchase.button_confirm()
        self._transfer(purchase.picking_ids, 4)
        self.assertRows([])
        self._invoice(sale)
        report = self._report()
        self.assertEqual(report.difference, round(sum(self._odoo_difference().values()), 2))
        self._bill(purchase)
        self.assertRows([])

    def test_06_subcontracting(self):
        self._need("mrp_subcontracting_purchase")
        part, product = self._product("Part"), self._product("Assembled", cost=0)
        self._bill(self._purchase(part))
        self.env["mrp.bom"].create({
            "product_tmpl_id": product.product_tmpl_id.id, "type": "subcontract",
            "subcontractor_ids": [Command.link(self.vendor.id)], "company_id": self.company.id,
            "bom_line_ids": [Command.create({"product_id": part.id, "product_qty": 3})],
        })
        self.env["stock.quant"].with_context(inventory_mode=True).create({
            "product_id": part.id, "location_id": self.company.subcontracting_location_id.id,
            "inventory_quantity": 6}).action_apply_inventory()
        self._close()
        order = self._purchase(product, quantity=2, price=7)
        report = self._report()
        self.assertEqual(report.difference, round(sum(self._odoo_difference().values()), 2))
        purchase_rows = report.line_ids.filtered(lambda line: line.res_model == "purchase.order")
        self.assertEqual((purchase_rows.reason, purchase_rows.difference, purchase_rows.quantity),
                         ("received_not_billed", 14, 2))
        self._bill(order)
        self.assertRows([])

    def _pos_session(self):
        config = self.env["pos.config"].create({"name": "Shop", "company_id": self.company.id})
        config.open_ui()
        return config.current_session_id

    def _pos_order(self, session, product, quantity=2, invoice=False):
        amount = quantity * 100.0
        order = self.env["pos.order"].create({
            "session_id": session.id, "company_id": self.company.id, "partner_id": self.customer.id,
            "amount_tax": 0, "amount_total": amount, "amount_paid": 0, "amount_return": 0, "to_invoice": invoice,
            "lines": [Command.create({
                "product_id": product.id, "qty": quantity, "price_unit": 100, "name": "line",
                "price_subtotal": amount, "price_subtotal_incl": amount})],
        })
        payment = self.env["pos.make.payment"].with_context(active_id=order.id, active_ids=order.ids).create({
            "amount": amount, "payment_method_id": session.payment_method_ids.filtered(lambda method: method.type == "cash")[:1].id
            or session.payment_method_ids[0].id})
        payment.check()
        return order

    def test_08_point_of_sale(self):
        self._need("point_of_sale")
        product = self._product()
        self._bill(self._purchase(product))
        session = self._pos_session()
        order = self._pos_order(session, product, 2)
        self.assertEqual(order.picking_ids.state, "done")
        self.assertRows([("pos_open", session, -20)])
        self._pos_order(session, product, 1, invoice=True)
        self.assertRows([("pos_open", session, -20)])
        self._close()
        cash = session.payment_method_ids.filtered(lambda method: method.type == "cash")[:1]
        session.close_session_from_ui({cash.id: 200})
        self.assertEqual(session.state, "closed")
        report = self.assertRows([("pos_open", session, 20)])
        self.assertEqual(report.line_ids.state, "solved")

    def test_07_kit_sale(self):
        self._need("sale_mrp")
        part, kit = self._product("Part"), self._product("Kit", cost=0)
        self._bill(self._purchase(part))
        self.env["mrp.bom"].create({
            "product_tmpl_id": kit.product_tmpl_id.id, "type": "phantom", "company_id": self.company.id,
            "bom_line_ids": [Command.create({"product_id": part.id, "product_qty": 2})],
        })
        sale = self._sale(kit, quantity=2, deliver=0)
        self._transfer(sale.picking_ids, 4)
        report = self.assertRows([("delivered_not_invoiced", sale, -40)])
        self.assertEqual(report.line_ids.quantity, 2)
        self._invoice(sale)
        self.assertRows([])
