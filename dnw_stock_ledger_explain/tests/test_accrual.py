from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestAccrual(LedgerCase):
    """The button in Odoo's stock valuation screen also books accrual entries."""

    def setUp(self):
        super().setUp()
        self.today = fields.Date.context_today(self.env.user)
        self.order = self._purchase(self._product())
        self.sale = self._sale(self.order.order_line.product_id)

    def _close_with_accruals(self):
        """As the button does. Returns the accrual entries and the closing entry."""
        before = self.env["account.move"].search([])
        self.company.action_close_stock_valuation(include_accruals=True, auto_post=True)
        moves = self.env["account.move"].search([]) - before
        closing = moves.filtered("inventory_closing")
        return (moves - closing).filtered(lambda move: move.state == "posted"), closing

    def _post_reversals(self, accruals):
        """What Odoo's scheduled action does on the next day."""
        reversals = accruals.reversal_move_ids
        self.assertEqual(set(reversals.mapped("state")), {"draft"})
        reversals.write({"date": self.today, "auto_post": "no"})
        reversals.action_post()

    def _accrual_rows(self, accruals):
        return [("accrual", move, -sum(move.line_ids.filtered(
            lambda line: line.account_id == self.stock_account).mapped("balance"))) for move in accruals]

    def test_01_accruals_only(self):
        accruals, closing = self._close_with_accruals()
        self.assertEqual(len(accruals), 2)
        self.assertFalse(closing)
        open_rows = [("received_not_billed", self.order, 100), ("delivered_not_invoiced", self.sale, -40)]
        rows = self._accrual_rows(accruals)
        self.assertEqual(sorted(row[2] for row in rows), [-100, 40])
        report = self.assertRows(open_rows + rows)
        self.assertEqual(report.difference, 0)
        self._post_reversals(accruals)
        self.assertRows(open_rows)
        self._bill(self.order)
        self._invoice(self.sale)
        self.assertRows([])

    def test_02_accruals_and_closing(self):
        entry = self._entry(25)
        accruals, closing = self._close_with_accruals()
        self.assertTrue(closing)
        report = self.assertRows([])
        self.assertEqual(report.closing_move_id, closing)
        self.assertEqual(set(report.line_ids.mapped("state")), {"booked"})
        self.assertNotIn(entry.id, report.line_ids.filtered(lambda line: line.res_model == "account.move").mapped("res_id"))
        self._post_reversals(accruals)
        report = self.assertRows([
            (reason, move, -amount) for reason, move, amount in self._accrual_rows(accruals)])
        self.assertEqual(report.difference, 60)
        # the next closing starts clean
        self._close()
        self.assertRows([])

    def test_03_report_on_a_date(self):
        accruals = self._close_with_accruals()[0]
        self.assertRows([("received_not_billed", self.order, 100), ("delivered_not_invoiced", self.sale, -40),
                         *self._accrual_rows(accruals)], date=self.today)
        self.assertEqual(set(accruals.reversal_move_ids.mapped("date")), {self.today + timedelta(days=1)})
