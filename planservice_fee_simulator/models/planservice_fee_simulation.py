# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class PlanserviceFeeSimulation(models.Model):
    """Fee simulation of a proposal: man-hours per role and item, priced by a
    contract table and compared with a target to give the factor."""

    _name = "planservice.fee.simulation"
    _description = "Planservice Fee Simulation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(
        string="Number",
        required=True,
        tracking=True,
        help="Proposal code, e.g. 26CT136C.",
    )
    revision = fields.Char(default="R00", required=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        tracking=True,
    )
    subject = fields.Char(help="E.g. CQPE Kaldi 2 - column removal.")
    price_table_id = fields.Many2one(
        comodel_name="planservice.fee.price.table",
        string="Price table",
        required=True,
        tracking=True,
    )
    min_factor = fields.Float(
        string="Minimum factor",
        digits=(16, 2),
        compute="_compute_min_factor",
        store=True,
        readonly=False,
        tracking=True,
        help="Items whose factor is below this value are highlighted.",
    )
    currency_id = fields.Many2one(related="price_table_id.currency_id", store=True)
    item_ids = fields.One2many(
        comodel_name="planservice.fee.simulation.item",
        inverse_name="simulation_id",
        string="Items",
        copy=True,
    )
    line_ids = fields.One2many(
        comodel_name="planservice.fee.simulation.line",
        inverse_name="simulation_id",
        string="Roles of the items",
    )
    total_hh = fields.Float(
        string="Total man-hours",
        digits=(16, 2),
        compute="_compute_totals",
        store=True,
        help="Man-hours of all items, times the quantity of each item.",
    )
    amount_total = fields.Monetary(
        string="Total fees",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    target_total = fields.Monetary(
        string="Total target",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )
    factor = fields.Float(
        digits=(16, 4),
        compute="_compute_totals",
        store=True,
        help="Total fees divided by the total target.",
    )
    below_min_factor = fields.Boolean(
        compute="_compute_totals",
        store=True,
    )

    @api.depends("price_table_id")
    def _compute_min_factor(self):
        for simulation in self:
            simulation.min_factor = simulation.price_table_id.min_factor

    @api.depends(
        "min_factor",
        "item_ids.total_hh_weighted",
        "item_ids.amount_total",
        "item_ids.target_total",
    )
    def _compute_totals(self):
        for simulation in self:
            items = simulation.item_ids
            simulation.total_hh = sum(items.mapped("total_hh_weighted"))
            simulation.amount_total = sum(items.mapped("amount_total"))
            simulation.target_total = sum(items.mapped("target_total"))
            simulation.factor = (
                simulation.amount_total / simulation.target_total
                if simulation.target_total
                else 0.0
            )
            simulation.below_min_factor = bool(
                simulation.target_total and simulation.factor < simulation.min_factor
            )

    @api.constrains("price_table_id")
    def _check_price_table(self):
        for simulation in self:
            other = simulation.line_ids.price_line_id.table_id - (
                simulation.price_table_id
            )
            if other:
                raise ValidationError(
                    _(
                        "The simulation has roles from the price table "
                        "%(table)s. Remove them before changing the table.",
                        table=", ".join(other.mapped("display_name")),
                    )
                )

    def action_add_all_roles(self):
        """Add every role of the price table to each item that does not have it."""
        for simulation in self:
            if not simulation.item_ids:
                raise UserError(_("Add an item before adding the roles."))
            simulation.item_ids._add_roles(simulation.price_table_id.line_ids)

    def action_remove_empty_roles(self):
        """Remove the role lines without man-hours."""
        self.line_ids.filtered(lambda line: not line.hh).unlink()

    def action_view_role_summary(self):
        """Open the man-hours and fees of the simulation grouped by role."""
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "planservice_fee_simulator.action_planservice_fee_simulation_line_summary"
        )
        action["domain"] = [("simulation_id", "=", self.id)]
        action["display_name"] = _("Roles - %(simulation)s") % {
            "simulation": self.display_name
        }
        return action

    @api.depends("name", "revision")
    def _compute_display_name(self):
        for simulation in self:
            simulation.display_name = f"{simulation.name} {simulation.revision}"
