from collections import defaultdict
from datetime import datetime, time

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import float_compare

REASONS = [
    ("no_entry", "No journal entry"),
    ("not_posted", "Entry not posted"),
    ("other_date", "Entry in another period"),
    ("other_account", "Booked on another account"),
    ("other_amount", "Entry with another amount"),
    ("reversed", "Entry was reversed"),
    ("not_automated", "Valuation is not automated"),
    ("bill", "Bill or invoice on stock account"),
    ("exchange", "Exchange difference"),
    ("by_hand", "Journal entry by hand"),
    ("rounding", "Rounding"),
    # interim accounts
    ("received_not_billed", "Received, not billed"),
    ("billed_not_received", "Billed, not received"),
    ("delivered_not_invoiced", "Delivered, not invoiced"),
    ("invoiced_not_delivered", "Invoiced, not delivered"),
    ("credit_no_return", "Credit note without a return"),
    ("return_no_credit", "Return without a credit note"),
    ("price_difference", "Price or cost difference"),
    ("landed_cost", "Landed cost"),
    ("production", "Production"),
    ("pos", "Point of Sale session"),
    ("transfer", "Transfer without an order"),
    ("stock_change", "Stock count or scrap"),
]
SECTIONS = [("stock", "Stock accounts"), ("interim", "Interim accounts")]


