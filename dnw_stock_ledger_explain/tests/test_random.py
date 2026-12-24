import random

from odoo.tests import tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestRandom(LedgerCase):

    def _run(self, seed, steps=45):
        """Random business in random order. The total and the split must always hold."""
        rand = random.Random(seed)
        products = [self._product(f"{method} {number}", method)
                    for method in ("standard", "average", "fifo") for number in range(2)]
        purchases, sales, bills, invoices = [], [], [], []
        for step in range(steps):
            product = rand.choice(products)
            action = rand.choice(["buy", "buy", "sell", "sell", "bill", "bill", "invoice", "invoice", "count",
                                  "cost", "vendor_return", "customer_return", "credit", "close", "entry"])
            if action == "buy":
                purchases.append(self._purchase(product, rand.randint(1, 12), rand.choice([7, 10, 11.5, 13.33])))
            elif action == "sell":
                sales.append(self._sale(product, rand.randint(1, 9)))
            elif action == "bill" and purchases:
                order = purchases.pop(rand.randrange(len(purchases)))
                bills.append(self._bill(order, price=rand.choice([None, 9, 12.25])))
            elif action == "invoice" and sales:
                invoices.append(self._invoice(sales.pop(rand.randrange(len(sales)))))
            elif action == "count":
                self._count(product, rand.randint(0, 20))
            elif action == "cost" and product.cost_method != "fifo":
                self._set_cost(product, rand.choice([8, 10, 12.5]))
            elif action == "vendor_return" and purchases:
                self._return(rand.choice(purchases).picking_ids[:1], 1)
            elif action == "customer_return" and sales:
                self._return(rand.choice(sales).picking_ids[:1], 1)
            elif action == "credit" and (bills or invoices):
                self._credit(rand.choice(bills + invoices), quantity=1)
            elif action == "close" and self._odoo_difference():
                self._close()
            elif action == "entry":
                self._entry(rand.randint(-20, 20) or 5)
            self._pass_time()
            if step % 9 == 8:
                report = self._report()
                ours = {}
                for line in report.line_ids:
                    ours[line.account_id.id] = ours.get(line.account_id.id, 0) + line.difference
                ours = {account: round(amount, 2) for account, amount in ours.items() if round(amount, 2)}
                self.assertEqual(ours, self._odoo_difference(), f"seed {seed}, step {step}")
                bad = report.line_ids.filtered(lambda line: line.reason in ("unexplained", "closing"))
                self.assertFalse(bad.mapped(lambda line: (line.reason, line.product_id.name, line.difference)),
                                 f"seed {seed}, step {step}")

    def test_random_1(self):
        for seed in range(3):
            with self.subTest(seed=seed):
                self._run(seed)

    def test_random_2(self):
        for seed in range(3, 6):
            with self.subTest(seed=seed):
                self._run(seed)
