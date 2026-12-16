import { app } from "../../../scripts/app.js";

const prefix = "Comfyui-Kling-Wrapper Kling 4.5 ";
const widget = (node, name) => node.widgets.find(w => w.name === name);

// Older workflows stored an extra text widget before watermark.
app.registerExtension({
    name: "Kling.Preview45",
    beforeConfigureGraph(graph) {
        for (const node of graph.nodes || []) {
            if (node.type !== prefix + "Draft2Video") continue;
            const values = node.widgets_values;
            if (Array.isArray(values) && typeof values[1] === "string" && typeof values[2] === "boolean") {
                node.widgets_values = [values[0], ...values.slice(2, 5)];
            }
            const named = node.widgets_values_named;
            if (named) {
                delete named.confirmation;
                for (const key of Object.keys(named)) {
                    if (key.includes("确认转正")) delete named[key];
                }
            }
        }
    },
});

const storageKey = "kling45.taskIDs";
function saved() {
    try { return JSON.parse(localStorage.getItem(storageKey) || "[]"); }
    catch { return []; }
}

function panel(node, page) {
    const root = widget(node, "kling_results").element;
    root.replaceChildren();
    const selected = new Set();
    function button(parent, label, click) {
        const b = document.createElement("button");
        b.textContent = label;
        b.type = "button";
        b.onclick = click;
        b.style.cssText = "padding:5px 9px;margin:3px;border-radius:5px;cursor:pointer;background:#285876;color:white;border:none";
        parent.append(b);
        return b;
    }
    function add(label, field, value) {
        const target = LiteGraph.createNode("Comfyui-Kling-Wrapper " + label);
        node.graph.add(target);
        target.pos = [node.pos[0] + node.size[0] + 50, node.pos[1]];
        widget(target, field).value = value;
        if (label.endsWith("Draft2Video")) {
            const preview = LiteGraph.createNode("Comfyui-Kling-Wrapper Preview Video");
            node.graph.add(preview);
            preview.pos = [target.pos[0] + target.size[0] + 50, target.pos[1]];
            target.connect(0, preview, 0);
        }
        node.graph.setDirtyCanvas(true, true);
    }
    if (page.next_cursor) button(root, "填入下一页游标 · 再运行", () => {
        widget(node, "cursor").value = page.next_cursor;
        node.graph.setDirtyCanvas(true, true);
    });
    button(root, "返回首页 · 再运行", () => { widget(node, "cursor").value = ""; });
    const batch = button(root, "选中 0 份 · 创建转正节点", () => {
        if (selected.size) add("Kling 4.5 Draft2Video", "draft_id", [...selected].join("\n"));
    });
    const player = document.createElement("video");
    player.controls = true;
    player.style.cssText = "display:none;width:100%;max-height:220px";
    root.append(player);
    if (!page.tasks.length) root.append(page.notice || "本页没有匹配的视频，请翻页或检查筛选条件。");
    for (const task of page.tasks) {
        const row = document.createElement("div");
        row.style.cssText = "padding:9px 0;border-bottom:1px solid #42505f";
        const expires = Number(task.expires_at);
        const valid = task.draft_id && expires > Date.now();
        const summary = document.createElement("div");
        summary.textContent = new Date(task.create_time).toLocaleString() + " · " + task.status +
            " · 计费 " + (task.usage?.output_duration ?? "—") + " 秒\n任务 " + task.id +
            (task.draft_id ? "\n样片 " + task.draft_id + (valid ? " · 截止 " + new Date(expires).toLocaleString() : " · 已过期") : "");
        row.append(summary);
        if (valid) {
            const pick = document.createElement("input");
            pick.type = "checkbox";
            pick.onchange = () => {
                if (pick.checked) selected.add(task.draft_id);
                else selected.delete(task.draft_id);
                batch.textContent = "选中 " + selected.size + " 份 · 创建转正节点";
            };
            row.append(pick);
        }
        const url = task.outputs?.find(v => v.type === "video")?.url;
        if (url?.startsWith("https://")) {
            button(row, "预览", () => {
                player.src = url;
                player.style.display = "block";
                player.scrollIntoView({block:"nearest"});
                player.play().catch(() => {});
            });
            button(row, "打开下载", () => window.open(url, "_blank", "noopener,noreferrer"));
        }
        for (const [name, value] of [["任务", task.id], ["样片", task.draft_id]]) {
            if (value) button(row, "复制" + name + " ID", async () => {
                try { await navigator.clipboard.writeText(value); }
                catch { window.prompt("请复制 ID", value); }
            });
        }
        root.append(row);
    }
}

app.registerExtension({
    name: "Kling.VideoHistory",
    async beforeRegisterNodeDef(type, data) {
        const history = data.name === "Comfyui-Kling-Wrapper Kling Video History";
        if (!history && !data.name.startsWith(prefix) && data.name !== "Comfyui-Kling-Wrapper Kling Video Task Query") return;
        if (history) {
            const create = type.prototype.onNodeCreated;
            type.prototype.onNodeCreated = function () {
                const result = create?.apply(this, arguments);
                const root = document.createElement("div");
                root.style.cssText = "height:100%;overflow:auto;white-space:pre-wrap;background:#162231;color:#e0ecf9;padding:10px;box-sizing:border-box;font:13px/1.7 sans-serif;user-select:text";
                root.textContent = "运行查询历史。勾选有效样片后可创建转正节点，运行时每份单独计费。";
                this.addDOMWidget("kling_results", "div", root, {serialize:false, getMinHeight:()=>300});
                this.setSize([540, 620]);
                const ids = widget(this, "task_ids");
                ids.serializeValue = () => ids.value.trim() || saved().join(",");
                return result;
            };
        }
        const executed = type.prototype.onExecuted;
        type.prototype.onExecuted = function (message) {
            executed?.apply(this, arguments);
            if (message.kling_ids) {
                const ids = [...new Set([...message.kling_ids, ...saved()])].slice(0, 500);
                try { localStorage.setItem(storageKey, JSON.stringify(ids)); } catch {}
            }
            if (message.kling_history?.[0]) panel(this, message.kling_history[0]);
        };
    },
});


// Newer frontends wrap rgthree rows in LegacyWidget, so its instanceof
// check can miss other rows. Only opt-in Kling workbenches need this fallback.
app.registerExtension({
    name: "Kling.Workbench45",
    loadedGraphNode(node) {
        if (node.type !== "Fast Groups Bypasser (rgthree)" || !node.properties?.kling45Exclusive) return;
        const refresh = node.refreshWidgets;
        if (!refresh) return;
        const wrapped = new WeakSet();
        function protect() {
            for (const row of node.widgets || []) {
                if (wrapped.has(row) || !row.doModeChange) continue;
                wrapped.add(row);
                const change = row.doModeChange;
                row.doModeChange = function (force, skip) {
                    const result = change.apply(this, arguments);
                    if (!skip && node.properties.toggleRestriction === "max one" && this.toggled) {
                        for (const other of node.widgets) {
                            if (other.group !== this.group) other.doModeChange?.(false, true);
                        }
                    }
                    return result;
                };
            }
        }
        node.refreshWidgets = function () {
            const result = refresh.apply(this, arguments);
            protect();
            return result;
        };
        protect();
    },
});
