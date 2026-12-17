# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class PlanserviceFeePriceTableLine(models.Model):
    """One role of the price table, with the price and cost of its man-hour."""

    _name = "planservice.fee.price.table.line"
    _description = "Planservice Fee Price Table Role"
    _order = "table_id, sequence, id"
    _rec_names_search = ["name", "item_code", "sap_code"]

    table_id = fields.Many2one(
        comodel_name="planservice.fee.price.table",
        string="Price table",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(default=10)
    item_code = fields.Char(string="Item", help="E.g. 1.2.")
    sap_code = fields.Char(string="SAP code")
    name = fields.Char(
        string="Role",
        required=True,
        help="E.g. Coordination - Project Coordinator.",
    )
    uom = fields.Char(string="Unit", default="hh", required=True)
    currency_id = fields.Many2one(related="table_id.currency_id", store=True)
    sale_price = fields.Monetary(
        string="Unit price",
        currency_field="currency_id",
        required=True,
        default=0.0,
        help="Contract price of one man-hour of this role.",
    )
    base_cost = fields.Monetary(
        currency_field="currency_id",
        default=0.0,
        help="Internal cost of one man-hour, before the cost factor.",
    )
    cost = fields.Monetary(
        string="Man-hour cost",
        currency_field="currency_id",
        compute="_compute_cost",
        store=True,
        help="Base cost times the cost factor of the table.",
    )
    markup = fields.Float(
        digits=(16, 2),
        compute="_compute_cost",
        store=True,
        help="Unit price divided by the man-hour cost.",
    )

    @api.depends("base_cost", "sale_price", "table_id.cost_factor")
    def _compute_cost(self):
        for line in self:
            line.cost = line.base_cost * line.table_id.cost_factor
            line.markup = line.sale_price / line.cost if line.cost else 0.0

    @api.depends("item_code", "name")
    def _compute_display_name(self):
        for line in self:
            if line.item_code:
                line.display_name = f"{line.item_code} {line.name}"
            else:
                line.display_name = line.name