class StockLedgerReport(models.TransientModel):
    _name = "dnw.stock.ledger.report"
    _description = "Stock and Ledger Differences"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    date = fields.Date(help="Empty means now.")
    currency_id = fields.Many2one(related="company_id.currency_id")
    stock_value = fields.Monetary(readonly=True)
    ledger_value = fields.Monetary(readonly=True)
    difference = fields.Monetary(readonly=True)
    interim_value = fields.Monetary(string="Interim Accounts", readonly=True)
    line_ids = fields.One2many("dnw.stock.ledger.line", "report_id", readonly=True)
    summary_ids = fields.One2many(
        "dnw.stock.ledger.summary", "report_id", readonly=True, domain=[("section", "=", "stock")])
    interim_summary_ids = fields.One2many(
        "dnw.stock.ledger.summary", "report_id", readonly=True, domain=[("section", "=", "interim")])
    calculated_on = fields.Datetime(readonly=True)

    def _compute_display_name(self):
        for report in self:
            report.display_name = _("Stock and Ledger Differences")

    # -------------------------------------------------------------------------
    # Report
    # -------------------------------------------------------------------------

    @api.model
    def action_open_report(self):
        """Menu entry: calculate for the current company and show the result."""
        report = self.create({"company_id": self.env.company.id})
        report.action_compute()
        return report._get_form_action()

    def _get_form_action(self):
        return {
            "type": "ir.actions.act_window", "name": _("Stock and Ledger Differences"),
            "res_model": self._name, "res_id": self.id, "view_mode": "form", "target": "current",
        }

    def action_open_lines(self):
        """All lines of the stock accounts, to filter, group and export them."""
        return self._get_lines_action("stock")

    def action_open_interim_lines(self):
        """All lines of the interim accounts."""
        return self._get_lines_action("interim")

    def _get_lines_action(self, section):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            f"dnw_stock_ledger_explain.action_ledger_line_{section}")
        action["domain"] = [("report_id", "=", self.id), ("section", "=", section)]
        return action

    def action_compute(self):
        """Fill the lines: every stock value without the same amount in the ledger, and the other way round."""
        self.ensure_one()
        if self.company_id not in self.env.user.company_ids:
            raise AccessError(_("You have no access to this company."))
        vals_list, stock_value, ledger_value = self._get_differences(self.company_id, self.date)
        interim_list = self._get_interim_items(self.company_id, self.date)
        vals_list += interim_list
        self._set_document_names(vals_list)
        summary = {}
        for vals in vals_list:
            vals["report_id"] = self.id
            row = summary.setdefault((vals.get("section", "stock"), vals["account_id"], vals["reason"]), {
                "report_id": self.id, "account_id": vals["account_id"], "reason": vals["reason"],
                "section": vals.get("section", "stock"),
                "line_count": 0, "stock_value": 0.0, "ledger_value": 0.0, "difference": 0.0,
            })
            row["line_count"] += 1
            for name in ("stock_value", "ledger_value", "difference"):
                row[name] += vals[name]
        self.sudo().line_ids.unlink()
        (self.sudo().summary_ids + self.sudo().interim_summary_ids).unlink()
        self.env["dnw.stock.ledger.line"].sudo().create(vals_list)
        self.env["dnw.stock.ledger.summary"].sudo().create(
            sorted(summary.values(), key=lambda row: (row["account_id"], -abs(row["difference"]))))
        self.sudo().write({
            "calculated_on": fields.Datetime.now(),
            "stock_value": stock_value,
            "ledger_value": ledger_value,
            "difference": stock_value - ledger_value,
            "interim_value": sum(vals["ledger_value"] for vals in interim_list),
        })

    # -------------------------------------------------------------------------
    # Calculation
    # -------------------------------------------------------------------------

    @api.model
    def _get_differences(self, company, date=None):
        """Match each valuation layer with its journal entry. What does not match is a line.

        :return: list of line values, total stock value, total ledger value
        """
        self = self._as_superuser(company)  # noqa: PLW0642
        Layer, Item = self.env["stock.valuation.layer"], self.env["account.move.line"]
        currency = company.sudo().currency_id
        layer_domain, item_domain = [("company_id", "=", company.id)], [
            ("company_id", "=", company.id), ("parent_state", "=", "posted")]
        layer_now, item_now = list(layer_domain), list(item_domain)
        if date:
            layer_now += [("create_date", "<=", self._get_end_of_day(date))]
            item_now += [("date", "<=", date)]

        account_of, account_ids = self._get_stock_accounts(Layer._read_group(layer_domain, ["product_id"]))
        item_domain += [("account_id", "in", list(account_ids))]
        item_now += [("account_id", "in", list(account_ids))]
        stock_value = Layer._read_group(layer_now, [], ["value:sum"])[0][0] or 0.0
        ledger_value = Item._read_group(item_now, [], ["balance:sum"])[0][0] or 0.0

        # 1. stock value and ledger value of each entry, product and account
        amounts = defaultdict(lambda: [0.0, 0.0])
        booked_on = {}
        for entry, product, account, balance in Item._read_group(
                item_now, ["move_id", "product_id", "account_id"], ["balance:sum"]):
            amounts[entry.id, product.id, account.id][1] += balance
            booked_on[entry.id, product.id] = account.id
        for entry, product, value in Layer._read_group(
                layer_now + [("account_move_id", "!=", False)], ["account_move_id", "product_id"], ["value:sum"]):
            account_id = account_of[product.id]
            if product.valuation != "real_time":
                # a category that is manual today says nothing about the account of its old entries
                account_id = booked_on.get((entry.id, product.id), account_id)
            amounts[entry.id, product.id, account_id][0] += value
        by_entry = defaultdict(dict)
        for (entry_id, product_id, account_id), (value, balance) in amounts.items():
            if not currency.is_zero(value - balance):
                by_entry[entry_id][product_id, account_id] = (value, balance)

        # 2. explain the entries that do not match
        lines = []
        for entry in self.env["account.move"].browse(by_entry):
            rows = by_entry[entry.id]
            if self._is_only_split(rows, currency):
                continue
            lines += [
                self._explain_entry(entry, product_id, account_id, value, balance, account_of, currency, date)
                for (product_id, account_id), (value, balance) in rows.items()
            ]

        # 3. stock values that never got an entry
        lines += self._explain_missing(Layer.search(
            layer_now + [("account_move_id", "=", False), ("value", "!=", 0)], order="id"), account_of, currency)

        rest = currency.round(stock_value - ledger_value - sum(line["difference"] for line in lines))
        if not currency.is_zero(rest):
            lines.append({
                "reason": "rounding", "account_id": False, "stock_value": rest, "ledger_value": 0.0,
                "difference": rest})
        return lines, stock_value, ledger_value

    def _as_superuser(self, company):
        """An accountant may not read all stock documents, so the calculation runs as superuser.

        The company is fixed here and every search filters on it.
        """
        self.env.flush_all()
        return self.sudo().with_company(company).with_context(allowed_company_ids=company.ids, active_test=False)

    def _get_end_of_day(self, date):
        """Last second of this day for the user, in UTC. Layers are stored with a time, entries with a date."""
        timezone = pytz.timezone(self.env.user.tz or "UTC")
        moment = timezone.localize(datetime.combine(date, time.max)).astimezone(pytz.utc)
        return moment.replace(tzinfo=None, microsecond=0)

    def _get_stock_accounts(self, product_groups):
        """The stock account of each product, and all stock accounts of the company."""
        categories = self.env["product.category"].search([])
        default = self._get_default_stock_account()
        account_of_category = {
            category.id: (category.property_stock_valuation_account_id or default).id for category in categories}
        account_of = {product.id: account_of_category[product.categ_id.id] for product, in product_groups}
        accounts = set(account_of.values()) | {
            category.property_stock_valuation_account_id.id for category in categories}
        return account_of, accounts - {False}

    def _get_default_stock_account(self):
        """The account for categories that have none, because their valuation is manual."""
        return self.env["product.category"].new({}).property_stock_valuation_account_id

    def _is_only_split(self, rows, currency):
        """The entry has the right total per account, only not on the same products."""
        totals = defaultdict(float)
        for (_product_id, account_id), (value, balance) in rows.items():
            totals[account_id] += value - balance
        return len(rows) > 1 and all(currency.is_zero(total) for total in totals.values())

    def _explain_entry(self, entry, product_id, account_id, value, balance, account_of, currency, date):
        """Say why the stock value and this journal entry have another amount."""
        product = self.env["product.product"].browse(product_id)
        layers = entry.stock_valuation_layer_ids.filtered(lambda layer: layer.product_id == product)
        note = False
        if not layers:
            reason, note = self._get_reason_without_stock(entry)
        elif entry.state != "posted":
            reason, note = "not_posted", entry.state == "cancel" and _("The entry is cancelled")
        elif date and entry.date > date and currency.is_zero(balance):
            reason, note = "other_date", _("Entry date %s", fields.Date.to_string(entry.date))
        elif currency.is_zero(value) and account_of[product_id] != account_id:
            reason = "other_account"
            note = self.env["account.account"].browse(account_of[product_id]).display_name
        elif date and currency.is_zero(value) and entry.date <= date:
            reason, note = "other_date", _("The stock moved after this date")
        else:
            other = entry.line_ids.filtered(
                lambda item: item.product_id == product and item.account_id.id != account_id
                and not currency.is_zero(item.balance) and (item.balance > 0) == (value > 0))
            reason = "other_account" if currency.is_zero(balance) and other else "other_amount"
            note = reason == "other_account" and other[0].account_id.display_name
        document = self._get_layer_document(layers[:1]) if layers else entry
        return {
            "reason": reason, "note": note, "account_id": account_id, "product_id": product_id,
            "move_id": entry.id, "date": entry.date, "res_model": document._name, "res_id": document.id,
            "quantity": sum(layers.mapped("quantity")), "stock_value": value, "ledger_value": balance,
            "difference": currency.round(value - balance),
        }

    def _get_reason_without_stock(self, entry):
        """The entry is on the stock account, but no stock value belongs to it."""
        if entry.reversed_entry_id.stock_valuation_layer_ids:
            return "reversed", _("Reversal of %s", entry.reversed_entry_id.name)
        if entry.is_invoice(include_receipts=True):
            return "bill", False
        if self.env["account.partial.reconcile"].search_count([("exchange_move_id", "=", entry.id)], limit=1):
            return "exchange", False
        return "by_hand", False

    def _explain_missing(self, layers, account_of, currency):
        """One line per layer without entry, or one per product when the valuation is manual."""
        lines = []
        by_product = defaultdict(self.env["stock.valuation.layer"].browse)
        for layer in layers:
            by_product[layer.product_id] += layer
        for product, product_layers in by_product.items():
            # Switching a category to automated empties the old stock value without an entry and
            # books it again with one. Everything before that point adds up to zero.
            total, start = 0.0, 0
            for position, layer in enumerate(product_layers, 1):
                total += layer.value
                if currency.is_zero(total):
                    start = position
            open_layers = product_layers[start:]
            if not open_layers:
                continue
            values = {"account_id": account_of[product.id], "product_id": product.id, "ledger_value": 0.0}
            if product.valuation != "real_time":
                total = sum(open_layers.mapped("value"))
                lines.append({
                    **values, "reason": "not_automated", "quantity": sum(open_layers.mapped("quantity")),
                    "res_model": "product.product", "res_id": product.id, "stock_value": total,
                    "difference": currency.round(total)})
                continue
            for layer in open_layers:
                document = self._get_layer_document(layer)
                lines.append({
                    **values, "reason": "no_entry", "quantity": layer.quantity,
                    "date": fields.Datetime.context_timestamp(self, layer.create_date).date(),
                    "note": not layer.stock_move_id and layer.description,
                    "res_model": document._name, "res_id": document.id, "stock_value": layer.value,
                    "difference": currency.round(layer.value)})
        return lines

    def _get_layer_document(self, layer):
        """The document a user knows: landed cost, bill, transfer, manufacturing order or the layer itself."""
        move = layer.stock_move_id
        production = "production_id" in move._fields and (move.production_id or move.raw_material_production_id)
        landed_cost = "stock_landed_cost_id" in layer._fields and layer.stock_landed_cost_id
        return (landed_cost or layer.account_move_line_id.move_id or move.picking_id or production
                or move or layer)

    # -------------------------------------------------------------------------
    # Interim accounts
    # -------------------------------------------------------------------------

    @api.model
    def _get_interim_items(self, company, date=None):
        """What is open on the stock input and output accounts, per document and product.

        :return: list of line values. Their ledger values add up to the balance of the accounts.
        """
        self = self._as_superuser(company)  # noqa: PLW0642
        if not company.sudo().anglo_saxon_accounting:
            # bills and invoices do not use the interim accounts then
            return []
        currency = company.sudo().currency_id
        categories = self.env["product.category"].search([])
        inputs = categories.property_stock_account_input_categ_id
        accounts = (inputs | categories.property_stock_account_output_categ_id
                    ) - categories.property_stock_valuation_account_id
        domain = [
            ("company_id", "=", company.id), ("parent_state", "=", "posted"), ("account_id", "in", accounts.ids)]
        # lines that are fully reconciled with each other add up to zero
        if date:
            domain += [("date", "<=", date), "|", ("full_reconcile_id", "=", False),
                       ("full_reconcile_id.reconciled_line_ids", "any", [("date", ">", date)])]
        else:
            domain += [("full_reconcile_id", "=", False)]
        groups = defaultdict(self.env["account.move.line"].browse)
        for item in self.env["account.move.line"].search(domain, order="date, id"):
            groups[self._get_interim_document(item, item.account_id in inputs), item.product_id, item.account_id] += item
        lines = []
        for (document, product, account), items in groups.items():
            balance = currency.round(sum(items.mapped("balance")))
            if currency.is_zero(balance):
                continue
            entry = items.move_id if len(items.move_id) == 1 else self.env["account.move"]
            lines.append({
                "section": "interim", "account_id": account.id, "product_id": product.id, "date": items[0].date,
                "res_model": document._name, "res_id": document.id, "move_id": entry.id,
                "stock_value": 0.0, "ledger_value": balance, "difference": 0.0,
                **self._get_interim_reason(document, product, items, date),
            })
        return lines

    def _get_interim_document(self, item, is_input):
        """The document that joins the stock move and the bill or invoice of this journal item."""
        entry = item.move_id
        layers = entry.stock_valuation_layer_ids
        if "stock_landed_cost_id" in layers._fields and layers.stock_landed_cost_id:
            return layers.stock_landed_cost_id[0]
        if "landed_costs_ids" in entry._fields and item.is_landed_costs_line and entry.landed_costs_ids:
            return entry.landed_costs_ids[0]
        move = entry.stock_move_id
        if move:
            session = "pos_session_id" in move.picking_id._fields and move.picking_id.pos_session_id
            production = "production_id" in move._fields and (move.production_id or move.raw_material_production_id)
            orders = [move.purchase_line_id.order_id, move.sale_line_id.order_id]
            if not is_input:
                orders.reverse()
            return orders[0] or orders[1] or session or production or move.picking_id or move
        order = item.purchase_line_id.order_id or item.cogs_origin_id.sale_line_ids.order_id[:1]
        if order:
            return order
        if "pos.session" in self.env:
            session = entry.pos_order_ids.session_id[:1] or self.env["pos.session"].search(
                [("move_id", "=", entry.id)], limit=1)
            if session:
                return session
        return entry

    def _get_interim_reason(self, document, product, items, date):
        """Name what is missing. For orders compare the open goods with the open bills or invoices."""
        reasons = {
            "stock.landed.cost": "landed_cost", "mrp.production": "production", "pos.session": "pos",
            "stock.picking": "transfer", "stock.move": "stock_change", "account.move": "by_hand",
        }
        quantities = self._get_interim_quantities(items, product)
        if document._name not in ("purchase.order", "sale.order"):
            reason = reasons.get(document._name, "by_hand")
            if reason == "by_hand" and document.is_invoice(include_receipts=True):
                reason = "bill"
            return {"reason": reason, "quantity": quantities["moved"] - quantities["returned"], "note": False}
        purchase = document._name == "purchase.order"
        open_quantity = (quantities["moved"] - quantities["returned"]) - (quantities["booked"] - quantities["credited"])
        compared = float_compare(open_quantity, 0, precision_rounding=product.uom_id.rounding or 0.01)
        if not compared:
            reason = "price_difference"
        elif compared > 0:
            reason = "received_not_billed" if purchase else "delivered_not_invoiced"
            if quantities["credited"] >= open_quantity:
                reason = "credit_no_return"
        else:
            reason = "billed_not_received" if purchase else "invoiced_not_delivered"
            if quantities["returned"] >= -open_quantity:
                reason = "return_no_credit"
        note = False
        invoices = document.order_line.filtered(lambda line: line.product_id == product).invoice_lines.move_id
        if compared and any(invoice.state == "draft" for invoice in invoices):
            note = _("A draft bill exists") if purchase else _("A draft invoice exists")
        return {"reason": reason, "quantity": open_quantity, "note": note}

    def _get_interim_quantities(self, items, product):
        """Goods and billed quantities behind these journal items, in the unit of the product."""
        result = dict.fromkeys(("moved", "returned", "booked", "credited"), 0.0)
        for entry in items.move_id:
            if entry.stock_move_id:
                # corrections of a price have a quantity of zero
                layers = entry.stock_valuation_layer_ids.filtered(lambda layer: not layer.stock_valuation_layer_id)
                back = entry.stock_move_id.purchase_line_id and entry.stock_move_id._is_out() or (
                    entry.stock_move_id.sale_line_id and entry.stock_move_id._is_in())
                result["returned" if back else "moved"] += abs(sum(layers.mapped("quantity")))
                continue
            for item in items.filtered(lambda line: line.move_id == entry and line.product_uom_id):  # noqa: B023
                quantity = item.product_uom_id._compute_quantity(item.quantity, product.uom_id, round=False)
                result["credited" if entry.move_type in ("in_refund", "out_refund") else "booked"] += quantity
        return result

    def _set_document_names(self, lines):
        """Write the name of each document on its line. Accountants may not read all of them."""
        self = self.sudo()  # noqa: PLW0642
        ids_by_model = defaultdict(set)
        for line in lines:
            if line.get("res_id"):
                ids_by_model[line["res_model"]].add(line["res_id"])
        names = {}
        for model, ids in ids_by_model.items():
            field = {"stock.move": "reference", "stock.valuation.layer": "description"}.get(model, "display_name")
            names.update({(model, record.id): record[field] for record in self.env[model].browse(ids)})
        for line in lines:
            line["document"] = names.get((line.get("res_model"), line.get("res_id")))


