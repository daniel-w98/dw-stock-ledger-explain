from datetime import timedelta

from odoo import Command, fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestInterim(LedgerCase):
    """The stock input and output accounts, per order."""

    def test_01_received_not_billed(self):
        product = self._product(purchase_method="receive")
        order = self._purchase(product)
        self.assertInterim([("received_not_billed", order, 10, -100)])
        self._bill(order, quantity=4)
        self.assertInterim([("received_not_billed", order, 6, -60)])
        self._bill(order)
        self.assertInterim([])
        self.assertRows([])

    def test_02_draft_bill(self):
        order = self._purchase(self._product())
        order.action_create_invoice()
        line = self.assertInterim([("received_not_billed", order, 10, -100)]).line_ids
        self.assertEqual(line.note, "A draft bill exists")
        self.assertEqual(line.document, order.name)

    def test_03_billed_not_received(self):
        order = self._purchase(self._product(purchase_method="purchase"), receive=False)
        self._bill(order)
        self.assertInterim([("billed_not_received", order, -10, 100)])
        self._finish(order.picking_ids, 10)
        self.assertInterim([])

    def test_04_delivered_not_invoiced(self):
        product = self._product(invoice_policy="delivery")
        self._bill(self._purchase(product))
        order = self._sale(product)
        self.assertInterim([("delivered_not_invoiced", order, 4, 40)])
        self._invoice(order)
        self.assertInterim([])

    def test_05_invoiced_not_delivered(self):
        product = self._product(invoice_policy="order")
        self._bill(self._purchase(product))
        order = self._sale(product, deliver=False)
        self._invoice(order)
        self.assertInterim([("invoiced_not_delivered", order, -4, -40)])
        self._finish(order.picking_ids, 4)
        self.assertInterim([])

    def test_06_return_without_credit_note(self):
        order = self._purchase(self._product())
        bill = self._bill(order)
        self._return(order.picking_ids, 3)
        self.assertInterim([("return_no_credit", order, -3, 30)])
        self._credit(bill, quantity=3)
        self.assertInterim([])

    def test_07_credit_note_without_return(self):
        order = self._purchase(self._product())
        self._credit(self._bill(order), quantity=2)
        self.assertInterim([("credit_no_return", order, 2, -20)])

    def test_08_customer_return(self):
        product = self._product(invoice_policy="delivery")
        self._bill(self._purchase(product))
        order = self._sale(product)
        invoice = self._invoice(order)
        self._return(order.picking_ids, 1)
        self.assertInterim([("return_no_credit", order, -1, -10)])
        self._credit(invoice, quantity=1)
        self.assertInterim([])

    def test_09_price_difference(self):
        """Same quantity, another amount: somebody changed the entry of the receipt."""
        order = self._purchase(self._product())
        self._change_amount(self._layers(order.picking_ids).account_move_id, 90)
        self._bill(order)
        self.assertInterim([("price_difference", order, 0, 10)])

    def test_10_past_date(self):
        """Reconciled today, still open on the day before the bill."""
        today, yesterday = fields.Date.today(), fields.Date.today() - timedelta(days=1)
        order = self._purchase(self._product())
        entry = self._layers(order.picking_ids).account_move_id
        entry.button_draft()
        entry.write({"name": False, "date": yesterday})
        entry.action_post()
        self._bill(order)
        self.assertInterim([], today)
        self.assertInterim([("received_not_billed", order, 10, -100)], yesterday)

    def test_11_without_an_order(self):
        product = self._product()
        receipt, delivery = self._receive(product), self._deliver(product)
        entry = self._entry(25, account=self.input_account)
        self.assertInterim([
            ("transfer", receipt, 10, -100), ("transfer", delivery, 4, 40), ("by_hand", entry, 0, 25)])

    def test_12_units(self):
        """Bought by the dozen, stocked by the piece."""
        order = self._purchase(self._product(), quantity=2, price=120, unit=self.env.ref("uom.product_uom_dozen"))
        self.assertInterim([("received_not_billed", order, 24, -240)])
        self._bill(order, quantity=1)
        self.assertInterim([("received_not_billed", order, 12, -120)])

    def test_13_dropship(self):
        self._need("stock_dropshipping")
        product = self._product()
        product.write({"seller_ids": [Command.create({"partner_id": self.vendor.id, "price": 10})],
                       "route_ids": [Command.set(self.env.ref("stock_dropshipping.route_drop_shipping").ids)]})
        sale = self._sale(product, deliver=False)
        purchase = sale._get_purchase_orders()
        purchase.button_confirm()
        self._finish(purchase.picking_ids, 4)
        self.assertInterim([("received_not_billed", purchase, 4, -40), ("delivered_not_invoiced", sale, 4, 40)])
        self._bill(purchase)
        self._invoice(sale)
        self.assertInterim([])

    def test_14_other_accounting_mode(self):
        """Bills do not use the interim accounts then, so there is nothing to compare."""
        self._purchase(self._product())
        self.company.anglo_saxon_accounting = False
        self.assertFalse(self._report().interim_summary_ids)

    def test_15_accountant(self):
        """The interim lines open without stock or purchase rights."""
        order = self._purchase(self._product())
        report = self._report()
        action = report.interim_summary_ids.action_open_lines()
        lines = self.env["dnw.stock.ledger.line"].search(action["domain"])
        self.assertEqual((lines.section, lines.document), ("interim", order.name))
        self.assertEqual(report.interim_summary_ids.hint, "Enter the vendor bill, or post the draft.")

    def test_16_stock_count(self):
        product = self._product()
        self._count(product, 5)
        move = product.stock_move_ids
        self.assertInterim([("stock_change", move, 5, -50)])

    def test_17_landed_cost(self):
        self._need("stock_landed_costs")
        order = self._purchase(self._product())
        self._bill(order)
        freight = self.env["product.product"].create({
            "name": "Freight", "detailed_type": "service", "landed_cost_ok": True, "categ_id": self.categories["average"].id})
        bill = self.env["account.move"].create({
            "move_type": "in_invoice", "partner_id": self.vendor.id, "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "product_id": freight.id, "price_unit": 45, "tax_ids": False, "is_landed_costs_line": True,
                "account_id": self.input_account.id})]})
        bill.action_post()
        cost = self.env["stock.landed.cost"].browse(bill.button_create_landed_costs()["res_id"])
        cost.write({"picking_ids": [Command.set(order.picking_ids.ids)],
                    "account_journal_id": self.categories["average"].property_stock_journal.id})
        cost.cost_lines.price_unit = 40
        cost.compute_landed_cost()
        cost.button_validate()
        report = self.assertInterim(None)
        lines = report.line_ids.filtered(lambda line: line.section == "interim")
        self.assertEqual(set(lines.mapped("reason")), {"landed_cost"})
        self.assertEqual(set(lines.mapped("document")), {cost.name})
        self.assertEqual(sum(lines.mapped("ledger_value")), 5)

    def test_18_production(self):
        self._need("mrp_account")
        part, product = self._product("Part"), self._product("Machine", cost=0)
        self._bill(self._purchase(part, 20))
        location = product.with_company(self.company).property_stock_production
        # no cost account anywhere: Odoo then uses the interim accounts
        location.write({"valuation_in_account_id": False, "valuation_out_account_id": False})
        self.categories["average"].property_stock_account_production_cost_id = False
        order = self.env["mrp.production"].create({
            "product_id": product.id, "product_qty": 2,
            "move_raw_ids": [Command.create({
                "name": part.name, "product_id": part.id, "product_uom_qty": 6, "product_uom": part.uom_id.id,
                "location_id": self.warehouse.lot_stock_id.id, "location_dest_id": location.id})]})
        order.action_confirm()
        order.qty_producing = 2
        order.move_raw_ids.quantity = 6
        order.move_raw_ids.picked = True
        order.button_mark_done()
        self.assertInterim([("production", order, 6, 60), ("production", order, 2, -60)])

    def test_19_point_of_sale(self):
        self._need("point_of_sale")
        product = self._product(available_in_pos=True)
        self._bill(self._purchase(product))
        cash = self.env["account.journal"].create({
            "name": "Till", "code": "TILX", "type": "cash", "company_id": self.company.id})
        method = self.env["pos.payment.method"].create({
            "name": "Cash", "journal_id": cash.id, "company_id": self.company.id})
        config = self.env["pos.config"].create({
            "name": "Till", "company_id": self.company.id, "payment_method_ids": [Command.set(method.ids)]})
        self.company.point_of_sale_update_stock_quantities = "real"
        config.open_ui()
        session = config.current_session_id
        session.state = "opened"
        order = self.env["pos.order"].create({
            "company_id": self.company.id, "session_id": session.id, "amount_tax": 0, "amount_total": 40,
            "amount_paid": 0, "amount_return": 0, "lines": [Command.create({
                "name": "Line", "product_id": product.id, "qty": 2, "price_unit": 20, "discount": 0,
                "price_subtotal": 40, "price_subtotal_incl": 40})]})
        order.add_payment({"pos_order_id": order.id, "amount": 40, "payment_method_id": method.id})
        order.action_pos_order_paid()
        order._create_order_picking()
        self.assertInterim([("pos", session, 2, 20)])
        session.post_closing_cash_details(40)
        session.close_session_from_ui()
        self.assertEqual(session.state, "closed")
        self.assertInterim([])
