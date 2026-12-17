# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class PlanserviceFeeSimulationItem(models.Model):
    """One item of the proposal (ITEM 01 - CQP, ITEM 02 - CQE...)."""

    _name = "planservice.fee.simulation.item"
    _description = "Planservice Fee Simulation Item"
    _order = "simulation_id, sequence, id"

    simulation_id = fields.Many2one(
        comodel_name="planservice.fee.simulation",
        string="Simulation",
        required=True,
        ondelete="cascade",
    )
    price_table_id = fields.Many2one(
        comodel_name="planservice.fee.price.table",
        string="Price table",
        compute="_compute_price_table_id",
        store=True,
        readonly=False,
        help="Price table of the simulation. Limits the roles of the item.",
    )
    sequence = fields.Integer(default=10)
    code = fields.Char(string="Item", help="E.g. ITEM 01.")
    name = fields.Char(
        string="Description",
        required=True,
        help="E.g. CQP / verification of the column removal.",
    )
    kind = fields.Selection(
        selection=[
            ("cqp", "CQP - Project quality control"),
            ("cqe", "CQE - Execution quality control"),
        ],
        string="Type",
    )
    location = fields.Selection(
        selection=[
            ("office", "Office"),
            ("site", "Site"),
        ],
        default="office",
        required=True,
    )
    quantity = fields.Float(
        digits=(16, 2),
        default=1.0,
        required=True,
        help="How many times the item is done, e.g. 2 inspection visits.",
    )
    currency_id = fields.Many2one(related="simulation_id.currency_id", store=True)
    line_ids = fields.One2many(
        comodel_name="planservice.fee.simulation.line",
        inverse_name="item_id",
        string="Roles",
        copy=True,
    )
    target_amount = fields.Monetary(
        string="Target",
        currency_field="currency_id",
        default=0.0,
        help="Target of one unit of the item, typed in. "
        "The factor compares the fees with it.",
    )
    total_hh = fields.Float(
        string="Man-hours",
        digits=(16, 2),
        compute="_compute_amounts",
        store=True,
        help="Man-hours of one unit of the item.",
    )
    total_hh_weighted = fields.Float(
        string="Total man-hours",
        digits=(16, 2),
        compute="_compute_amounts",
        store=True,
    )
    cost_amount = fields.Monetary(
        string="Cost",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
        help="Internal cost of one unit of the item.",
    )
    unit_amount = fields.Monetary(
        string="Fees per unit",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    amount_total = fields.Monetary(
        string="Fees",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
        help="Fees per unit times the quantity.",
    )
    target_total = fields.Monetary(
        string="Total target",
        currency_field="currency_id",
        compute="_compute_amounts",
        store=True,
    )
    factor = fields.Float(
        digits=(16, 4),
        compute="_compute_amounts",
        store=True,
        help="Fees per unit divided by the target.",
    )
    below_min_factor = fields.Boolean(
        compute="_compute_amounts",
        store=True,
    )

    @api.depends("simulation_id.price_table_id")
    def _compute_price_table_id(self):
        for item in self:
            item.price_table_id = item.simulation_id.price_table_id

    @api.depends(
        "quantity",
        "target_amount",
        "simulation_id.min_factor",
        "line_ids.hh",
        "line_ids.amount",
        "line_ids.cost_amount",
    )
    def _compute_amounts(self):
        for item in self:
            item.total_hh = sum(item.line_ids.mapped("hh"))
            item.total_hh_weighted = item.total_hh * item.quantity
            item.cost_amount = sum(item.line_ids.mapped("cost_amount"))
            item.unit_amount = sum(item.line_ids.mapped("amount"))
            item.amount_total = item.unit_amount * item.quantity
            item.target_total = item.target_amount * item.quantity
            item.factor = (
                item.unit_amount / item.target_amount if item.target_amount else 0.0
            )
            item.below_min_factor = bool(
                item.target_amount and item.factor < item.simulation_id.min_factor
            )

    def _add_roles(self, price_lines):
        """Create a line without man-hours for each role the item does not have."""
        vals_list = []
        for item in self:
            present = item.line_ids.price_line_id
            for price_line in price_lines - present:
                vals_list.append(
                    {
                        "item_id": item.id,
                        "price_line_id": price_line.id,
                        "sequence": price_line.sequence,
                    }
                )
        return self.env["planservice.fee.simulation.line"].create(vals_list)
