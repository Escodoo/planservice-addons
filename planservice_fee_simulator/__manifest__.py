# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Planservice Fee Simulator",
    "summary": "Simulate proposal fees from man-hours, contract prices and a target",
    "version": "18.0.1.0.0",
    "category": "Project",
    "author": "Escodoo",
    "website": "https://github.com/Escodoo/planservice-addons",
    "license": "AGPL-3",
    "development_status": "Alpha",
    "maintainers": ["DenerWilliam"],
    "depends": ["base", "mail"],
    "data": [
        "security/planservice_fee_simulator_security.xml",
        "security/ir.model.access.csv",
        "views/planservice_fee_price_table_views.xml",
        "views/planservice_fee_simulation_views.xml",
        "views/planservice_fee_simulator_menus.xml",
    ],
    "demo": [
        "demo/planservice_fee_simulator_demo.xml",
    ],
    "assets": {
        "web.assets_tests": [
            "planservice_fee_simulator/static/tests/tours/*.esm.js",
        ],
    },
    "installable": True,
}
