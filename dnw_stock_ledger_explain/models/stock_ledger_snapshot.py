from odoo import api, fields, models


class StockLedgerSnapshot(models.Model):
    _name = "dnw.stock.ledger.snapshot"
    _description = "Open Items at a Stock Closing"
    _order = "date desc, id desc"

    company_id = fields.Many2one("res.company", required=True, index=True, ondelete="cascade")
    closing_move_id = fields.Many2one("account.move", index=True, ondelete="cascade", required=True)
    date = fields.Date(required=True)
    line_ids = fields.One2many("dnw.stock.ledger.snapshot.line", "snapshot_id")

    @api.model
    def _create_for_closing(self, company, closing_move, at_date=None):
        """Store the open items that this closing entry has booked."""
        items = self.env["dnw.stock.ledger.report"]._get_items(company, at_date)[0]
        return self.sudo().create({
            "company_id": company.id,
            "closing_move_id": closing_move.id,
            "date": closing_move.date,
            "line_ids": [
                fields.Command.create({
                    "kind": kind,
                    "product_id": product_id,
                    "res_model": res_model,
                    "res_id": res_id,
                    "account_id": account_id,
                    "reason": item["reason"],
                    "quantity": item["quantity"],
                    "amount": amount,
                })
                for (kind, product_id, res_model, res_id), item in items.items()
                for account_id, amount in item["amounts"].items()
            ],
        })


class StockLedgerSnapshotLine(models.Model):
    _name = "dnw.stock.ledger.snapshot.line"
    _description = "Open Item at a Stock Closing"

    snapshot_id = fields.Many2one("dnw.stock.ledger.snapshot", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="snapshot_id.company_id", store=True)
    kind = fields.Char(required=True)
    # plain numbers, so that a deleted product or document does not change what was booked
    product_id = fields.Integer()
    res_model = fields.Char()
    res_id = fields.Integer()
    account_id = fields.Many2one("account.account", required=True, ondelete="restrict")
    reason = fields.Char(required=True)
    quantity = fields.Float()
    amount = fields.Float()
