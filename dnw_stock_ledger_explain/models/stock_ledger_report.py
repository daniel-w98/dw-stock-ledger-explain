from collections import defaultdict, deque
from datetime import datetime, time

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

REASONS = [
    ("received_not_billed", "Received, not billed"),
    ("billed_not_received", "Billed, not received"),
    ("delivered_not_invoiced", "Delivered, not invoiced"),
    ("invoiced_not_delivered", "Invoiced, not delivered"),
    ("credit_no_return", "Credit note without a return"),
    ("return_no_credit", "Return without a credit note"),
    ("price_difference", "Price difference"),
    ("cost_difference", "Invoice booked another cost"),
    ("no_cost", "Invoice booked no cost"),
    ("other_account", "Booked on another account"),
    ("cost_after", "Cost changed after delivery"),
    ("below_zero", "Stock was below zero"),
    ("cost_manual", "Cost changed by hand"),
    ("production", "Production"),
    ("unbuild", "Unbuild"),
    ("wip", "Work in progress entry"),
    ("pos_open", "Point of Sale session is open"),
    ("pos_difference", "Point of Sale session"),
    ("transfer", "Transfer without an order"),
    ("stock_change", "Stock count or scrap"),
    ("bill_no_order", "Vendor bill without an order"),
    ("invoice_no_order", "Customer invoice without an order"),
    ("tax", "Tax booked on the stock account"),
    ("periodic", "Booked at closing only"),
    ("not_tracked", "Product archived or no longer tracked"),
    ("by_hand", "Journal entry by hand"),
    ("lot_cost", "Cost change of lots"),
    ("accrual", "Accrual entry"),
    ("closing", "Older or changed closing entry"),
    ("rounding", "Rounding"),
    ("unexplained", "Not explained"),
]

# Items that a later bill, invoice, return or posting can still change. They stay visible after a
# closing has booked them. All other items are finished then.
CAN_BE_SOLVED = {
    "received_not_billed", "billed_not_received", "delivered_not_invoiced", "invoiced_not_delivered",
    "credit_no_return", "return_no_credit", "pos_open", "wip", "accrual",
}


