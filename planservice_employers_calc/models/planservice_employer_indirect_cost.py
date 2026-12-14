# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PlanserviceEmployerIndirectCost(models.Model):
    """Custo indireto lançado manualmente em um projeto.

    Cada linha tem um mês de competência (guardado como o dia 1 do mês), que é
    o mês em que o custo entra no realizado, mesmo quando é lançado depois. A
    pessoa responsável é só informativa: não altera o custo de nenhum colaborador
    nem os gráficos por colaborador, em que a linha aparece como "Custos
    indiretos".
    """

    _name = "planservice.employer.indirect.cost"
    _description = "Indirect cost by project and competence month"
    _order = "project_id, month desc, id desc"

    project_id = fields.Many2one(
        "project.project",
        string="Job site",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(string="Description", required=True)
    amount = fields.Monetary(
        required=True,
        currency_field="currency_id",
    )
    company_id = fields.Many2one(
        "res.company",
        related="project_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="company_id.currency_id",
        readonly=True,
    )
    month = fields.Date(
        string="Competence month",
        required=True,
        index=True,
        help="Month the cost belongs to. Stored as the first day of the month.",
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Person in charge",
        ondelete="set null",
        help="Optional, for reference only. It does not change the cost of "
        "the person.",
    )

    _sql_constraints = [
        (
            "amount_positive",
            "CHECK(amount > 0)",
            "The indirect cost amount must be greater than zero.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._prepare_month(vals)
        return super().create(vals_list)

    def write(self, vals):
        if "month" in vals:
            self._prepare_month(vals)
        return super().write(vals)

    @api.model
    def _prepare_month(self, vals):
        """Valida e normaliza o mês de competência para o dia 1.

        A checagem fica aqui, e não só no campo obrigatório, para a mensagem
        ser a do usuário e não o erro técnico do banco.
        """
        if not vals.get("month"):
            raise ValidationError(
                self.env._("The competence month is required for indirect costs.")
            )
        vals["month"] = fields.Date.to_date(vals["month"]).replace(day=1)
