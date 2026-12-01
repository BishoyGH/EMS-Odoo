import * as owl from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const { Component, onWillStart } = owl;
const makeState = (value) => (owl.proxy ? owl.proxy(value) : owl.useState(value));

export class EmsWorkspace extends Component {
    static template = "ems_planning.Workspace";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.state = makeState({ projects: [], current: null, filter: "" });
        onWillStart(async () => {
            this.state.projects = await this.orm.call("ems.planning.dashboard", "get_projects", []);
            if (this.state.projects.length) {
                await this.select(this.state.projects[0].id);
            }
        });
    }

    get visibleProjects() {
        const q = this.state.filter.toLowerCase();
        return this.state.projects.filter((p) => !q || (p.code + " " + p.name).toLowerCase().includes(q));
    }

    async select(id) {
        this.state.current = await this.orm.call("ems.planning.dashboard", "get_project_workspace", [id]);
    }

    openProject() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "project.project",
            res_id: this.state.current.id,
            views: [[false, "form"]],
        });
    }

    openAllocation(row) {
        this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                res_model: "ems.allocation",
                res_id: row.id,
                views: [[false, "form"]],
                target: "new",
            },
            { onClose: () => this.select(this.state.current.id) }
        );
    }

    addAllocation() {
        this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                res_model: "ems.allocation",
                views: [[false, "form"]],
                target: "new",
                context: { default_project_id: this.state.current.id },
            },
            { onClose: () => this.select(this.state.current.id) }
        );
    }
}

registry.category("actions").add("ems_workspace", EmsWorkspace);
