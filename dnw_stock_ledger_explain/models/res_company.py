from odoo import models


class ResCompany(models.Model):
    _inherit = "res.company"

    def action_close_stock_valuation(self, at_date=None, **kwargs):
        """Keep a copy of the open items next to each closing entry."""
        action = super().action_close_stock_valuation(at_date=at_date, **kwargs)
        if action:
            # with accruals Odoo returns several entries
            moves = self.env["account.move"].browse(action.get("res_id"))
            if not moves:
                moves = moves.search(action["domain"])
            closing = moves.filtered("inventory_closing")
            if closing:
                self.env["dnw.stock.ledger.snapshot"]._create_for_closing(self, closing, at_date)
        return action