class StockLedgerReport(models.TransientModel):
    _name = "dnw.stock.ledger.report"
    _description = "Stock and Ledger Differences"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    date = fields.Date(help="Empty means now.")
    currency_id = fields.Many2one(related="company_id.currency_id")
    stock_value = fields.Monetary(readonly=True)
    ledger_value = fields.Monetary(readonly=True)
    difference = fields.Monetary(readonly=True)
    closing_move_id = fields.Many2one("account.move", string="Last Closing", readonly=True)
    line_ids = fields.One2many("dnw.stock.ledger.line", "report_id", readonly=True)
    summary_ids = fields.One2many("dnw.stock.ledger.summary", "report_id", readonly=True)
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
        """All lines, to filter, group and export them."""
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("dnw_stock_ledger_explain.action_ledger_line")
        action["domain"] = [("report_id", "=", self.id)]
        return action

    def action_compute(self):
        """Fill the lines: what was open at the last closing, what is open now."""
        self.ensure_one()
        if self.company_id not in self.env.user.company_ids:
            raise AccessError(_("You have no access to this company."))
        items, info = self._get_items(self.company_id, self.date)
        snapshot = self._get_snapshot(self.company_id, self.date)
        currency = self.company_id.currency_id
        rows = {}
        for key, item in items.items():
            for account_id, amount in item["amounts"].items():
                rows[(*key, account_id)] = {
                    "reason": item["reason"], "quantity": item["quantity"], "note": item["note"],
                    "amount": amount, "amount_closing": 0.0,
                }
        booked = defaultdict(float)
        for line in snapshot.line_ids:
            key = (line.kind, line.product_id, line.res_model or False, line.res_id, line.account_id.id)
            row = rows.setdefault(key, {
                "reason": line.reason, "quantity": 0.0, "note": False, "amount": 0.0, "amount_closing": 0.0,
            })
            row["amount_closing"] += line.amount
            booked[line.account_id.id] += line.amount
        # closing entries that no copy explains: reversed, edited, or older than the module
        for account_id in booked.keys() | info["closings"].keys():
            rest = info["closings"].get(account_id, 0.0) - booked.get(account_id, 0.0)
            if not currency.is_zero(rest):
                rows["closing", False, False, 0, account_id] = {
                    "reason": "closing", "quantity": 0.0, "note": False, "amount": 0.0, "amount_closing": rest,
                }
        Product = self.env["product.product"]
        existing = set(Product.sudo().with_context(active_test=False).search(
            [("id", "in", list({key[1] for key in rows if key[1]}))]).ids)
        vals_list = []
        for (_kind, product_id, res_model, res_id, account_id), row in rows.items():
            difference = currency.round(row["amount"] - row["amount_closing"])
            if currency.is_zero(row["amount"]) and currency.is_zero(row["amount_closing"]):
                continue
            if currency.is_zero(row["amount_closing"]):
                state = "new"
            elif currency.is_zero(row["amount"]):
                state = "solved"
            else:
                state = "booked" if currency.is_zero(difference) else "changed"
            if state == "booked" and row["reason"] not in CAN_BE_SOLVED:
                continue
            vals_list.append({
                "report_id": self.id, "account_id": account_id, "state": state, "reason": row["reason"],
                "product_id": product_id if product_id in existing else False,
                "res_model": res_model, "res_id": res_id, "quantity": row["quantity"], "note": row["note"],
                "amount": row["amount"], "amount_closing": row["amount_closing"], "difference": difference,
            })
        self._set_document_names(vals_list)
        summary = {}
        for vals in vals_list:
            row = summary.setdefault((vals["account_id"], vals["reason"]), {
                "report_id": self.id, "account_id": vals["account_id"], "reason": vals["reason"],
                "line_count": 0, "amount_closing": 0.0, "amount": 0.0, "difference": 0.0,
            })
            row["line_count"] += 1
            for name in ("amount_closing", "amount", "difference"):
                row[name] += vals[name]
        self.sudo().line_ids.unlink()
        self.sudo().summary_ids.unlink()
        self.env["dnw.stock.ledger.line"].sudo().create(vals_list)
        self.env["dnw.stock.ledger.summary"].sudo().create(
            sorted(summary.values(), key=lambda row: (row["account_id"], -abs(row["difference"]))))
        self.sudo().write({
            "calculated_on": fields.Datetime.now(),
            "stock_value": sum(info["stock"].values()),
            "ledger_value": sum(info["ledger"].values()),
            "difference": sum(info["stock"].values()) - sum(info["ledger"].values()),
            "closing_move_id": snapshot.closing_move_id.id,
        })

    def _set_document_names(self, vals_list):
        """Write the name of each document on its line. Accountants may not read all of them."""
        ids_by_model = defaultdict(set)
        for vals in vals_list:
            if vals["res_model"] and vals["res_id"]:
                ids_by_model[vals["res_model"]].add(vals["res_id"])
        names = {}
        for model, ids in ids_by_model.items():
            if model in self.env:
                records = self.env[model].sudo().with_context(active_test=False).browse(ids).exists()
                field = "reference" if model == "stock.move" else "display_name"
                names.update({(model, record.id): record[field] for record in records})
        for vals in vals_list:
            vals["document"] = names.get((vals["res_model"], vals["res_id"]))

    @api.model
    def _get_snapshot(self, company, date=None):
        """The copy of the last closing that is still in the ledger at this date."""
        def counts(entry):
            """Posted at this date, and not taken back by a reversal that counts itself."""
            return (entry.state == "posted" and (not date or entry.date <= date)
                    and not any(counts(reversal) for reversal in entry.reversal_move_ids))

        snapshots = self.env["dnw.stock.ledger.snapshot"].sudo().search([("company_id", "=", company.id)])
        return next((snapshot for snapshot in snapshots if counts(snapshot.closing_move_id)), snapshots.browse())

    # -------------------------------------------------------------------------
    # Calculation
    # -------------------------------------------------------------------------

    @api.model
    def _get_items(self, company, date=None):
        """Split stock value minus ledger into open items. Closing entries are kept apart.

        :return: items {(kind, product id, model, record id): {amounts per account, reason, quantity, note}}
                 and info {stock, ledger, closings}: amounts per account
        """
        date = fields.Date.to_date(date)
        self.env.flush_all()
        # An accountant may not read all stock documents, so this runs as superuser. The company is
        # fixed here and every search below filters on it.
        self = self.sudo().with_company(company).with_context(allowed_company_ids=company.ids, active_test=True)  # noqa: PLW0642
        company = company.sudo().with_env(self.env)
        currency = company.currency_id
        accounts_by_product = company._get_accounts_by_product()
        account_of = {product.id: accounts["valuation"].id for product, accounts in accounts_by_product.items()}
        account_ids = {account_id for account_id in account_of.values() if account_id}
        products = self.env["product.product"].browse(account_of)
        real_time = {product.id for product in products if product.valuation == "real_time"}
        value_of = {product.id: product.with_context(to_date=date).total_value for product in products}

        amounts = defaultdict(lambda: defaultdict(float))
        stock, ledger, closings = defaultdict(float), defaultdict(float), defaultdict(float)
        for product_id, value in value_of.items():
            stock[account_of[product_id]] += value
            if product_id not in real_time:
                amounts["periodic", product_id, "product.product", product_id][account_of[product_id]] += value

        moves = self._get_moves(company, products.browse(real_time), date)
        quantities = self._get_quantities(moves)
        move_keys = {move.id: self._get_move_key(move) for move in moves}
        moves_by_product = defaultdict(list)
        for move in moves:
            moves_by_product[move.product_id.id].append(move)
            if move.is_dropship:
                continue
            amounts[move_keys[move.id]][account_of[move.product_id.id]] += move.value

        self._split_cost_changes(company, products.browse(real_time), moves_by_product, quantities, value_of,
                                 account_of, move_keys, amounts, date)
        self._add_ledger(company, account_ids, account_of, real_time, move_keys, amounts, ledger, closings, date)

        items = {}
        for key, by_account in amounts.items():
            by_account = {account_id: currency.round(amount) for account_id, amount in by_account.items()
                          if not currency.is_zero(amount)}
            if by_account:
                items[key] = {"amounts": by_account, "reason": key[0], "quantity": 0.0, "note": False}
        self._set_reasons(items, moves, quantities, move_keys, account_ids, date)
        # each item is rounded, so a cent can be missing in the total of an account
        rounding = {}
        for account_id in account_ids:
            total = stock[account_id] - ledger[account_id] + closings[account_id]
            rest = total - sum(item["amounts"].get(account_id, 0.0) for item in items.values())
            if not currency.is_zero(rest):
                rounding[account_id] = currency.round(rest)
        if rounding:
            items["rounding", False, False, 0] = {
                "amounts": rounding, "reason": "rounding", "quantity": 0.0, "note": False}
        return items, {"stock": stock, "ledger": ledger, "closings": closings}

    @api.model
    def _get_moves(self, company, products, date=None):
        """All finished moves that change the value of these products, oldest first."""
        domain = Domain([
            ("company_id", "=", company.id), ("state", "=", "done"), ("product_id", "in", products.ids),
            "|", "|", ("is_in", "=", True), ("is_out", "=", True), ("is_dropship", "=", True),
        ])
        if date:
            domain &= Domain("date", "<=", datetime.combine(date, time.max))
        return self.env["stock.move"].search_fetch(domain, [
            "product_id", "date", "value", "quantity", "uom_id", "is_in", "is_out", "is_dropship",
            "purchase_line_id", "sale_line_id", "picking_id",
        ], order="date, id")

    @api.model
    def _get_quantities(self, moves):
        """Quantity of each move in the product's unit, without goods that belong to somebody else."""
        quantities = {
            move.id: move.quantity if move.uom_id == move.product_id.uom_id
            else move.uom_id._compute_quantity(move.quantity, move.product_id.uom_id, round=False)
            for move in moves
        }
        owned = self.env["stock.move.line"]._read_group(
            [("move_id", "in", moves.ids), ("owner_id", "!=", False)], ["move_id"])
        for (move,) in owned:
            quantities[move.id] = move._get_valued_qty()
        return quantities

    @api.model
    def _get_move_key(self, move):
        """The document a stock move belongs to."""
        product_id = move.product_id.id
        if move.is_scrap:
            return ("stock_change", product_id, "stock.move", move.id)
        if move.purchase_line_id:
            line = move.purchase_line_id
            return ("purchase", line.product_id.id, "purchase.order", line.order_id.id)
        if move.sale_line_id:
            line = move.sale_line_id
            return ("sale", line.product_id.id, "sale.order", line.order_id.id)
        if move.picking_id and "pos_session_id" in move.picking_id._fields and move.picking_id.pos_session_id:
            return ("pos", False, "pos.session", move.picking_id.pos_session_id.id)
        if "production_id" in move._fields:
            production = move.production_id or move.raw_material_production_id
            if production:
                # subcontracted goods belong to the purchase order that ordered them
                line = production.move_finished_ids.move_dest_ids.purchase_line_id[:1]
                if line:
                    return ("purchase", line.product_id.id, "purchase.order", line.order_id.id)
                return ("production", production.product_id.id, "mrp.production", production.id)
            unbuild = move.unbuild_id or move.consume_unbuild_id
            if unbuild:
                return ("unbuild", unbuild.product_id.id, "mrp.unbuild", unbuild.id)
        if "repair_id" in move._fields and move.repair_id:
            return ("transfer", product_id, "repair.order", move.repair_id.id)
        if move.picking_id:
            return ("transfer", product_id, "stock.picking", move.picking_id.id)
        return ("stock_change", product_id, "stock.move", move.id)

    # -------------------------------------------------------------------------
    # Cost changes
    # -------------------------------------------------------------------------

    @api.model
    def _split_cost_changes(self, company, products, moves_by_product, quantities, value_of, account_of,
                            move_keys, amounts, date=None):
        """Odoo values the stock with today's costs, but the goods that left keep their old cost.

        The gap has no document in Odoo. Replay the history of each product that has a gap, and give
        every part of it to the document or cost change that caused it.
        """
        currency = company.currency_id
        gaps = {}
        for product in products:
            value = sum(
                move.value
                for move in moves_by_product[product.id] if not move.is_dropship
            )
            gap = value_of[product.id] - value
            if not currency.is_zero(gap):
                gaps[product.id] = gap
        if not gaps:
            return
        domain = Domain([
            ("company_id", "=", company.id), ("product_id", "in", list(gaps)),
            ("move_id", "=", False), ("lot_id", "=", False),
        ])
        if date:
            domain &= Domain("date", "<=", datetime.combine(date, time.max))
        changes = defaultdict(list)
        for change in self.env["product.value"].search(domain, order="date, id"):
            changes[change.product_id.id].append(change)

        for product in products.browse(gaps):
            account_id = account_of[product.id]
            if product.lot_valuated:
                amounts["lot_cost", product.id, "product.product", product.id][account_id] += gaps[product.id]
                continue
            replay = {
                "standard": self._replay_standard, "average": self._replay_average, "fifo": self._replay_fifo,
            }[product.cost_method]
            explained = 0.0
            history = moves_by_product[product.id]
            for kind, move, amount in replay(product, history, quantities, changes[product.id]):
                explained += amount
                if kind == "own":
                    key = move_keys[move.id]
                elif move:
                    key = (kind, product.id, *move_keys[move.id][2:])
                else:
                    key = (kind, product.id, "product.product", product.id)
                amounts[key][account_id] += amount
            rest = gaps[product.id] - explained
            # every move and every cost is rounded, so small rests are normal
            limit = currency.rounding * (len(history) + 1) + 0.005 * abs(product.qty_available)
            if not currency.is_zero(rest):
                kind = "rounding" if abs(rest) <= limit else "unexplained"
                amounts[kind, product.id, "product.product", product.id][account_id] += rest

    @api.model
    def _replay_standard(self, product, moves, quantities, changes):
        """Standard cost: goods count at the cost of the day, whatever the document says."""
        changes = deque(changes)
        cost, quantity = None, 0.0

        def pass_changes(until=None):
            nonlocal cost
            while changes and (until is None or changes[0].date <= until):
                new_cost = changes.popleft().value
                if cost is not None and quantity:
                    yield "cost_manual", None, quantity * (new_cost - cost)
                cost = new_cost

        for move in moves:
            yield from pass_changes(move.date)
            if move.is_dropship:
                continue
            if cost is None:
                cost = changes[0].value if changes else product.standard_price
            signed = quantities[move.id] if move.is_in else -quantities[move.id]
            quantity += signed
            yield "own", move, signed * cost - move.value
        yield from pass_changes()

    @api.model
    def _replay_average(self, product, moves, quantities, changes):
        """Average cost: calculate again with today's receipt values, like Odoo does."""
        changes = deque(changes)
        quantity = value = cost = 0.0

        def pass_changes(until=None):
            nonlocal cost, value
            while changes and (until is None or changes[0].date <= until):
                cost = changes.popleft().value
                if quantity:
                    yield "cost_manual", None, quantity * cost - value
                value = quantity * cost

        for move in moves:
            yield from pass_changes(move.date)
            move_quantity = quantities[move.id]
            if move.is_in or move.is_dropship:
                before = quantity
                quantity += move_quantity
                if before > 0:
                    value += move.value
                    cost = value / quantity
                else:
                    cost = move.value / move_quantity if move_quantity else cost
                    if before:
                        yield "below_zero", move, quantity * cost - (value + move.value)
                    value = quantity * cost
            if move.is_out or move.is_dropship:
                quantity -= move_quantity
                value -= move_quantity * cost
                # for goods that never entered the stock there is no stored cost to compare with
                yield "cost_after", move, (-move.value if move.is_out else move.value) - move_quantity * cost
        yield from pass_changes()

    @api.model
    def _replay_fifo(self, product, moves, quantities, _changes):
        """First in, first out: use up the oldest receipts at today's receipt values."""
        layers, shorts = deque(), deque()
        unit = product.uom_id
        for move in moves:
            if move.is_dropship:
                continue
            quantity = quantities[move.id]
            if not quantity:
                continue
            # goods that leave have a negative value
            price = (move.value if move.is_in else -move.value) / quantity
            if move.is_in:
                while shorts and unit.compare(quantity, 0) > 0:
                    short_move, short_quantity, short_price = shorts.popleft()
                    used = min(short_quantity, quantity)
                    yield "below_zero", short_move, used * (short_price - price)
                    quantity -= used
                    if unit.compare(short_quantity, used) > 0:
                        shorts.appendleft((short_move, short_quantity - used, short_price))
                if unit.compare(quantity, 0) > 0:
                    layers.append((quantity, price))
                continue
            taken = 0.0
            used_total = 0.0
            while layers and unit.compare(quantity, 0) > 0:
                layer_quantity, layer_price = layers.popleft()
                used = min(layer_quantity, quantity)
                taken += used * layer_price
                used_total += used
                quantity -= used
                if unit.compare(layer_quantity, used) > 0:
                    layers.appendleft((layer_quantity - used, layer_price))
            if used_total:
                yield "cost_after", move, used_total * price - taken
            if unit.compare(quantity, 0) > 0:
                shorts.append((move, quantity, price))
        # goods that are still missing count at today's cost
        for short_move, short_quantity, short_price in shorts:
            yield "below_zero", short_move, short_quantity * (short_price - product.standard_price)

    # -------------------------------------------------------------------------
    # Ledger
    # -------------------------------------------------------------------------

    @api.model
    def _get_closing_ids(self, company):
        """Odoo marks its closing entries."""
        return set(self.env["account.move"].search(
            [("company_id", "=", company.id), ("inventory_closing", "=", True)]).ids)

    @api.model
    def _get_accrual_ids(self, entries):
        """Entries that Odoo made for open orders. It books all orders of a kind in one sum."""
        origins = entries
        while entries := entries.reversed_entry_id - origins:
            origins |= entries
        return {
            move_id for model in ("purchase.order.line", "sale.order.line")
            for move_id in self.env[model].search([("accrual_move_ids", "in", origins.ids)]).accrual_move_ids.ids
        }

    @api.model
    def _add_ledger(self, company, account_ids, account_of, real_time, move_keys, amounts, ledger, closings, date=None):
        """Take every line of the stock accounts off the document it belongs to."""
        domain = Domain([
            ("company_id", "=", company.id), ("account_id", "in", list(account_ids)),
            ("parent_state", "=", "posted"),
        ])
        if date:
            domain &= Domain("date", "<=", date)
        lines = self.env["account.move.line"].search_fetch(domain, [
            "move_id", "account_id", "balance", "product_id", "purchase_line_id", "cogs_origin_id",
            "display_type", "tax_line_id",
        ])
        entries = lines.move_id
        closing_ids = self._get_closing_ids(company)
        accrual_ids = self._get_accrual_ids(entries)
        # one entry can hold several stock moves, and one bill several lines of a product
        stock_moves = defaultdict(list)
        for move in self.env["stock.move"].search_fetch(
                [("company_id", "=", company.id), ("account_move_id", "in", entries.ids)],
                ["account_move_id", "product_id", "value"], order="id"):
            stock_moves[move.account_move_id.id, move.product_id.id].append(move)
        bill_lines = {}
        landed = {}
        if "stock.landed.cost" in self.env:
            landed = {
                cost.account_move_id.id: cost for cost in self.env["stock.landed.cost"].search(
                    [("company_id", "=", company.id), ("account_move_id", "in", entries.ids)])
            }
        late_costs = defaultdict(float)
        landed_done = set()
        for line in lines:
            entry, account_id, balance = line.move_id, line.account_id.id, line.balance
            ledger[account_id] += balance
            origin = entry
            while origin.id not in closing_ids and origin.id not in accrual_ids and origin.reversed_entry_id:
                origin = origin.reversed_entry_id
            if origin.id in closing_ids:
                closings[account_id] += balance
                continue
            if origin.id in accrual_ids:
                # the reversal has the same key, so both together leave nothing
                amounts["accrual", False, "account.move", origin.id][account_id] -= balance
                continue
            product_id = line.product_id.id
            if product_id and product_id in account_of and product_id not in real_time:
                key = ("periodic", product_id, "product.product", product_id)
            elif entry.id in landed:
                costs = landed[entry.id].valuation_adjustment_lines.filtered(
                    lambda cost: cost.product_id == line.product_id)
                total = sum(costs.mapped("additional_landed_cost"))
                if total:
                    # the entry has a line per cost and move: count the costs once
                    if (entry.id, product_id) not in landed_done:
                        landed_done.add((entry.id, product_id))
                        for cost in costs:
                            key = move_keys.get(cost.move_id.id) or self._get_move_key(cost.move_id)
                            amounts[key][account_id] -= cost.additional_landed_cost
                        late_costs[product_id, account_id] += total
                    # Odoo books the part of goods that already left as an expense at once
                    late_costs[product_id, account_id] -= balance
                    continue
                key = ("by_hand", False, "account.move", entry.id)
            else:
                key = self._get_line_key(line, stock_moves, bill_lines, move_keys)
                if product_id and product_id not in account_of and key not in amounts:
                    key = ("not_tracked", product_id, "product.product", product_id)
            amounts[key][account_id] -= balance
        self._spread_late_costs(late_costs, amounts)

    @api.model
    def _spread_late_costs(self, late_costs, amounts):
        """A landed cost that came after a delivery is already booked: take it off the cost changes."""
        for (product_id, account_id), booked in late_costs.items():
            if self.env.company.currency_id.is_zero(booked):
                continue
            keys = [key for key in amounts if key[0] == "cost_after" and key[1] == product_id]
            total = sum(amounts[key][account_id] for key in keys)
            if total:
                for key in keys:
                    amounts[key][account_id] += booked * amounts[key][account_id] / total
            else:
                amounts["cost_after", product_id, "product.product", product_id][account_id] += booked

    @api.model
    def _take_match(self, candidates, is_match):
        """Take the matching candidate out of the list, so that the next line gets another one."""
        index = next((index for index, candidate in enumerate(candidates) if is_match(candidate)), 0)
        return candidates.pop(index) if len(candidates) > 1 else candidates[0]

    @api.model
    def _get_line_key(self, line, stock_moves, bill_lines, move_keys):
        """The document a journal item belongs to."""
        entry = line.move_id
        product_id = line.product_id.id
        purchase_line = line.purchase_line_id
        if not purchase_line and line.display_type == "cogs" and entry.is_purchase_document(include_receipts=True):
            # Odoo's price difference line has no link to the bill line, but it is made in the same order
            candidates = bill_lines.setdefault((entry.id, product_id), [
                bill_line for bill_line in entry.invoice_line_ids if bill_line.product_id == line.product_id])
            if candidates:
                bill_line = self._take_match(
                    candidates, lambda bill_line: bill_line.quantity == line.quantity)
                purchase_line = bill_line.purchase_line_id
        if purchase_line:
            return ("purchase", purchase_line.product_id.id, "purchase.order", purchase_line.order_id.id)
        sale_line = line.cogs_origin_id.sale_line_ids[:1]
        if sale_line:
            return ("sale", sale_line.product_id.id, "sale.order", sale_line.order_id.id)
        if "pos_session_ids" in entry._fields:
            session = (entry.pos_session_ids or entry.reversed_entry_id.pos_session_ids)[:1]
            if session:
                return ("pos", False, "pos.session", session.id)
        if "pos_order_ids" in entry._fields and entry.pos_order_ids:
            return ("pos", False, "pos.session", entry.pos_order_ids[:1].session_id.id)
        if (entry.id, product_id) in stock_moves:
            move = self._take_match(
                stock_moves[entry.id, product_id],
                lambda move: entry.company_currency_id.compare_amounts(abs(move.value), abs(line.balance)) == 0)
            return move_keys.get(move.id) or self._get_move_key(move)
        if "wip_production_ids" in entry._fields and entry.wip_production_ids:
            return ("wip", False, "mrp.production", min(entry.wip_production_ids.ids))
        if entry.is_invoice(include_receipts=True):
            if line.display_type == "tax" or line.tax_line_id:
                return ("tax", False, "account.move", entry.id)
            kind = "bill_no_order" if entry.is_purchase_document(include_receipts=True) else "invoice_no_order"
            return (kind, product_id, "account.move", entry.id)
        return ("by_hand", product_id, "account.move", entry.id)

    # -------------------------------------------------------------------------
    # Reasons
    # -------------------------------------------------------------------------

    @api.model
    def _set_reasons(self, items, moves, quantities, move_keys, account_ids, date=None):
        """Orders: compare the goods with the bills and invoices to find the reason."""
        wanted = {key for key in items if key[0] in ("purchase", "sale")}
        adjusted = self.env["product.value"].search([("move_id", "in", moves.ids)]).move_id
        adjusted_keys = {move_keys[move.id] for move in adjusted}
        goods = defaultdict(lambda: [0.0, 0.0])  # quantity received or delivered, quantity returned
        kits = set()
        for move in moves:
            key = move_keys[move.id]
            if key not in wanted or "production_id" in move._fields and move.raw_material_production_id:
                continue
            if move.product_id.id != key[1]:
                kits.add(key)
            else:
                goods[key][move.is_out if key[0] == "purchase" else move.is_in] += quantities[move.id]
        for kind in ("purchase", "sale"):
            keys = [key for key in wanted if key[0] == kind]
            if not keys:
                continue
            booked = self._get_booked_quantities(kind, keys, account_ids, date)
            for key in keys:
                # the parts of a kit say nothing about its quantity, the order line knows it
                moved, returned = (booked[key]["done"], 0.0) if key in kits else goods[key]
                items[key].update(self._get_order_reason(kind, key, moved, returned, booked[key]))
                if items[key]["reason"] in ("price_difference", "cost_difference") and len(items[key]["amounts"]) > 1:
                    # the goods are on one account and the booking on another
                    items[key]["reason"] = "other_account"
                elif items[key]["reason"] == "price_difference" and key in adjusted_keys:
                    # "Adjust Valuation" on the receipt
                    items[key]["reason"] = "cost_manual"
        for key, item in items.items():
            if key[0] == "pos":
                closed = self.env["pos.session"].browse(key[3]).state == "closed"
                item["reason"] = "pos_difference" if closed else "pos_open"

    @api.model
    def _get_booked_quantities(self, kind, keys, account_ids, date=None):
        """Billed or invoiced and credited quantity per order and product."""
        result = defaultdict(lambda: {"booked": 0.0, "credited": 0.0, "done": 0.0, "draft": False, "elsewhere": False, "cost": False})
        order_ids = list({key[3] for key in keys})
        product_ids = list({key[1] for key in keys})
        if kind == "purchase":
            order_lines = self.env["purchase.order.line"].search(
                [("order_id", "in", order_ids), ("product_id", "in", product_ids)])
        else:
            order_lines = self.env["sale.order.line"].search(
                [("order_id", "in", order_ids), ("product_id", "in", product_ids)])
        for order_line in order_lines:
            values = result[kind, order_line.product_id.id, order_line._name[:-5], order_line.order_id.id]
            values["done"] += (order_line.uom_id if kind == "purchase" else order_line.product_uom_id)._compute_quantity(
                order_line.qty_received if kind == "purchase" else order_line.qty_delivered,
                order_line.product_id.uom_id, round=False)
            for line in order_line.invoice_lines:
                if line.display_type != "product" or line.product_id != order_line.product_id:
                    continue
                if line.parent_state == "draft":
                    values["draft"] = True
                if line.parent_state != "posted" or (date and line.date > date):
                    continue
                quantity = line.product_uom_id._compute_quantity(line.quantity, line.product_id.uom_id, round=False)
                refund = line.move_type in ("in_refund", "out_refund")
                values["credited" if refund else "booked"] += quantity
                if kind == "purchase":
                    values["elsewhere"] |= line.account_id.id not in account_ids
                    values["cost"] = True
                else:
                    cost_lines = line.move_id.line_ids.filtered(lambda cost: cost.cogs_origin_id == line)
                    values["cost"] |= bool(cost_lines)
                    values["elsewhere"] |= bool(cost_lines) and not (set(cost_lines.account_id.ids) & account_ids)
        return result

    @api.model
    def _get_order_reason(self, kind, key, moved, returned, booked):
        """Name why the goods and the bookings of one order and product differ."""
        product = self.env["product.product"].browse(key[1])
        unit = product.uom_id
        open_quantity = (moved - returned) - (booked["booked"] - booked["credited"])
        purchase = kind == "purchase"
        note = False
        if booked["draft"]:
            note = _("A draft bill exists") if purchase else _("A draft invoice exists")
        if unit.compare(open_quantity, 0) > 0:
            if unit.compare(booked["credited"] - returned, open_quantity) >= 0:
                reason = "credit_no_return"
            else:
                reason = "received_not_billed" if purchase else "delivered_not_invoiced"
        elif unit.compare(open_quantity, 0) < 0:
            if unit.compare(returned - booked["credited"], -open_quantity) >= 0:
                reason = "return_no_credit"
            else:
                reason = "billed_not_received" if purchase else "invoiced_not_delivered"
        elif booked["elsewhere"]:
            reason = "other_account"
        elif not booked["cost"]:
            reason = "no_cost"
        else:
            reason = "price_difference" if purchase else "cost_difference"
        return {"reason": reason, "quantity": open_quantity, "note": note}


