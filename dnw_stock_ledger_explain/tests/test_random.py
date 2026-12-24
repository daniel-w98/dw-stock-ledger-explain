import random

from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestRandom(LedgerCase):

    def test_random_stories(self):
        """Many random steps. The lines must always add up, and only touched entries may show."""
        for seed in range(4):
            rng = random.Random(seed)
            products = [self._product(f"{method} {seed}", method) for method in ("standard", "average", "fifo")]
            with self.subTest(seed=seed):
                for _step in range(12):
                    product = rng.choice(products)
                    action = rng.choice(("receive", "deliver", "count", "cost"))
                    if action == "receive":
                        self._receive(product, rng.randint(1, 20), rng.choice((9.99, 10.33, 12, 7.77)))
                    elif action == "deliver":
                        self._deliver(product, rng.randint(1, 15))
                    elif action == "count":
                        self._count(product, rng.randint(0, 30))
                    elif product.cost_method != "fifo" and product.quantity_svl > 0:
                        product.standard_price = rng.choice((8.11, 11.5, 13))
                self.assertRows([], msg=f"seed {seed}")
        entries = self.env["stock.valuation.layer"].search(
            [("company_id", "=", self.company.id), ("account_move_id", "!=", False)]).account_move_id
        for number, entry in enumerate(random.Random(9).sample(list(entries), 9)):
            if number % 3 == 0:
                entry.button_draft()
            elif number % 3 == 1:
                self._change_amount(entry, 1.23)
            else:
                entry._reverse_moves([{"date": entry.date}], cancel=True)
        self._entry(33.33)
        report = self.assertRows(None)
        self.assertEqual(
            set(self._stock_lines(report).mapped("reason")), {"not_posted", "other_amount", "reversed", "by_hand"})
        self.assertEqual(len(self._stock_lines(report)), 10)
