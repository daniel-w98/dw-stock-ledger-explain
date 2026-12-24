from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestCosts(LedgerCase):

    def test_01_late_bill_average(self):
        """4 of 10 left at 10. The bill says 15: they should have left at 15."""
        product = self._product()
        purchase = self._purchase(product)
        sale = self._sale(product)
        self._invoice(sale)
        self.assertRows([("received_not_billed", purchase, 100)])
        self._bill(purchase, price=15)
        self.assertRows([("cost_after", sale, -20)])

    def test_02_late_bill_fifo(self):
        product = self._product(method="fifo")
        purchase = self._purchase(product)
        self._bill(self._purchase(product, price=12))
        sale = self._sale(product)
        self._invoice(sale)
        self._bill(purchase, price=15)
        self.assertRows([("cost_after", sale, -20)])

    def test_03_cost_by_hand(self):
        product = self._product()
        self._bill(self._purchase(product))
        self._set_cost(product, 13)
        self.assertRows([("cost_manual", product, 30)])

    def test_04_below_zero_average(self):
        product = self._product()
        sale = self._sale(product)
        self._invoice(sale)
        purchase = self._purchase(product, price=12)
        self._bill(purchase)
        # sold 4 at 10, replaced at 12
        self.assertRows([("below_zero", purchase, -8)])

    def test_05_below_zero_fifo(self):
        product = self._product(method="fifo")
        sale = self._sale(product)
        self._invoice(sale)
        self._bill(self._purchase(product, price=12))
        report = self._report()
        self.assertEqual(report.line_ids.mapped("reason"), ["below_zero"])
        self.assertRows([("below_zero", sale, report.difference)])

    def test_06_three_causes_at_once(self):
        """Late price, a cost typed by hand and stock below zero on one product."""
        product = self._product()
        first = self._sale(product, quantity=2)
        self._invoice(first)
        purchase = self._purchase(product, quantity=12, price=11)
        self._bill(purchase)
        self.assertRows([("below_zero", purchase, -2)])
        late = self._purchase(product, quantity=10, price=11)
        second = self._sale(product, quantity=5)
        self._invoice(second)
        self._bill(late, price=13)
        self.assertRows([("below_zero", purchase, -2), ("cost_after", second, -5)])
        self._set_cost(product, 14)
        self.assertRows([("below_zero", purchase, -2), ("cost_after", second, -5), ("cost_manual", product, 30)])
        third = self._sale(product, quantity=5)
        self._invoice(third)
        self.assertRows([("below_zero", purchase, -2), ("cost_after", second, -5), ("cost_manual", product, 30)])

    def test_07_standard_cost(self):
        product = self._product(method="standard")
        purchase = self._purchase(product, price=13)
        self.assertRows([("received_not_billed", purchase, 100)])
        self._bill(purchase)
        self.assertRows([("price_difference", purchase, -30)])
        self._set_cost(product, 12)
        self.assertRows([("price_difference", purchase, -30), ("cost_manual", product, 20)])
        sale = self._sale(product)
        self._invoice(sale)
        self.assertRows([("price_difference", purchase, -30), ("cost_manual", product, 20)])

    def test_08_standard_cost_with_difference_account(self):
        self.categories["standard"].property_price_difference_account_id = self.env["account.account"].search(
            [("account_type", "=", "expense")], limit=1)
        product = self._product(method="standard")
        self._bill(self._purchase(product, price=13))
        self.assertRows([])

    def test_09_six_months_of_late_bills(self):
        """The plan's stop rule: a normal average cost flow must be explained completely."""
        for method in ("average", "fifo"):
            for number in range(3):
                product = self._product(f"{method} {number}", method)
                for month in range(6):
                    purchase = self._purchase(product, quantity=10 + month, price=10)
                    self._invoice(self._sale(product, quantity=7 + number))
                    self._bill(purchase, price=10 + month / 3)
        report = self._report()
        self.assertEqual(set(report.line_ids.mapped("reason")) - {"rounding"}, {"cost_after"})
        rounding = report.line_ids.filtered(lambda line: line.reason == "rounding")
        self.assertLess(sum(map(abs, rounding.mapped("amount"))), 2)
        self.assertEqual(round(sum(report.line_ids.mapped("difference")), 2),
                         round(sum(self._odoo_difference().values()), 2))
