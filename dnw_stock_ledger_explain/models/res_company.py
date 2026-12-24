from odoo import models


class ResCompany(models.Model):
    _inherit = "res.company"

    def action_close_stock_valuation(self, at_date=None, auto_post=False):
        """Keep a copy of the open items next to each closing entry."""
        action = super().action_close_stock_valuation(at_date=at_date, auto_post=auto_post)
        if action and action.get("res_id"):
            self.env["dnw.stock.ledger.snapshot"]._create_for_closing(
                self, self.env["account.move"].browse(action["res_id"]), at_date
            )
        return action
