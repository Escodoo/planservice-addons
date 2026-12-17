/* Copyright 2026 Escodoo
 * License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

const ITEM_LINES = ".modal .o_field_widget[name=line_ids]";

function editRoleHH(role, hh) {
    return [
        {
            content: `Select the man-hours of ${role}`,
            trigger: `${ITEM_LINES} .o_data_row:not(.o_selected_row):has(.o_data_cell[name=price_line_id]:contains(${role})) .o_data_cell[name=hh]`,
            run: "click",
        },
        {
            content: `Type the man-hours of ${role}`,
            trigger: `${ITEM_LINES} .o_selected_row:has(.o_field_widget[name=price_line_id] input:value(${role})) .o_field_widget[name=hh] input`,
            run: `edit ${hh}`,
        },
    ];
}

registry.category("web_tour.tours").add("planservice_fee_simulator_tour", {
    steps: () => [
        {
            content: "Create a simulation",
            trigger: ".o_list_button_add",
            run: "click",
        },
        {
            content: "Type the proposal number",
            trigger: ".o_field_widget[name=name] input",
            run: "edit TOUR-001",
        },
        {
            content: "Search the price table",
            trigger: ".o_field_widget[name=price_table_id] input",
            run: "edit Tour table",
        },
        {
            content: "Select the price table",
            trigger: ".o-autocomplete--dropdown-item:contains(Tour table)",
            run: "click",
        },
        {
            content: "The minimum factor comes from the price table",
            trigger: ".o_field_widget[name=min_factor] input:value(3.20)",
        },
        {
            content: "Add an item",
            trigger: ".o_field_widget[name=item_ids] .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "Type the item code",
            trigger: ".modal .o_field_widget[name=code] input",
            run: "edit ITEM 01",
        },
        {
            content: "Type the item description",
            trigger: ".modal .o_field_widget[name=name] input",
            run: "edit Tour item",
        },
        {
            content: "Type the target of the item",
            trigger: ".modal .o_field_widget[name=target_amount] input",
            run: "edit 1000",
        },
        {
            content: "Save the item",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "Add all the roles of the price table",
            trigger: "body:not(:has(.modal)) button[name=action_add_all_roles]",
            run: "click",
        },
        {
            content: "Wait until the roles are added and the form is reloaded",
            trigger: "button[name=action_add_all_roles]:not([disabled])",
        },
        {
            content: "Open the item",
            trigger:
                ".o_field_widget[name=item_ids] .o_data_row .o_data_cell[name=code]:contains(ITEM 01)",
            run: "click",
        },
        {
            content: "Every role of the table is in the item",
            trigger: `${ITEM_LINES} .o_data_row:contains(Tour role C)`,
        },
        {
            content: "Only the roles of the simulation price table can be chosen",
            trigger: `${ITEM_LINES} .o_data_row:contains(Tour role A) .o_data_cell[name=price_line_id]`,
            run: "click",
        },
        {
            content: "Open the list of roles",
            trigger: `${ITEM_LINES} .o_selected_row .o_field_widget[name=price_line_id] input`,
            run: "edit Tour role",
        },
        {
            content: "The role of another price table is not offered",
            trigger:
                ".o-autocomplete--dropdown-menu:has(.o-autocomplete--dropdown-item:contains(Tour role B)):not(:has(.o-autocomplete--dropdown-item:contains(Tour role Z)))",
        },
        {
            content: "Keep role A",
            trigger: ".o-autocomplete--dropdown-item:contains(Tour role A)",
            run: "click",
        },
        {
            content: "Type the man-hours of Tour role A, still in edition",
            trigger: `${ITEM_LINES} .o_selected_row .o_field_widget[name=hh] input`,
            run: "edit 10",
        },
        ...editRoleHH("1.2 Tour role B", 5),
        {
            content: "Leave the line",
            trigger: ".modal .o_field_widget[name=quantity] input",
            run: "click",
        },
        {
            content: "The fees of the item are updated before saving",
            trigger: ".modal .o_field_widget[name=unit_amount]:contains(2,000.00)",
        },
        {
            content: "The factor of the item is 2",
            trigger: ".modal .o_field_widget[name=factor]:contains(2.0000)",
        },
        {
            content: "Save the item",
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "The factor below the minimum is shown in red",
            trigger:
                "body:not(:has(.modal)) .o_field_widget[name=factor].text-danger:contains(2.0000)",
        },
        {
            content: "The fees of the simulation are updated",
            trigger: ".o_field_widget[name=amount_total]:contains(2,000.00)",
        },
        {
            content: "Remove the roles without man-hours",
            trigger: "button[name=action_remove_empty_roles]",
            run: "click",
        },
        {
            content: "Wait until the roles are removed and the form is reloaded",
            trigger: "button[name=action_remove_empty_roles]:not([disabled])",
        },
        {
            content: "Open the roles summary",
            trigger: "button[name=action_view_role_summary]",
            run: "click",
        },
        {
            content: "The summary groups the man-hours by role",
            trigger: ".o_list_view .o_group_header:contains(Tour role A)",
        },
        {
            content: "Roles without man-hours were removed",
            trigger:
                ".o_list_view:has(.o_group_header:contains(Tour role B)):not(:has(.o_group_header:contains(Tour role C)))",
        },
        {
            content: "Switch to the pivot view",
            trigger: ".o_switch_view.o_pivot",
            run: "click",
        },
        {
            content: "The pivot shows the roles",
            trigger: ".o_pivot th:contains(Tour role A)",
        },
    ],
});
