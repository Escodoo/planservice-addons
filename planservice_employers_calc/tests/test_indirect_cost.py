# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from ..models.project_project import INDIRECT_SECTION_ID


@tagged("post_install", "-at_install")
class TestIndirectCost(TransactionCase):
    """Custos indiretos: lançamento, real, desvio, rentabilidade e relatório."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create(
            {"name": "Ana Indireto", "employer_salary_benefits_cost": 10000.0}
        )
        cls.project = cls.env["project.project"].create(
            {"name": "Obra Indireta", "privacy_visibility": "employees"}
        )
        # Um lançamento de horas para o projeto ter custo de pessoal no real.
        cls.env["account.analytic.line"].create(
            {
                "name": "Horas",
                "project_id": cls.project.id,
                "employee_id": cls.employee.id,
                "unit_amount": 8.0,
                "date": date(2026, 11, 2),
            }
        )

    def _indirect(self, **vals):
        values = {
            "project_id": self.project.id,
            "name": "Viagem",
            "amount": 2000.0,
            "month": date(2026, 11, 1),
        }
        values.update(vals)
        return self.env["planservice.employer.indirect.cost"].create(values)

    # 1.1 - modelo e normalização do mês
    def test_month_is_normalized_to_first_day(self):
        line = self._indirect(month=date(2026, 11, 15))
        self.assertEqual(line.month, date(2026, 11, 1))

    def test_amount_must_be_positive(self):
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            with self.cr.savepoint():
                self._indirect(amount=0.0)
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            with self.cr.savepoint():
                self._indirect(amount=-10.0)

    # 1.2 - mês obrigatório
    def test_month_is_required(self):
        with self.assertRaisesRegex(ValidationError, "competence month is required"):
            self._indirect(month=False)

    def test_write_without_month_keeps_month(self):
        line = self._indirect(month=date(2026, 11, 1))
        line.write({"name": "Hospedagem"})
        self.assertEqual(line.month, date(2026, 11, 1))
        self.assertEqual(line.name, "Hospedagem")
        with self.assertRaisesRegex(ValidationError, "competence month is required"):
            line.write({"month": False})

    # 1.3 - acesso restrito ao gerente de timesheet
    def test_access_denied_to_non_manager(self):
        user = self.env["res.users"].create(
            {
                "name": "Usuário comum",
                "login": "indirect_cost_user",
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        line = self._indirect()
        with self.assertRaises(AccessError):
            line.with_user(user).read(["amount"])
        with self.assertRaises(AccessError):
            line.with_user(user).write({"name": "Alterado"})

    # 2.1 - total do projeto
    def test_project_total_is_sum_of_lines(self):
        self._indirect(amount=1200.0)
        self._indirect(amount=800.0, name="Software")
        self.project.invalidate_recordset(["employer_indirect_cost"])
        self.assertAlmostEqual(self.project.employer_indirect_cost, 2000.0)

    # 2.2 - real inclui os indiretos
    def test_real_cost_includes_indirect(self):
        self.project.invalidate_recordset()
        personnel = self.project.employer_real_cost
        self._indirect(amount=2000.0)
        self.project.invalidate_recordset()
        self.assertAlmostEqual(self.project.employer_real_cost, personnel + 2000.0)

    # 2.3 - previsto e linha de base não mudam
    def test_planned_cost_unchanged_by_indirect(self):
        self.project.invalidate_recordset()
        planned = self.project.employer_planned_cost
        baseline = self.project.employer_baseline_date
        line = self._indirect(amount=500.0)
        self.project.invalidate_recordset()
        self.assertAlmostEqual(self.project.employer_planned_cost, planned)
        self.assertEqual(self.project.employer_baseline_date, baseline)
        line.unlink()
        self.project.invalidate_recordset()
        self.assertAlmostEqual(self.project.employer_planned_cost, planned)

    def test_deviation_is_planned_minus_real(self):
        self._indirect(amount=300.0)
        self.project.invalidate_recordset()
        self.assertAlmostEqual(
            self.project.employer_cost_deviation,
            self.project.employer_planned_cost - self.project.employer_real_cost,
        )

    # 3.1 - seção própria na rentabilidade, com débito
    def test_profitability_has_separate_indirect_section(self):
        self._indirect(amount=2000.0)
        items = self.project._get_profitability_items()
        sections = {item["id"]: item for item in items["costs"]["data"]}
        self.assertIn(INDIRECT_SECTION_ID, sections)
        self.assertAlmostEqual(sections[INDIRECT_SECTION_ID]["billed"], -2000.0)

    # 4.1 e 4.2 - linha no relatório por projeto, sem colaborador
    def test_report_row_has_no_employee_and_team_label(self):
        self._indirect(amount=2000.0, month=date(2026, 11, 1))
        rows = self.env["planservice.employer.cost.project.report"].search(
            [
                ("project_id", "=", self.project.id),
                ("employee_id", "=", False),
                ("date", "=", date(2026, 11, 1)),
            ]
        )
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows.real_cost, 2000.0)
        self.assertAlmostEqual(rows.planned_cost, 0.0)
        self.assertEqual(rows.team_label, "Indirect costs")

    def test_responsible_person_does_not_change_employee_row(self):
        self._indirect(amount=500.0, employee_id=self.employee.id)
        rows = self.env["planservice.employer.cost.project.report"].search(
            [
                ("project_id", "=", self.project.id),
                ("employee_id", "=", False),
            ]
        )
        self.assertAlmostEqual(sum(rows.mapped("real_cost")), 500.0)
        self.assertEqual(rows.team_label, "Indirect costs")
        employee_rows = self.env["planservice.employer.cost.project.report"].search(
            [
                ("project_id", "=", self.project.id),
                ("employee_id", "=", self.employee.id),
                ("real_cost", "=", 500.0),
            ]
        )
        self.assertFalse(employee_rows)