class StockLedgerLine(models.TransientModel):
    _name = "dnw.stock.ledger.line"
    _description = "Stock and Ledger Difference"
    _order = "account_id, state, reason, id"

    report_id = fields.Many2one("dnw.stock.ledger.report", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="report_id.company_id", store=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    account_id = fields.Many2one("account.account")
    state = fields.Selection([
        ("new", "New"),
        ("changed", "Changed"),
        ("solved", "Solved"),
        ("booked", "Already booked"),
    ], string="Status", help="Compared with the last closing. Already booked: still open, but the last closing has booked it.")
    reason = fields.Selection(REASONS)
    product_id = fields.Many2one("product.product")
    res_model = fields.Char()
    res_id = fields.Many2oneReference(model_field="res_model")
    document = fields.Char()
    quantity = fields.Float(digits="Product Unit", aggregator=None)
    amount_closing = fields.Monetary(string="At Last Closing")
    amount = fields.Monetary(string="Now")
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
    hint = fields.Char(compute="_compute_hint", string="What to do")
    line_count = fields.Integer(string="Lines")
    amount_closing = fields.Monetary(string="At Last Closing")
    amount = fields.Monetary(string="Now")
    difference = fields.Monetary()

    @api.depends("reason")
    def _compute_hint(self):
        hints = {
            "received_not_billed": _("Enter the vendor bill, or post the draft."),
            "billed_not_received": _("Receive the goods, or ask for a credit note."),
            "delivered_not_invoiced": _("Create the customer invoice."),
            "invoiced_not_delivered": _("Deliver the goods, or credit the invoice."),
            "credit_no_return": _("Return the goods, or leave it for the closing."),
            "return_no_credit": _("Create the credit note."),
            "price_difference": _("Compare the bill with the receipt."),
            "cost_difference": _("Compare the invoice with the delivery."),
            "no_cost": _("The product had no cost or no stock account."),
            "other_account": _("Check the account of the bill and the category."),
            "cost_after": _("The price came later. The closing books it."),
            "below_zero": _("Goods left too early. The closing books it."),
            "cost_manual": _("Somebody typed a cost. The closing books it."),
            "production": _("Work cost or standard cost of the product."),
            "unbuild": _("Product and components have another value."),
            "wip": _("Check that the entry was reversed."),
            "pos_open": _("Close the session."),
            "pos_difference": _("Compare the session entry with the deliveries."),
            "transfer": _("Goods moved without an order. Check why."),
            "stock_change": _("The closing books it. Check large amounts."),
            "bill_no_order": _("Check the receipt. There is no purchase order."),
            "invoice_no_order": _("Check the delivery. There is no sales order."),
            "tax": _("Tax you cannot deduct. Odoo leaves it out of stock."),
            "periodic": _("Odoo books these products only at closing."),
            "not_tracked": _("Odoo ignores the product, the ledger does not."),
            "by_hand": _("Check the entry. It has no stock document."),
            "lot_cost": _("Products valued by lot are not split further."),
            "accrual": _("Odoo takes it back on the next day."),
            "closing": _("The next closing starts clean."),
            "rounding": _("Nothing to do."),
            "unexplained": _("This module could not find the reason."),
        }
        for row in self:
            row.hint = hints.get(row.reason)

    def action_open_lines(self):
        """The lines behind this amount."""
        self.ensure_one()
        action = self.report_id.action_open_lines()
        action["domain"] += [("account_id", "=", self.account_id.id), ("reason", "=", self.reason)]
        action["context"] = {}
        action["name"] = dict(self._fields["reason"]._description_selection(self.env))[self.reason]
        return action
