import * as owl from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const { Component, onWillStart } = owl;
// Odoo 19 (OWL 2) has useState, Odoo 20 (OWL 3) has proxy: support both.
const makeState = (value) => (owl.proxy ? owl.proxy(value) : owl.useState(value));

// Odoo 20 (OWL 3) declares props through useProps; Odoo 19 (OWL 2) through static props.
const actionProps = () => {
    const t = owl.t;
    return owl.useProps({
        action: t.object(),
        actionId: t.number().optional(),
        className: t.string().optional(),
        globalState: t.object().optional(),
        state: t.object().optional(),
        resId: t.or([t.number(), t.boolean()]).optional(),
        updateActionState: t.function().optional(),
    });
};

export class EmsDashboard extends Component {
    static template = "ems_planning.Dashboard";
    props = owl.useProps ? actionProps() : this.props;

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = makeState({ data: null });
        onWillStart(async () => {
            this.state.data = await this.orm.call("ems.planning.dashboard", "get_data", []);
        });
    }

    barHeight(pct) {
        return `${Math.max(2, Math.min(pct, 100))}%`;
    }

    barClass(pct) {
        return pct > 100 ? "o_ems_bar_over" : pct >= 80 ? "o_ems_bar_high" : "o_ems_bar_ok";
    }

    openProject(item) {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "project.project",
            res_id: item.id,
            views: [[false, "form"]],
        });
    }

    openPlanner() {
        this.actionService.doAction("ems_planning.action_ems_planner_grid");
    }
}

if (!owl.useProps) {
    EmsDashboard.props = ["*"];
}

registry.category("actions").add("ems_dashboard", EmsDashboard);
