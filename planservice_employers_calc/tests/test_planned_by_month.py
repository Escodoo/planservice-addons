# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPlannedByMonth(TransactionCase):
    """O previsto de cada mês segue o plano mensal, quando ele foi definido."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env["res.users"].create(
            {
                "name": "Lia",
                "login": "lia.planned@test.com",
                "groups_id": [(4, cls.env.ref("base.group_user").id)],
            }
        )
        # 160 h mensais do plano (padrão) = 10000 por mês a 100%
        cls.env["hr.employee"].create(
            {
                "name": "Lia",
                "user_id": cls.user.id,
                "employer_salary_benefits_cost": 10000.0,
            }
        )
        cls.role = cls.env["project.plan.role"].create({"name": "Fiscal"})

    def _matrix_project(self, percents):
        """Obra de jan/2026 em diante, com um colaborador e uma % por mês."""
        last = {2: date(2026, 2, 28), 3: date(2026, 3, 31)}[len(percents)]
        project = self.env["project.project"].create(
            {
                "name": "Obra da matriz",
                "privacy_visibility": "employees",
                "date_start": date(2026, 1, 1),
                "date": last,
            }
        )
        line = self.env["project.plan.line"].create(
            {
                "project_id": project.id,
                "role_id": self.role.id,
                "user_id": self.user.id,
            }
        )
        for cell, percent in zip(line.cell_ids.sorted("month"), percents, strict=True):
            cell.capacity_percent = percent
        project.action_generate_plan()
        return project

    def _planned(self, project):
        """Previsto por mês no relatório que alimenta o dashboard."""
        self.env.flush_all()
        report = self.env["planservice.employer.cost.project.report"]
        report.invalidate_model()
        groups = report._read_group(
            [("project_id", "=", project.id)], ["date:month"], ["planned_cost:sum"]
        )
        return {month.month: round(cost, 2) for month, cost in groups}

    def test_matrix_percent_drives_each_month(self):
        """20% em janeiro e 100% em fevereiro: 2000 e 10000, não 6000 e 6000."""
        project = self._matrix_project([20.0, 100.0])
        self.assertEqual(self._planned(project), {1: 2000.0, 2: 10000.0})
        self.assertAlmostEqual(project.employer_planned_cost, 12000.0, places=2)

    def test_matrix_empty_month_has_no_cost(self):
        """Mês sem capacidade no meio do período fica com custo zero."""
        project = self._matrix_project([50.0, 0.0, 100.0])
        self.assertEqual(self._planned(project), {1: 5000.0, 2: 0.0, 3: 10000.0})

    def test_baseline_freezes_monthly_plan(self):
        """A linha de base guarda a mesma distribuição por mês."""
        project = self._matrix_project([20.0, 100.0])
        project.project_status = self.env.ref(
            "project_status.project_status_in_progress"
        )
        self.assertTrue(project.employer_baseline_date)
        costs = {
            line.date.month: round(line.planned_cost, 2)
            for line in project.employer_planned_cost_ids
        }
        self.assertEqual(costs, {1: 2000.0, 2: 10000.0})
        self.assertEqual(self._planned(project), {1: 2000.0, 2: 10000.0})

    def _percentages(self, project):
        """% prevista e realizada de cada dia com valor: {data: (prevista, real)}."""
        self.env.flush_all()
        report = self.env["planservice.employer.cost.project.report"]
        report.invalidate_model()
        return {
            row.date: (
                round(row.planned_percentage, 2),
                round(row.real_percentage, 2),
            )
            for row in report.search([("project_id", "=", project.id)])
            if row.planned_percentage or row.real_percentage
        }

    def test_day_percentages_side_by_side(self):
        """A % prevista do dia é a da matriz, e a realizada é a lançada."""
        project = self._matrix_project([20.0, 100.0])
        employee = self.user.employee_ids
        hours_per_day = employee.resource_calendar_id.hours_per_day
        for percent in (10.0, 20.0):  # dois lançamentos no mesmo dia
            self.env["account.analytic.line"].create(
                {
                    "name": "Horas",
                    "project_id": project.id,
                    "employee_id": employee.id,
                    "unit_amount": hours_per_day * percent / 100.0,
                    "date": date(2026, 1, 6),
                }
            )
        values = self._percentages(project)
        self.assertEqual(values[date(2026, 1, 5)], (20.0, 0.0))
        self.assertEqual(values[date(2026, 1, 6)], (20.0, 30.0))
        self.assertEqual(values[date(2026, 2, 10)], (100.0, 0.0))
        self.assertNotIn(date(2026, 1, 10), values, "sábado não tem previsto")

    def test_day_percentages_after_baseline(self):
        """Com o previsto travado, a % prevista continua a da matriz."""
        project = self._matrix_project([20.0, 100.0])
        before = self._percentages(project)
        self.assertTrue(before)
        project.project_status = self.env.ref(
            "project_status.project_status_in_progress"
        )
        self.assertTrue(project.employer_baseline_date)
        # aumento depois da trava não muda o que foi planejado
        self.user.employee_ids.employer_salary_benefits_cost = 20000.0
        self.assertEqual(self._percentages(project), before)

    def test_day_percentages_are_not_summed(self):
        """Somar % de dias diferentes não faz sentido: sem total nos grupos."""
        info = self.env["planservice.employer.cost.project.report"].fields_get(
            ["planned_percentage", "real_percentage", "planned_cost"], ["aggregator"]
        )
        self.assertFalse(info["planned_percentage"].get("aggregator"))
        self.assertFalse(info["real_percentage"].get("aggregator"))
        self.assertEqual(info["planned_cost"]["aggregator"], "sum")

    def _task(self):
        project = self.env["project.project"].create(
            {"name": "Obra sem matriz", "privacy_visibility": "employees"}
        )
        return self.env["project.task"].create(
            {
                "name": "Tarefa",
                "project_id": project.id,
                "allocated_hours": 160.0,
                "user_ids": [(6, 0, self.user.ids)],
                "planned_date_start": "2026-01-19 12:00:00",
                "planned_date_end": "2026-02-27 12:00:00",
                "date_deadline": "2026-02-27 12:00:00",
            }
        )

    def test_automatic_plan_keeps_business_days(self):
        """Plano gerado sozinho (metade por mês) não muda a regra de dias úteis."""
        task = self._task()
        self.assertEqual(task.hour_plan_ids.mapped("hours"), [80.0, 80.0])
        self.assertFalse(task.hour_plan_manual)
        # 10 dias úteis em janeiro e 20 em fevereiro
        self.assertEqual(self._planned(task.project_id), {1: 3333.33, 2: 6666.67})

    def test_manual_plan_drives_each_month(self):
        """Plano ajustado à mão na tarefa vale, e o total continua o da tarefa."""
        task = self._task()
        january, february = task.hour_plan_ids.sorted("month")
        january.hours = 40.0
        february.hours = 120.0
        self.assertTrue(task.hour_plan_manual)
        self.assertEqual(self._planned(task.project_id), {1: 2500.0, 2: 7500.0})

    def test_manual_plan_without_hours_uses_business_days(self):
        """Plano manual zerado não pode fazer o custo previsto sumir."""
        task = self._task()
        task.hour_plan_ids.with_context(skip_hour_plan_generate=True).write(
            {"hours": 0.0}
        )
        task.with_context(skip_hour_plan_generate=True).hour_plan_manual = True
        self.assertEqual(self._planned(task.project_id), {1: 3333.33, 2: 6666.67})
