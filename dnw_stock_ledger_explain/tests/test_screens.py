from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import LedgerCase


@tagged("post_install", "-at_install")
class TestScreens(LedgerCase):

    def _user(self, login, groups):
        return new_test_user(self.env, login, groups, company_id=self.company.id,
                             company_ids=[(6, 0, self.company.ids)])

    def test_01_menu_summary_and_documents(self):
        """An accountant without stock rights can use everything."""
        picking = self._receive(self._product())
        self._layers(picking).account_move_id.button_draft()
        user = self._user("ledger.accountant", "account.group_account_readonly")
        action = self.env["dnw.stock.ledger.report"].with_user(user).action_open_report()
        report = self.env[action["res_model"]].with_user(user).browse(action["res_id"])
        self.assertEqual(report.summary_ids.reason, "not_posted")
        self.assertEqual(report.summary_ids.hint, "Post the entry.")
        self.assertEqual(self._stock_lines(report).document, picking.name)
        lines = self.env["dnw.stock.ledger.line"].with_user(user).search(
            report.summary_ids.action_open_lines()["domain"])
        self.assertEqual(lines, self._stock_lines(report))
        self.assertEqual(lines.action_open_document()["res_id"], picking.id)
        report.action_compute()
        self.assertEqual(len(self._stock_lines(report)), 1)

    def test_02_rights(self):
        user = self._user("ledger.stock", "stock.group_stock_manager")
        with self.assertRaises(AccessError):
            self.env["dnw.stock.ledger.report"].with_user(user).action_open_report()
        accountant = self._user("ledger.other", "account.group_account_manager")
        other = self.env["res.company"].create({"name": "Secret"})
        with self.assertRaises(AccessError):
            self.env["dnw.stock.ledger.report"].with_user(accountant).create(
                {"company_id": other.id}).action_compute()

    def test_03_nothing_is_booked(self):
        self._layers(self._receive(self._product())).account_move_id.button_draft()
        before = self.env["account.move"].search([]).mapped(lambda move: (move.id, move.state, move.write_date))
        self._report()
        self.assertEqual(
            self.env["account.move"].search([]).mapped(lambda move: (move.id, move.state, move.write_date)), before)