class StockLedgerLine(models.TransientModel):
    _name = "dnw.stock.ledger.line"
    _description = "Stock and Ledger Difference"
    _order = "account_id, reason, date, id"

    report_id = fields.Many2one("dnw.stock.ledger.report", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="report_id.company_id", store=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    account_id = fields.Many2one("account.account")
    reason = fields.Selection(REASONS)
    section = fields.Selection(SECTIONS, default="stock")
    product_id = fields.Many2one("product.product")
    res_model = fields.Char()
    res_id = fields.Many2oneReference(model_field="res_model")
    document = fields.Char()
    move_id = fields.Many2one("account.move", string="Journal Entry")
    date = fields.Date()
    quantity = fields.Float(digits="Product Unit of Measure", group_operator=None)
    stock_value = fields.Monetary()
    ledger_value = fields.Monetary()
    difference = fields.Monetary()
    note = fields.Char()

    def action_open_document(self):
        """Open the document, with the rights of the user."""
        self.ensure_one()
        if not self.res_model or not self.res_id:
            return False
        return {
            "type": "ir.actions.act_window", "res_model": self.res_model, "res_id": self.res_id,
            "view_mode": "form", "target": "current",
        }


class StockLedgerSummary(models.TransientModel):
    _name = "dnw.stock.ledger.summary"
    _description = "Stock and Ledger Differences per Reason"
    _order = "id"

    report_id = fields.Many2one("dnw.stock.ledger.report", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="report_id.company_id", store=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    account_id = fields.Many2one("account.account")
    reason = fields.Selection(REASONS)
    section = fields.Selection(SECTIONS, default="stock")
    hint = fields.Char(compute="_compute_hint", string="What to do")
    line_count = fields.Integer(string="Lines")
    stock_value = fields.Monetary()
    ledger_value = fields.Monetary()
    difference = fields.Monetary()

    @api.depends("reason")
    def _compute_hint(self):
        hints = {
            "no_entry": _("Stock changed, but nothing was booked. Book it by hand."),
            "not_posted": _("Post the entry."),
            "other_date": _("Stock and entry have dates on two sides of your date."),
            "other_account": _("The category had another account. Move the balance."),
            "other_amount": _("Somebody changed the entry. Correct it."),
            "reversed": _("The stock did not go back. Book the entry again."),
            "not_automated": _("Odoo does not book these products. Book them by hand."),
            "bill": _("Move the amount to the stock input or output account."),
            "exchange": _("Move the amount to the exchange account."),
            "by_hand": _("Check the entry. It has no stock value."),
            "rounding": _("Nothing to do."),
            "received_not_billed": _("Enter the vendor bill, or post the draft."),
            "billed_not_received": _("Receive the goods, or ask for a credit note."),
            "delivered_not_invoiced": _("Create the customer invoice."),
            "invoiced_not_delivered": _("Deliver the goods, or credit the invoice."),
            "credit_no_return": _("Return the goods, or write the amount off."),
            "return_no_credit": _("Create the credit note."),
            "price_difference": _("Quantities agree. Reconcile and write the rest off."),
            "landed_cost": _("Link the vendor bill to the landed cost."),
            "production": _("Set a production account on the category."),
            "pos": _("Close the session. If it is closed, compare its entry."),
            "transfer": _("Goods moved without an order. Write the amount off."),
            "stock_change": _("Set an account on the inventory loss location."),
        }
        interim_hints = {
            "by_hand": _("Check the entry. It has no stock document."),
            "bill": _("Bill or invoice without an order. Check the goods."),
        }
        for row in self:
            row.hint = row.section == "interim" and interim_hints.get(row.reason) or hints.get(row.reason)

    def action_open_lines(self):
        """The lines behind this amount."""
        self.ensure_one()
        action = self.report_id._get_lines_action(self.section)
        action["domain"] += [("account_id", "=", self.account_id.id), ("reason", "=", self.reason)]
        action["context"] = {}
        action["name"] = dict(self._fields["reason"]._description_selection(self.env))[self.reason]
        return action
