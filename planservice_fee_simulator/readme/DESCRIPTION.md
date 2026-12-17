Simulates the fees of a Planservice proposal, replacing the study spreadsheet
used today.

- A **price table** holds the roles of a contract (item, SAP code, role,
  unit), with the contract price of one man-hour and its internal cost. The
  cost factor of the table (1.077 by default) turns the base cost into the
  man-hour cost.
- A **simulation** has the items of the proposal (ITEM 01 - CQP, ITEM 02 -
  CQE...). Each item spreads man-hours over the roles of the table and has a
  quantity (e.g. 2 inspection visits) and a target typed in.
- The simulation computes the fees of each item and of the whole proposal, and
  the **factor**: fees divided by target. Items below the minimum factor of the
  table (3.2 by default) are shown in red.
- The roles summary groups the man-hours and fees of all items by role, already
  multiplied by the quantity of each item.

The price and the cost of each role are copied into the simulation when the
role is chosen, so later changes to the table do not change saved simulations.

The module does not depend on the proposal module. Exporting a simulation to a
proposal is left for a later module.
