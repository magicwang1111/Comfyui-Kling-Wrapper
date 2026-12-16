import { app } from "../../../scripts/app.js";

const prefix = "Comfyui-Kling-Wrapper Kling 4.5 ";
const widget = (node, name) => node.widgets.find(w => w.name === name);

function confirmDraft(node) {
    const token = widget(node, "confirmation");
    node.addWidget("button", "确认转正（另行计费）", null, () => {
        const ids = widget(node, "draft_id")?.value?.trim();
        const connected = node.inputs?.some(i => i.name === "draft_id" && i.link != null);
        if (!connected && !ids) return alert("请先填写样片 ID");
        if (!confirm("下次运行将按 1080p 独立计费。请核对样片，连线上游也可能重新生成。\n" +
                     (connected ? "使用连线输入" : ids))) return;
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        token.value = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
        node.graph?.setDirtyCanvas(true, true);
    });
    token.afterQueued = () => { token.value = ""; };
}

app.registerExtension({
    name: "Kling.Preview45",
    async beforeRegisterNodeDef(type, data) {
        if (!data.name.startsWith(prefix)) return;
        const original = type.prototype.onNodeCreated;
        type.prototype.onNodeCreated = function () {
            const result = original?.apply(this, arguments);
            if (data.name === prefix + "Draft2Video") confirmDraft(this);
            return result;
        };
    },
});
