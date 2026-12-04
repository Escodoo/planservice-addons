# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import SUPERUSER_ID, api

from odoo.addons.planservice_employers_calc_dashboard.hooks import (
    DASHBOARD_XMLID,
    MODULE,
)

REPORT_MODEL = "planservice.employer.cost.project.report"
BY_TEAM_ITEM = "Previsto x realizado por colaborador"


def migrate(cr, version):
    """Agrupa o gráfico por colaborador pelo team_label.

    As linhas de custo indireto não têm colaborador: elas aparecem na categoria
    "Indirect costs". Só o agrupamento desse item muda; os demais itens e os
    filtros salvos pelos usuários ficam como estão.
    """
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    dashboard = env.ref(f"{MODULE}.{DASHBOARD_XMLID}", raise_if_not_found=False)
    if not dashboard:
        return
    team_field = env["ir.model.fields"]._get(REPORT_MODEL, "team_label")
    dashboard.item_ids.filtered(lambda item: item.name == BY_TEAM_ITEM).write(
        {"group_by_field_id": team_field.id}
    )
