from odoo import fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestClosing(LedgerCase):

    def test_01_bill_after_closing(self):
        product = self._product()
        order = self._purchase(product)
        self._close()
        report = self.assertRows([])
        self.assertEqual((report.line_ids.state, report.line_ids.amount), ("booked", 100))
        self._bill(order)
        report = self.assertRows([("received_not_billed", order, -100)])
        self.assertEqual(report.line_ids.state, "solved")
        self._close()
        self.assertFalse(self.assertRows([]).line_ids)

    def test_02_more_than_ten_closings(self):
        product = self._product()
        for _number in range(12):
            self._purchase(product, quantity=1)
            self._close()
        report = self.assertRows([])
        self.assertEqual(len(report.line_ids), 12)
        order = self._purchase(product, quantity=1)
        self.assertRows([("received_not_billed", order, 10)])

    def test_03_closing_reversed_or_cancelled(self):
        product = self._product()
        order = self._purchase(product)
        closing = self._close()
        closing._reverse_moves([{"date": fields.Date.today()}], cancel=True)
        self.assertRows([("received_not_billed", order, 100)])
        closing = self._close()
        self.assertRows([])
        closing.button_draft()
        self.assertRows([("received_not_billed", order, 100)])
        closing.unlink()
        self.assertRows([("received_not_billed", order, 100)])

    def test_04_closing_before_the_module(self):
        """A closing without a copy gives one honest row until the next closing."""
        product = self._product()
        order = self._purchase(product)
        self._close()
        self.env["dnw.stock.ledger.snapshot"].search([]).unlink()
        self._bill(order)
        none = self.env["res.partner"]
        self.assertRows([("closing", none, -100)])
        self._close()
        self.assertFalse(self.assertRows([]).line_ids)

    def test_05_months(self):
        """Four months with goods received and not billed: each month shows only its own amount."""
        product = self._product()
        for _month in range(4):
            purchase = self._purchase(product, quantity=4)
            sale = self._sale(product, quantity=4)
            self._invoice(sale)
            self.assertRows([("received_not_billed", purchase, 40)])
            self._bill(purchase, price=15)
            self.assertRows([])
            self._entry(5)
            self._close()
            self.assertFalse(self.assertRows([]).line_ids)

    def test_06_past_date(self):
        product = self._product()
        order = self._purchase(product)
        self._move_dates(order.picking_ids, 30)
        sale = self._sale(product)
        self.assertRows([("received_not_billed", order, 100)], date=self._ago(10))
        closing = self._close(at_date=self._ago(10))
        self.assertEqual(closing.date, self._ago(10))
        self.assertRows([], date=self._ago(10))
        self.assertRows([("received_not_billed", order, 100)], date=self._ago(11))
        self.assertRows([("delivered_not_invoiced", sale, -40)])

    def test_07_closing_posted_later(self):
        product = self._product()
        order = self._purchase(product)
        closing = self._close(auto_post=False)
        self.assertRows([("received_not_billed", order, 100)])
        closing.action_post()
        self.assertRows([])

    def test_08_two_accounts_do_not_hide_each_other(self):
        account = self.stock_account.copy({"code": "110199"})
        self.categories["fifo"].property_stock_valuation_account_id = account
        first = self._purchase(self._product())
        second = self._purchase(self._product("Second", "fifo", purchase_method="purchase"), receive=0)
        self._bill(second)
        report = self.assertRows([("received_not_billed", first, 100), ("billed_not_received", second, -100)])
        self.assertEqual(report.difference, 0)
        self.assertEqual(len(report.line_ids.account_id), 2)
