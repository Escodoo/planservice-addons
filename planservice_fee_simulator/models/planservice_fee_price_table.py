# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class PlanserviceFeePriceTable(models.Model):
    """Contract price table: sale price and internal cost of each role's man-hour."""

    _name = "planservice.fee.price.table"
    _description = "Planservice Fee Price Table"
    _order = "name"

    name = fields.Char(
        required=True,
        help="E.g. Nestlé C001 - Contract 2024.",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
    )
    contract_code = fields.Char(
        string="Contract",
        help="Contract code, e.g. C001.",
    )
    cost_factor = fields.Float(
        digits=(16, 4),
        default=1.077,
        required=True,
        help="Multiplies the base cost of each role to give its man-hour cost.",
    )
    min_factor = fields.Float(
        string="Minimum factor",
        digits=(16, 2),
        default=3.2,
        required=True,
        help="Lowest acceptable ratio between fees and target. "
        "New simulations start with this value.",
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    line_ids = fields.One2many(
        comodel_name="planservice.fee.price.table.line",
        inverse_name="table_id",
        string="Roles",
        copy=True,
    )
    active = fields.Boolean(default=True)
