from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestScreens(LedgerCase):

    def test_01_menu_summary_and_documents(self):
        """An accountant without stock, purchase or sales rights can use everything."""
        order = self._purchase(self._product())
        user = new_test_user(self.env, "ledger.accountant", "account.group_account_readonly",
                             company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        action = self.env["dnw.stock.ledger.report"].with_user(user).action_open_report()
        report = self.env[action["res_model"]].with_user(user).browse(action["res_id"])
        self.assertEqual(report.summary_ids.reason, "received_not_billed")
        self.assertEqual(report.summary_ids.hint, "Enter the vendor bill, or post the draft.")
        self.assertEqual(report.line_ids.document, order.name)
        lines = self.env["dnw.stock.ledger.line"].with_user(user).search(
            report.summary_ids.action_open_lines()["domain"])
        self.assertEqual(lines, report.line_ids)
        self.assertEqual(lines.action_open_document()["res_id"], order.id)
        report.action_compute()
        self.assertEqual(len(report.line_ids), 1)

    def test_02_rights(self):
        user = new_test_user(self.env, "ledger.seller", "sales_team.group_sale_manager,stock.group_stock_manager",
                             company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        with self.assertRaises(AccessError):
            self.env["dnw.stock.ledger.report"].with_user(user).action_open_report()
        accountant = new_test_user(self.env, "ledger.other", "account.group_account_manager",
                                   company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        other = self.env["res.company"].create({"name": "Secret"})
        with self.assertRaises(AccessError):
            self.env["dnw.stock.ledger.report"].with_user(accountant).create(
                {"company_id": other.id}).action_compute()

    def test_03_an_accountant_closes(self):
        self._purchase(self._product())
        accountant = new_test_user(self.env, "ledger.closer", "account.group_account_manager",
                                   company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        self.company.with_user(accountant).action_close_stock_valuation(auto_post=True)
        self.assertRows([])
        self.assertEqual(len(self.env["dnw.stock.ledger.snapshot"].search([]).line_ids), 1)
