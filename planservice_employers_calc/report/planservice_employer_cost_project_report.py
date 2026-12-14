# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models, tools
from odoo.tools import SQL

from .planservice_employer_planned_live import leave_days_ctes


class PlanserviceEmployerCostProjectReport(models.Model):
    _name = "planservice.employer.cost.project.report"
    _description = "Planned and actual cost by project, employee and date"
    _auto = False
    _order = "project_id, employee_id, date"

    project_id = fields.Many2one("project.project", string="Job site", readonly=True)
    project_key = fields.Integer(
        string="Job site ID",
        readonly=True,
        help="Same value as Job site, as a number: allows exact filters in "
        "dashboards, which only offer 'contains' for project fields.",
    )
    employee_id = fields.Many2one("hr.employee", string="Team member", readonly=True)
    date = fields.Date(
        readonly=True,
        help="Actual: date of the timesheet entry. Planned: each day of the "
        "task period; only business days carry cost, the others show zero.",
    )
    is_non_working_day = fields.Boolean(
        string="Non-working day",
        readonly=True,
        help="Weekend or public holiday in the working schedule of the team member.",
    )
    company_id = fields.Many2one("res.company", readonly=True)
    currency_id = fields.Many2one("res.currency", readonly=True)
    unit_amount = fields.Float(string="Logged hours", readonly=True)
    planned_percentage = fields.Float(
        string="Planned %",
        digits=(16, 2),
        aggregator=None,
        readonly=True,
        help="Share of the working day planned for the team member. Zero when "
        "the team member has no monthly cost.",
    )
    real_percentage = fields.Float(
        string="Actual %",
        digits=(16, 2),
        aggregator=None,
        readonly=True,
        help="Share of the working day logged in timesheets.",
    )
    planned_cost = fields.Monetary(string="Planned cost", readonly=True)
    real_cost = fields.Monetary(string="Actual cost", readonly=True)
    cost_deviation = fields.Monetary(string="Cost deviation", readonly=True)
    team_label = fields.Char(
        string="Team member / category",
        readonly=True,
        help="Name of the team member, or 'Indirect costs' for indirect cost "
        "lines (which never carry a team member).",
    )

    def init(self):
        """Fonte única para dashboards: previsto e real lado a lado.

        Uma linha por obra, colaborador e dia, com o previsto, o real e o desvio
        do dia. Os custos indiretos ficam numa linha sem colaborador, no dia 1 do
        mês de competência. Os valores vêm de duas fontes:
        - previsto: por tarefa, responsável e dia. Projeto com linha de base
          (planejamento travado) usa só a linha de base gravada
          (planservice.employer.planned.cost); os demais usam o previsto ao vivo
          (planservice.employer.planned.live), com o custo vigente hoje. O valor
          de cada mês é espalhado pelos dias úteis do pedaço da tarefa naquele
          mês (date_start a date_end; seg-sex, sem feriados do calendário do
          colaborador); os demais dias do período aparecem com valor zero. Sem
          dia útil no período, o valor é dividido pelos dias corridos;
        - real: a soma dos lançamentos de horas do dia, do relatório de custo.
        O desvio de cada linha é previsto - real (positivo = gastou menos que o
        previsto), então a soma por obra, colaborador ou período dá o desvio
        correto. Valores na moeda da empresa (sem conversão).

        As porcentagens são do dia de trabalho do colaborador. A realizada vem dos
        lançamentos. A prevista é o custo previsto do dia sobre o custo de um dia
        inteiro (custo mensal / dias úteis do mês), com o custo mensal gravado na
        linha de base quando ela existe. Não têm total: somar a % de dias
        diferentes não faz sentido.

        Dia não útil: sábado, domingo ou feriado do calendário do colaborador (senão
        o da empresa), a mesma regra dos dias úteis do previsto.
        """
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(
            SQL(
                """
            CREATE OR REPLACE VIEW %(table)s AS (
                WITH %(leave_ctes)s,
                planned_monthly AS (
                    -- previsto mensal (1 linha por mês) com o período da tarefa
                    -- no mês; linha de base sem período usa o mês inteiro
                    SELECT
                        b.project_id,
                        b.employee_id,
                        COALESCE(b.date_start, b.date) AS date_start,
                        COALESCE(
                            b.date_end,
                            (b.date + INTERVAL '1 month' - INTERVAL '1 day')::date
                        ) AS date_end,
                        b.planned_cost::numeric AS planned_cost,
                        b.monthly_cost::numeric AS monthly_cost
                    FROM planservice_employer_planned_cost b
                    UNION ALL
                    SELECT
                        l.project_id,
                        l.employee_id,
                        l.date_start,
                        l.date_end,
                        l.planned_cost::numeric AS planned_cost,
                        l.monthly_cost::numeric AS monthly_cost
                    FROM planservice_employer_planned_live l
                    JOIN project_project lp ON lp.id = l.project_id
                    WHERE lp.employer_baseline_date IS NULL
                ),
                planned_monthly_calendar AS (
                    -- calendário de cada linha: do colaborador, senão da empresa
                    SELECT
                        ROW_NUMBER() OVER () AS line_id,
                        pm.project_id,
                        pm.employee_id,
                        pm.date_start,
                        pm.date_end,
                        pm.planned_cost,
                        pm.monthly_cost,
                        COALESCE(emp.resource_calendar_id, comp.resource_calendar_id)
                            AS calendar_id
                    FROM planned_monthly pm
                    JOIN project_project p ON p.id = pm.project_id
                    JOIN res_company comp
                        ON comp.id = COALESCE(
                            p.company_id, (SELECT MIN(id) FROM res_company)
                        )
                    LEFT JOIN hr_employee emp ON emp.id = pm.employee_id
                ),
                month_business_days AS (
                    -- dias úteis do mês inteiro, para o custo de um dia
                    SELECT m.calendar_key, m.month_start, COUNT(*) AS days
                    FROM (
                        SELECT DISTINCT
                            COALESCE(calendar_id, 0) AS calendar_key,
                            date_trunc('month', date_start)::date AS month_start
                        FROM planned_monthly_calendar
                    ) m
                    CROSS JOIN LATERAL generate_series(
                        m.month_start::timestamp,
                        m.month_start + INTERVAL '1 month' - INTERVAL '1 day',
                        INTERVAL '1 day'
                    ) AS d(day)
                    LEFT JOIN leave_days_by_calendar ld
                        ON ld.calendar_key = m.calendar_key
                        AND ld.day = d.day::date
                    WHERE EXTRACT(isodow FROM d.day) < 6
                        AND ld.day IS NULL
                    GROUP BY m.calendar_key, m.month_start
                ),
                planned_days_raw AS (
                    -- cada dia do período da linha, com flag de dia útil
                    SELECT
                        pc.line_id,
                        d.day::date AS day,
                        (
                            EXTRACT(isodow FROM d.day::date) < 6
                            AND ld.day IS NULL
                        ) AS is_business
                    FROM planned_monthly_calendar pc
                    CROSS JOIN LATERAL generate_series(
                        pc.date_start::timestamp,
                        pc.date_end::timestamp,
                        INTERVAL '1 day'
                    ) AS d(day)
                    LEFT JOIN leave_days_by_calendar ld
                        ON ld.calendar_key = COALESCE(pc.calendar_id, 0)
                        AND ld.day = d.day::date
                ),
                planned_days AS (
                    SELECT
                        line_id,
                        day,
                        is_business,
                        COUNT(*) OVER (PARTITION BY line_id) AS days,
                        COUNT(*) FILTER (WHERE is_business)
                            OVER (PARTITION BY line_id) AS business_days
                    FROM planned_days_raw
                ),
                planned_rows AS (
                    -- uma linha por dia do período; só dias úteis recebem custo
                    SELECT
                        pc.project_id,
                        pc.employee_id,
                        pd.day AS date,
                        0::float AS unit_amount,
                        day_cost.amount AS planned_cost,
                        0::numeric AS real_cost,
                        COALESCE(
                            day_cost.amount * mb.days
                                / NULLIF(pc.monthly_cost, 0) * 100,
                            0
                        )::float AS planned_percentage,
                        0::float AS real_percentage
                    FROM planned_monthly_calendar pc
                    JOIN planned_days pd ON pd.line_id = pc.line_id
                    CROSS JOIN LATERAL (
                        SELECT CASE
                            WHEN pd.business_days = 0
                                THEN pc.planned_cost / pd.days
                            WHEN pd.is_business
                                THEN pc.planned_cost / pd.business_days
                            ELSE 0
                        END AS amount
                    ) day_cost
                    LEFT JOIN month_business_days mb
                        ON mb.calendar_key = COALESCE(pc.calendar_id, 0)
                        AND mb.month_start = date_trunc('month', pc.date_start)::date
                ),
                real_rows AS (
                    SELECT
                        project_id,
                        employee_id,
                        date,
                        unit_amount,
                        0::numeric AS planned_cost,
                        total_cost AS real_cost,
                        0::float AS planned_percentage,
                        day_percentage::float AS real_percentage
                    FROM planservice_employer_cost_report
                ),
                indirect_rows AS (
                    -- custo indireto: uma linha por lançamento, no mês de
                    -- competência e sem colaborador (o responsável é só rótulo)
                    SELECT
                        ic.project_id,
                        NULL::integer AS employee_id,
                        ic.month AS date,
                        0::float AS unit_amount,
                        0::numeric AS planned_cost,
                        ic.amount::numeric AS real_cost,
                        0::float AS planned_percentage,
                        0::float AS real_percentage
                    FROM planservice_employer_indirect_cost ic
                ),
                all_rows AS (
                    SELECT * FROM planned_rows
                    UNION ALL
                    SELECT * FROM real_rows
                    UNION ALL
                    SELECT * FROM indirect_rows
                ),
                day_rows AS (
                    -- previsto e real do mesmo dia na mesma linha
                    SELECT
                        project_id,
                        employee_id,
                        date,
                        SUM(unit_amount) AS unit_amount,
                        SUM(planned_cost) AS planned_cost,
                        SUM(real_cost) AS real_cost,
                        SUM(planned_percentage) AS planned_percentage,
                        SUM(real_percentage) AS real_percentage
                    FROM all_rows
                    GROUP BY project_id, employee_id, date
                )
                SELECT
                    ROW_NUMBER() OVER (
                        ORDER BY dr.project_id, dr.employee_id, dr.date
                    ) AS id,
                    dr.project_id AS project_id,
                    dr.project_id AS project_key,
                    dr.employee_id AS employee_id,
                    dr.date AS date,
                    (
                        dr.employee_id IS NOT NULL
                        AND (
                            EXTRACT(isodow FROM dr.date) >= 6
                            OR ld.day IS NOT NULL
                        )
                    ) AS is_non_working_day,
                    rc.id AS company_id,
                    rc.currency_id AS currency_id,
                    dr.unit_amount AS unit_amount,
                    dr.planned_percentage AS planned_percentage,
                    dr.real_percentage AS real_percentage,
                    dr.planned_cost AS planned_cost,
                    dr.real_cost AS real_cost,
                    dr.planned_cost - dr.real_cost AS cost_deviation,
                    CASE
                        WHEN dr.employee_id IS NULL THEN 'Indirect costs'
                        ELSE emp.name
                    END AS team_label
                FROM day_rows dr
                JOIN project_project p ON p.id = dr.project_id
                LEFT JOIN hr_employee emp ON emp.id = dr.employee_id
                LEFT JOIN res_company rc
                    ON rc.id = COALESCE(
                        p.company_id, (SELECT MIN(id) FROM res_company)
                    )
                LEFT JOIN leave_days_by_calendar ld
                    ON ld.calendar_key = COALESCE(
                        emp.resource_calendar_id, rc.resource_calendar_id, 0
                    )
                    AND ld.day = dr.date
            )
            """,
                table=SQL.identifier(self._table),
                leave_ctes=leave_days_ctes(),
            )
        )
