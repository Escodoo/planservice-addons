# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from itertools import accumulate

from odoo import fields, models

from odoo.addons.boardkit_dashboard.models.boardkit_dashboard_item import (
    BoardkitDashboardItem,
)


class BoardkitDashboardItemCumulative(models.Model):
    _inherit = "boardkit.dashboard.item"

    # entra no export/import, para o JSON do dashboard poder ligar a opção
    _EXPORT_SIMPLE_FIELDS = BoardkitDashboardItem._EXPORT_SIMPLE_FIELDS + ["cumulative"]

    cumulative = fields.Boolean(
        help="Mostra cada série somando os grupos anteriores (ex.: curva S com "
        "o custo acumulado mês a mês). Os filtros do dashboard continuam valendo."
    )

    def _is_future_group(self, domain):
        """Se o grupo do gráfico é um período que ainda não começou.

        O Boardkit põe no fim do domínio de cada ponto o início e o fim do
        período. Grupos que não são de data nunca são futuros.
        """
        field = self.group_by_field_id
        if field.ttype not in ("date", "datetime"):
            return False
        starts = [
            leaf[2]
            for leaf in domain or []
            if len(leaf) == 3 and leaf[0] == field.name and leaf[1] == ">="
        ]
        today = fields.Date.context_today(self)
        return bool(starts) and fields.Date.to_date(starts[-1]) > today

    def _accumulate_dataset(self, dataset):
        """Soma corrida da série, que termina no último valor conhecido.

        Períodos futuros sem valor no fim da série ficam vazios: a linha do
        realizado para no mês atual em vez de seguir reta até o fim da obra.
        """
        values = dataset["data"]
        data = list(accumulate(values))
        for index in reversed(range(len(values))):
            if values[index] or not self._is_future_group(dataset["drilldowns"][index]):
                break
            data[index] = None
        return data

    def _get_chart_data(self, params):
        data = super()._get_chart_data(params)
        if self.cumulative:
            for dataset in data["datasets"]:
                dataset["data"] = self._accumulate_dataset(dataset)
        return data
