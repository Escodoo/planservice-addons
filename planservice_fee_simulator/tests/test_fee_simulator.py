# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

# Roles of the Nestlé contract 2024 price table: (item, SAP code, role,
# price of the man-hour, base cost of the man-hour).
ROLES = [
    ("1.2", "104311609", "Coordination - Project Coordinator", 599.0, 143.90),
    ("1.4", "104311871", "Coordination - Administrative Support", 223.0, 54.90),
    ("1.6", "104311746", "Civil - Senior Engineer", 428.0, 108.50),
    ("1.7", "104911234", "Civil - Senior Designer", 321.0, 71.05),
    ("1.8", "104911237", "Steel Structure - Senior Engineer", 530.0, 114.21),
    ("1.9", "104911262", "Steel Structure - Senior Designer", 318.0, 69.95),
    ("1.10", "104311824", "Mechanical - Senior Engineer", 469.0, 108.42),
]


@tagged("post_install", "-at_install")
class TestFeeSimulator(TransactionCase):
    """Reproduce the 26CT136C R00 spreadsheet of Planservice."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.table = cls.env["planservice.fee.price.table"].create(
            {
                "name": "Test contract 2024",
                "contract_code": "C001",
                "cost_factor": 1.077,
                "min_factor": 3.2,
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "sequence": index,
                            "item_code": item_code,
                            "sap_code": sap_code,
                            "name": name,
                            "sale_price": price,
                            "base_cost": cost,
                        },
                    )
                    for index, (item_code, sap_code, name, price, cost) in enumerate(
                        ROLES
                    )
                ],
            }
        )
        cls.roles = {line.item_code: line for line in cls.table.line_ids}
        cls.simulation = cls.env["planservice.fee.simulation"].create(
            {
                "name": "26CT136C",
                "price_table_id": cls.table.id,
                "item_ids": [
                    (
                        0,
                        0,
                        cls._item_vals(
                            "ITEM 01",
                            1,
                            16500,
                            {
                                "1.2": 13.5,
                                "1.4": 8.75,
                                "1.6": 26.25,
                                "1.7": 35.75,
                                "1.8": 22.25,
                                "1.9": 26.25,
                            },
                        ),
                    ),
                    (
                        0,
                        0,
                        cls._item_vals(
                            "ITEM 02",
                            2,
                            8160,
                            {"1.2": 13.5, "1.4": 8.75, "1.9": 52.5},
                        ),
                    ),
                ],
            }
        )
        cls.item_01, cls.item_02 = cls.simulation.item_ids

    @classmethod
    def _item_vals(cls, code, quantity, target, hours):
        return {
            "code": code,
            "name": code,
            "quantity": quantity,
            "target_amount": target,
            "line_ids": [
                (0, 0, {"price_line_id": cls.roles[role].id, "hh": hh})
                for role, hh in hours.items()
            ],
        }

    def test_role_cost_and_markup(self):
        role = self.roles["1.2"]
        self.assertAlmostEqual(role.cost, 154.98, places=2)
        # 599 / 154.98, stored with 2 digits.
        self.assertAlmostEqual(role.markup, 3.87, places=2)

    def test_role_without_item_code_and_cost(self):
        role = self.env["planservice.fee.price.table.line"].create(
            {
                "table_id": self.table.id,
                "name": "Extra role",
                "sale_price": 100.0,
            }
        )
        # Without a base cost there is no man-hour cost, so no markup.
        self.assertEqual(role.cost, 0.0)
        self.assertEqual(role.markup, 0.0)
        # Without an item code, the display name is only the role name.
        self.assertEqual(role.display_name, "Extra role")

    def test_min_factor_comes_from_table(self):
        self.assertEqual(self.simulation.min_factor, 3.2)
        self.assertEqual(self.simulation.currency_id, self.table.currency_id)

    def test_item_01(self):
        self.assertAlmostEqual(self.item_01.total_hh, 132.75)
        self.assertAlmostEqual(self.item_01.unit_amount, 52888.50)
        self.assertAlmostEqual(self.item_01.amount_total, 52888.50)
        self.assertAlmostEqual(self.item_01.factor, 3.2054, places=4)
        self.assertFalse(self.item_01.below_min_factor)

    def test_item_02_is_multiplied_by_quantity(self):
        self.assertAlmostEqual(self.item_02.unit_amount, 26732.75)
        self.assertAlmostEqual(self.item_02.amount_total, 53465.50)
        self.assertAlmostEqual(self.item_02.target_total, 16320.0)
        self.assertAlmostEqual(self.item_02.total_hh_weighted, 149.5)
        self.assertAlmostEqual(self.item_02.factor, 3.2761, places=4)

    def test_simulation_totals(self):
        self.assertAlmostEqual(self.simulation.amount_total, 106354.0)
        self.assertAlmostEqual(self.simulation.target_total, 32820.0)
        self.assertAlmostEqual(self.simulation.total_hh, 282.25)
        self.assertAlmostEqual(self.simulation.factor, 3.2405, places=4)
        self.assertFalse(self.simulation.below_min_factor)

    def test_hours_per_role_weighted_by_quantity(self):
        lines = self.simulation.line_ids
        coordinator = lines.filtered(lambda line: line.price_line_id.item_code == "1.2")
        designer = lines.filtered(lambda line: line.price_line_id.item_code == "1.9")
        self.assertAlmostEqual(sum(coordinator.mapped("hh_weighted")), 40.5)
        self.assertAlmostEqual(sum(designer.mapped("hh_weighted")), 131.25)
        self.assertAlmostEqual(sum(designer.mapped("amount_weighted")), 41737.50)

    def test_factor_below_minimum(self):
        self.item_01.target_amount = 17000
        self.assertTrue(self.item_01.below_min_factor)
        self.assertTrue(self.simulation.below_min_factor)
        self.simulation.min_factor = 3.0
        self.assertFalse(self.item_01.below_min_factor)

    def test_item_without_target_has_no_factor(self):
        self.item_01.target_amount = 0
        self.assertEqual(self.item_01.factor, 0.0)
        self.assertFalse(self.item_01.below_min_factor)

    def test_table_price_change_keeps_simulation(self):
        self.roles["1.2"].sale_price = 700.0
        self.assertAlmostEqual(self.simulation.amount_total, 106354.0)
        line = self.item_01.line_ids.filtered(
            lambda line: line.price_line_id == self.roles["1.2"]
        )
        self.assertEqual(line.sale_price, 599.0)

    def test_add_all_roles_and_remove_empty(self):
        self.simulation.action_add_all_roles()
        self.assertEqual(len(self.item_01.line_ids), len(ROLES))
        self.assertEqual(len(self.item_02.line_ids), len(ROLES))
        # Running it again does not duplicate the roles.
        self.simulation.action_add_all_roles()
        self.assertEqual(len(self.item_01.line_ids), len(ROLES))
        self.assertAlmostEqual(self.simulation.amount_total, 106354.0)
        self.simulation.action_remove_empty_roles()
        self.assertEqual(len(self.item_01.line_ids), 6)
        self.assertEqual(len(self.item_02.line_ids), 3)

    def test_add_all_roles_needs_an_item(self):
        simulation = self.env["planservice.fee.simulation"].create(
            {"name": "EMPTY", "price_table_id": self.table.id}
        )
        with self.assertRaises(UserError):
            simulation.action_add_all_roles()

    def test_role_must_belong_to_simulation_table(self):
        other_table = self.table.copy({"name": "Other table"})
        with self.assertRaises(ValidationError):
            self.env["planservice.fee.simulation.line"].create(
                {
                    "item_id": self.item_01.id,
                    "price_line_id": other_table.line_ids[0].id,
                }
            )
        with self.assertRaises(ValidationError):
            self.simulation.price_table_id = other_table

    def test_role_summary_action(self):
        action = self.simulation.action_view_role_summary()
        self.assertEqual(action["domain"], [("simulation_id", "=", self.simulation.id)])
        self.assertEqual(self.simulation.display_name, "26CT136C R00")
        self.assertEqual(self.roles["1.2"].display_name, "1.2 " + ROLES[0][2])

    def test_copy_keeps_items_and_roles(self):
        copy = self.simulation.copy()
        self.assertEqual(len(copy.item_ids), 2)
        self.assertAlmostEqual(copy.amount_total, 106354.0)
