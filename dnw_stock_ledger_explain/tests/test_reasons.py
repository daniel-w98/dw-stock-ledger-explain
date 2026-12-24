from datetime import timedelta

from odoo import Command, fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestReasons(LedgerCase):

    def test_01_nothing_open(self):
        """Odoo books each stock move. Then there is nothing to explain."""
        for method in ("standard", "average", "fifo"):
            product = self._product(method, method)
            self._receive(product, 10, 12)
            self._deliver(product, 4)
            self._count(product, 20)
            if method != "fifo":
                product.standard_price = 15
        report = self.assertRows([])
        self.assertTrue(report.stock_value)
        self.assertFalse(report.summary_ids)

    def test_02_no_entry(self):
        """Somebody deleted the entry of a receipt."""
        product = self._product()
        picking = self._receive(product)
        self._receive(product, 5)
        entry = self._layers(picking).account_move_id
        entry.button_draft()
        entry.with_context(force_delete=True).unlink()
        line = self._stock_lines(self.assertRows([("no_entry", picking, 100)]))
        self.assertEqual(line.quantity, 10)
        self.assertEqual(line.document, picking.name)
        self.assertFalse(line.move_id)

    def test_03_no_entry_for_a_cost_change(self):
        """A layer without a stock move is its own document."""
        product = self._product()
        self._receive(product)
        product.standard_price = 13
        layer = product.stock_valuation_layer_ids.sorted("id")[-1]
        layer.account_move_id.button_draft()
        layer.account_move_id.with_context(force_delete=True).unlink()
        line = self._stock_lines(self.assertRows([("no_entry", layer, 30)]))
        self.assertTrue(line.document)

    def test_04_draft_and_cancelled_entry(self):
        first, second = self._receive(self._product()), self._receive(self._product("Filter"), 5)
        entry, cancelled = self._layers(first).account_move_id, self._layers(second).account_move_id
        entry.button_draft()
        cancelled.button_draft()
        cancelled.button_cancel()
        report = self.assertRows([("not_posted", first, 100), ("not_posted", second, 50)])
        self.assertEqual(self._stock_lines(report).filtered(lambda l: l.move_id == cancelled).note, "The entry is cancelled")
        entry.action_post()
        self.assertRows([("not_posted", second, 50)])

    def test_05_entry_in_another_period(self):
        """The stock moved today, the entry has the date of last month."""
        picking = self._receive(self._product())
        layer, today = self._layers(picking), fields.Date.today()
        before = today - timedelta(days=30)
        layer.account_move_id.button_draft()
        layer.account_move_id.write({"name": False, "date": before})
        layer.account_move_id.action_post()
        self.assertRows([])
        report = self.assertRows([("other_date", picking, -100)], date=before)
        self.assertEqual(self._stock_lines(report).note, "The stock moved after this date")
        self.assertRows([], date=before - timedelta(days=1))
        # the other way round: the stock moved last month, the entry is of today
        layer.account_move_id.button_draft()
        layer.account_move_id.write({"name": False, "date": today})
        layer.account_move_id.action_post()
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE stock_valuation_layer SET create_date=%s WHERE id=%s",
            (fields.Datetime.now() - timedelta(days=30), layer.id))
        self.env.invalidate_all()
        report = self.assertRows([("other_date", picking, 100)], date=today - timedelta(days=5))
        self.assertEqual(self._stock_lines(report).note, f"Entry date {today}")

    def test_06_account_changed_on_the_category(self):
        picking = self._receive(self._product())
        new = self._account("110400", "New Stock", "asset_current")
        old = self.stock_account
        self.categories["average"].property_stock_valuation_account_id = new
        # two categories still use the old account, so both accounts are in the report
        report = self._report()
        self.assertEqual(report.difference, 0)
        self.assertEqual(
            {(line.reason, line.account_id, line.difference) for line in self._stock_lines(report)},
            {("other_account", new, 100.0), ("other_account", old, -100.0)})
        (self.categories["standard"] + self.categories["fifo"]).property_stock_valuation_account_id = new
        line = self._stock_lines(self.assertRows([("other_account", picking, 100)]))
        self.assertEqual(line.note, old.display_name)

    def test_07_somebody_changed_the_entry(self):
        picking = self._receive(self._product())
        self._change_amount(self._layers(picking).account_move_id, 80)
        line = self._stock_lines(self.assertRows([("other_amount", picking, 20)]))
        self.assertEqual((line.stock_value, line.ledger_value), (100, 80))

    def test_08_reversed_entry(self):
        picking = self._receive(self._product())
        entry = self._layers(picking).account_move_id
        reversal = entry._reverse_moves([{"date": fields.Date.today()}], cancel=True)
        line = self._stock_lines(self.assertRows([("reversed", reversal, 100)]))
        self.assertEqual(line.note, f"Reversal of {entry.name}")

    def test_09_manual_valuation(self):
        """One line per product, and nothing left after the switch to automated."""
        category = self._category("average", "manual_periodic")
        product = self._product(categ_id=category.id)
        self._receive(product)
        self._deliver(product)
        line = self._stock_lines(self.assertRows([("not_automated", product, 60)]))
        self.assertEqual(line.quantity, 6)
        self._entry(60)
        self.assertEqual(self._report().difference, 0)
        category.property_valuation = "real_time"
        entry = self.env["account.move.line"].search(
            [("account_id", "=", self.stock_account.id), ("product_id", "=", False)]).move_id
        self.assertRows([("by_hand", entry, -60)])
        self._receive(product, 5)
        self.assertRows([("by_hand", entry, -60)])

    def test_10_back_to_manual(self):
        product = self._product()
        self._receive(product)
        self.categories["average"].property_valuation = "manual_periodic"
        self.assertRows([("not_automated", product, 100)])

    def test_11_by_hand(self):
        product = self._product()
        self._receive(product)
        first, second = self._entry(25), self._entry(-7, product=product)
        report = self.assertRows([("by_hand", first, -25), ("by_hand", second, 7)])
        self.assertEqual(self._stock_lines(report).filtered(lambda l: l.move_id == second).product_id, product)
        draft = self._entry(99)
        draft.button_draft()
        self.assertRows([("by_hand", first, -25), ("by_hand", second, 7)])

    def test_12_bill_on_the_stock_account(self):
        bill = self.env["account.move"].create({
            "move_type": "in_invoice", "partner_id": self.vendor.id, "invoice_date": fields.Date.today(),
            "invoice_line_ids": [Command.create({
                "name": "Freight", "quantity": 1, "price_unit": 40, "account_id": self.stock_account.id,
                "tax_ids": False})],
        })
        bill.action_post()
        self.assertRows([("bill", bill, -40)])

    def test_13_product_on_the_entry_was_removed(self):
        """The amount is right, only the product is missing. That is no difference."""
        picking = self._receive(self._product())
        entry = self._layers(picking).account_move_id
        entry.button_draft()
        entry.line_ids.product_id = False
        entry.action_post()
        self.assertRows([])

    def test_14_archived_product(self):
        product = self._product()
        self._receive(product)
        self._deliver(product, 10)
        product.active = False
        self.assertRows([])
        product.active = True
        self._receive(product)
        product.active = False
        self.assertRows([])

    def test_15_change_of_cost_method(self):
        product = self._product()
        self._receive(product, 10, 10)
        self._receive(product, 10, 14)
        self.categories["average"].property_cost_method = "standard"
        self.assertRows([])

    def test_16_product_moves_to_another_category(self):
        """Odoo books the stock out of the old account and into the new one."""
        product = self._product()
        self._receive(product)
        new = self._account("110400", "New Stock", "asset_current")
        product.categ_id = self._category("fifo", account=new)
        report = self._report()
        self.assertEqual(report.difference, 0)
        self.assertRows(None)

    def test_17_other_company(self):
        """Stock and entries of another company do not count."""
        self._receive(self._product())
        before = self._report()
        other = self._new_company("Other")
        env = self.env(context=dict(self.env.context, allowed_company_ids=other.ids))
        report = env["dnw.stock.ledger.report"].create({"company_id": other.id})
        report.action_compute()
        self.assertEqual((report.stock_value, report.ledger_value), (0, 0))
        self.assertEqual(self._report().stock_value, before.stock_value)

    def test_18_stock_below_zero(self):
        """Odoo books the correction when the goods arrive."""
        for method in ("average", "fifo"):
            product = self._product(method, method)
            self._deliver(product, 4)
            self._receive(product, 10, 12)
        self.assertRows([])
