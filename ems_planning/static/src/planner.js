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

const COUNTS = {
    day: [14, 28, 42],
    week: [4, 8, 12],
    month: [3, 6, 12],
};
const STEP = { day: 7, week: 1, month: 1 };

export class EmsPlanner extends Component {
    static template = "ems_planning.Planner";
    props = owl.useProps ? actionProps() : this.props;

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.counts = COUNTS;
        this.state = makeState({
            data: null,
            loading: true,
            start: false,
            granularity: "week",
            count: 8,
            teamId: false,
            dragId: null,
            dragWeek: null,
            overKey: null,
        });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.data = await this.orm.call("ems.allocation", "get_planner_data", [
            this.state.start || false,
            this.state.count,
            this.state.teamId || false,
            this.state.granularity,
        ]);
        this.state.start = this.state.data.start;
        this.state.loading = false;
    }

    shift(direction) {
        // UTC on purpose: a local-time date would drift a day in time zones ahead of UTC
        const date = new Date(this.state.start + "T00:00:00Z");
        const g = this.state.granularity;
        if (g === "month") {
            date.setUTCMonth(date.getUTCMonth() + direction * STEP.month);
        } else {
            date.setUTCDate(date.getUTCDate() + direction * STEP[g] * (g === "week" ? 7 : 1));
        }
        this.state.start = date.toISOString().slice(0, 10);
        return this.load();
    }

    today() {
        this.state.start = false;
        return this.load();
    }

    setCount(count) {
        this.state.count = count;
        return this.load();
    }

    setGranularity(granularity) {
        this.state.granularity = granularity;
        this.state.count = COUNTS[granularity][1];
        this.state.start = false;
        return this.load();
    }

    setTeam(teamId) {
        this.state.teamId = teamId ? parseInt(teamId) : false;
        return this.load();
    }

    get canDrag() {
        return this.state.granularity === "week";
    }

    chipStyle(chip) {
        const hue = (chip.color * 30) % 360;
        return `background: hsl(${hue} 60% 94%); border-left: 4px solid hsl(${hue} 55% 42%);`;
    }

    get availablePeople() {
        const rows = (this.state.data && this.state.data.rows) || [];
        return rows.map((row) => {
            const cells = row.cells.filter((c) => !c.off);
            const avg = cells.length ? cells.reduce((s, c) => s + (c.pct || 0), 0) / cells.length : 0;
            return { id: row.id, name: row.name, title: row.title || '', free: Math.max(0, Math.round(100 - avg)), projects: this.rowProjects(row) };
        }).sort((a, b) => b.free - a.free).slice(0, 12);
    }

    rowPeak(row) {
        return Math.round(Math.max(0, ...row.cells.filter((c) => !c.off).map((c) => c.pct || 0)));
    }

    rowHours(row) {
        return Math.round(row.cells.reduce((s, c) => s + (c.total || 0), 0));
    }

    rowProjects(row) {
        const codes = new Set();
        row.cells.forEach((c) => (c.chips || []).forEach((ch) => codes.add(ch.code)));
        return codes.size;
    }

    loadClass(cell) {
        if (cell.off) {
            return "o_ems_load_off";
        }
        if (cell.pct > 100) {
            return "o_ems_load_over";
        }
        if (cell.pct >= 100) {
            return "o_ems_load_full";
        }
        if (cell.pct >= 80) {
            return "o_ems_load_high";
        }
        return cell.total ? "o_ems_load_ok" : "";
    }

    onDragStart(ev, chip, week) {
        if (!this.canDrag) {
            return;
        }
        this.state.dragId = chip.id;
        this.state.dragWeek = week;
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", String(chip.id));
    }

    onDragEnd() {
        this.state.dragId = null;
        this.state.overKey = null;
    }

    onDragOver(ev, row, cell) {
        ev.preventDefault();
        this.state.overKey = `${row.id}-${cell.index}`;
    }

    async onDrop(ev, row, cell) {
        ev.preventDefault();
        const allocId = this.state.dragId;
        const fromWeek = this.state.dragWeek;
        this.state.dragId = null;
        this.state.overKey = null;
        if (!allocId) {
            return;
        }
        await this.orm.call("ems.allocation", "move_allocation", [allocId, row.id, cell.index - fromWeek]);
        await this.load();
    }

    openChip(chip) {
        this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                res_model: "ems.allocation",
                res_id: chip.id,
                views: [[false, "form"]],
                target: "new",
            },
            { onClose: () => this.load() }
        );
    }

    addAllocation(row, cell) {
        const week = this.state.data.weeks[cell.index];
        this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                res_model: "ems.allocation",
                views: [[false, "form"]],
                target: "new",
                name: "New allocation",
                context: {
                    default_employee_id: row.id,
                    default_date_from: week.start,
                    default_date_to: week.end,
                    default_hours_per_day: 4,
                },
            },
            { onClose: () => this.load() }
        );
    }
}

if (!owl.useProps) {
    EmsPlanner.props = ["*"];
}

registry.category("actions").add("ems_planner", EmsPlanner);
