# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class PlanserviceFeeSimulationLine(models.Model):
    """Man-hours of one role inside an item. The price and the cost are copied
    from the table when the role is chosen, so later table changes do not
    change the simulation."""

    _name = "planservice.fee.simulation.line"
    _description = "Planservice Fee Simulation Role"
    _order = "item_id, sequence, id"

    item_id = fields.Many2one(
        comodel_name="planservice.fee.simulation.item",
        string="Item",
        required=True,
        ondelete="cascade",
    )
    simulation_id = fields.Many2one(
        related="item_id.simulation_id",
        store=True,
        index=True,
    )
    sequence = fields.Integer(default=10)
    price_line_id = fields.Many2one(
        comodel_name="planservice.fee.price.table.line",
        string="Role",
        required=True,
        ondelete="restrict",
    )
    sap_code = fields.Char(related="price_line_id.sap_code")
    uom = fields.Char(related="price_line_id.uom")
    currency_id = fields.Many2one(related="item_id.currency_id", store=True)
    hh = fields.Float(
        string="Man-hours",
        digits=(16, 2),
        default=0.0,
    )
    sale_price = fields.Monetary(
        string="Unit price",
        currency_field="currency_id",
        compute="_compute_prices",
        store=True,
        readonly=False,
    )
    cost = fields.Monetary(
        string="Man-hour cost",
        currency_field="currency_id",
        compute="_compute_prices",
        store=True,
        readonly=False,
    )
    amount = fields.Monetary(
        string="Fees",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
        help="Man-hours times the unit price, for one unit of the item.",
    )
    cost_amount = fields.Monetary(
        string="Cost",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    hh_weighted = fields.Float(
        string="Total man-hours",
        digits=(16, 2),
        compute="_compute_amounts",
        store=True,
        help="Man-hours times the quantity of the item.",
    )
    amount_weighted = fields.Monetary(
        string="Total fees",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
        help="Fees times the quantity of the item.",
    )

    @api.constrains("price_line_id", "item_id")
    def _check_price_table(self):
        for line in self:
            table = line.item_id.simulation_id.price_table_id
            if line.price_line_id.table_id != table:
                raise ValidationError(
                    _(
                        "The role %(role)s is not in the price table %(table)s "
                        "of the simulation.",
                        role=line.price_line_id.display_name,
                        table=table.display_name,
                    )
                )

    @api.depends("price_line_id")
    def _compute_prices(self):
        # Depends only on the role: a later price change in the table is not
        # propagated to lines already created.
        for line in self:
            line.sale_price = line.price_line_id.sale_price
            line.cost = line.price_line_id.cost

    @api.depends("hh", "sale_price", "cost", "item_id.quantity")
    def _compute_amounts(self):
        for line in self:
            quantity = line.item_id.quantity
            line.amount = line.hh * line.sale_price
            line.cost_amount = line.hh * line.cost
            line.hh_weighted = line.hh * quantity
            line.amount_weighted = line.amount * quantity
