# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestFeeSimulatorTour(HttpCase):
    """Main flow of the simulator in the browser, as described in USAGE."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        table_model = cls.env["planservice.fee.price.table"]
        table_model.create(
            {
                "name": "Tour table",
                "min_factor": 3.2,
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "sequence": 1,
                            "item_code": "1.1",
                            "name": "Tour role A",
                            "sale_price": 100.0,
                            "base_cost": 30.0,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "sequence": 2,
                            "item_code": "1.2",
                            "name": "Tour role B",
                            "sale_price": 200.0,
                            "base_cost": 50.0,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "sequence": 3,
                            "item_code": "1.3",
                            "name": "Tour role C",
                            "sale_price": 300.0,
                            "base_cost": 70.0,
                        },
                    ),
                ],
            }
        )
        # A role of another table must not be offered in the simulation.
        table_model.create(
            {
                "name": "Other table",
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "item_code": "9.9",
                            "name": "Tour role Z",
                            "sale_price": 999.0,
                            "base_cost": 10.0,
                        },
                    ),
                ],
            }
        )
        cls.env.ref("base.user_admin").groups_id += cls.env.ref(
            "planservice_fee_simulator.group_fee_simulator_manager"
        )

    def test_main_flow(self):
        self.start_tour(
            "/odoo/action-planservice_fee_simulator.action_planservice_fee_simulation",
            "planservice_fee_simulator_tour",
            login="admin",
        )
        simulation = self.env["planservice.fee.simulation"].search(
            [("name", "=", "TOUR-001")]
        )
        self.assertEqual(len(simulation), 1)
        self.assertEqual(simulation.amount_total, 2000.0)
        self.assertAlmostEqual(simulation.factor, 2.0)
        self.assertTrue(simulation.below_min_factor)
        self.assertEqual(
            simulation.line_ids.price_line_id.mapped("name"),
            ["Tour role A", "Tour role B"],
        )
