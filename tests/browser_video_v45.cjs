// Run with Playwright against an isolated CPU server with rgthree. Never submit prompts.
const {chromium} = require("playwright");
const fs = require("node:fs");
const path = require("node:path");
const [address, destination] = process.argv.slice(2);
const titles = ["综合工作台", "文生视频", "首帧生视频", "首尾帧生视频", "样片转正片", "任务恢复", "历史与批量筛选"];

async function build(page, index) {
    return page.evaluate(async ({titles, index}) => {
        const {app} = await import("/scripts/app.js");
        app.graph.clear();
        const prefix = "Comfyui-Kling-Wrapper ";
        const names = ["", "Kling 4.5 Text2Video", "Kling 4.5 Image2Video", "Kling 4.5 Image2Video",
            "Kling 4.5 Draft2Video", "Kling Video Task Query", "Kling Video History"];
        const tips = ["", "填入画面描述。默认生成 5 秒 480p 样片，也可直接选 1080p。auto 未指定时长时按 30 秒计费。",
            "上传一张商品图。宽高至少 300 像素，比例 2:5 至 5:2。修改动作描述后生成样片。",
            "分别上传首帧和尾帧。点击引用标签插入图片编号。建议同一商品、同一光线。",
            "粘贴样片 ID，每行一个。点击确认转正再运行。有效期 14 天，每份单独按 1080p 计费。请勿重复提交。",
            "输入 task_id 或 external_task_id。仅读取已有任务。等待完成后可预览和保存，单查状态时请停用视频预览。",
            "运行获取视频历史。多选未过期样片并创建转正节点，核对后再确认。共享部署可补填自己的任务 ID。"];
        const add = (type, title, x, y, w, h) => {
            const n = LiteGraph.createNode(type);
            if (!n) throw Error("Missing " + type);
            app.graph.add(n);
            n.title = title;
            n.pos = [x,y];
            n.setSize([w,h]);
            return n;
        };
        const connect = (a, slot, b, key) => {
            if (!a.connect(slot,b,b.inputs.findIndex(i=>i.name===key))) throw Error("Link " + key);
        };
        if (!index) {
            const control = add("Fast Groups Bypasser (rgthree)", "选择一个流程 · 右侧箭头定位", -410,80,360,300);
            control.properties.toggleRestriction = "max one";
            control.properties.kling45Exclusive = true;
            const guide = add("Note", "Kling 4.5 Preview · 使用顺序", -410,450,360,245);
            guide.widgets[0].value = "默认仅开启历史查询。选择 01–03 之一生成样片，满意后复制样片 ID 到 04 转正。\n\n05 可找回中断任务。06 可批量筛选。\n\n样片、正片分别计费。转正前请核对 ID 和数量。\n\n切换流程请使用上方开关。";
        }
        for (const i of index ? [index] : [1,2,3,4,5,6]) {
            const y = index ? 0 : (i-1)*960;
            const color = ["","#33648b","#28776c","#28776c","#a56732","#54629b","#54629b"][i];
            const group = new LiteGraph.LGraphGroup("0"+i+"   "+titles[i]);
            app.graph.add(group);
            group.pos = [0,y];
            group.size = [1650,900];
            group.color = color;
            const note = add("Note", "使用说明",35,y+85,385,150);
            note.widgets[0].value = tips[i] + (i<=3 ? "\n\n运行会产生费用。请保留任务 ID 和样片 ID。" : "");
            const n = add(prefix+names[i], "0"+i+"  "+titles[i],455,y+85,i===6?700:560,i===6?760:635);
            if (i<=3) {
                n.widgets.find(w=>w.name==="prompt").value = ["",
                    "日光穿过百叶窗，一只琥珀色玻璃香水瓶立在米白色石台上。微距镜头缓慢推进，光斑沿瓶肩移动，标签清晰，安静无声。",
                    "以 @image_1 为首帧，镜头缓慢向右环绕商品，保持商品轮廓、配色、材质和标签一致，柔和自然光，安静无声。",
                    "从 @image_1 平稳过渡至 @image_2，保持商品细节和背景连贯，运镜匀速，最后停稳，无跳切，安静无声。"][i];
                for (let j=0; j<i-1; j++) {
                    const src = add("LoadImage", j ? "02 尾帧 · @image_2" : "01 首帧 · @image_1",35,y+290+j*310,380,255);
                    src.widgets.find(w=>w.name==="image").value = j ? "kling45_last.png" : "kling45_first.png";
                    connect(src,0,n,j?"last_frame":"first_frame");
                }
            }
            if (i!==6) {
                const preview = add(prefix+"Preview Video","视频预览与保存",1070,y+85,530,405);
                connect(n,0,preview,"video_url");
                const show = (slot,title,x,dy,w,h) => connect(n,slot,add("PreviewAny", title,x,y+dy,w,h),"source");
                show(2,"任务 ID · 用于恢复",1070,550,530,95);
                if (i!==4) show(3,"样片 ID · 仅 480p 可转正",1070,710,530,110);
                show(i===4?3:i===5?6:5,"任务明细 · 用量与计费",455,775,560,100);
            }
            if (!index && i!==6) for (const node of app.graph._nodes) {
                if (node.pos[0]>=0 && node.pos[1]>=y && node.pos[1]<y+900) node.mode=4;
            }
        }
        const exported = await app.graphToPrompt();
        const workflow = exported.workflow;
        workflow.extra.ds = {scale:index?0.7:0.55,offset:index?[35,50]:[470,55]};
        await app.loadGraphData(structuredClone(workflow));
        const check = (await app.graphToPrompt()).output;
        const find = type => app.graph._nodes.find(n => n.type === prefix+type);
        const widget = (n,key) => n.widgets.find(w=>w.name===key);
        if (index===3) {
            const img = find(names[3]);
            const labels = widget(img,"kling4_reference_preview").element.textContent;
            if (!labels.includes("@image_2")) throw Error("Missing image references");
        }
        if (index===6) {
            const h = find(names[6]);
            h.onExecuted({kling_history:[{tasks:[1,2,3].map(i=>({
                id:String(i),draft_id:"d"+i,create_time:Date.now(),expires_at:i===3?1:Date.now()+50000
            }))}]});
            const root = widget(h,"kling_results").element;
            const items = root.querySelectorAll("input");
            if (items.length!==2) throw Error("Expiry filter");
            items.forEach(i=>i.click());
            [...root.querySelectorAll("button")].find(b=>b.textContent.includes("创建转正")).click();
            const draft = find(names[4]);
            if (widget(draft,"draft_id").value!=="d1\nd2") throw Error("Selection");
            const old = window.confirm;
            window.confirm = ()=>true;
            try { draft.widgets.find(w=>w.name.includes("确认转正")).callback(); }
            finally { window.confirm = old; }
            const submission = await app.graphToPrompt();
            const out = submission.output[draft.id];
            if (JSON.stringify(submission.workflow).includes(out.inputs.confirmation)) throw Error("Saved confirmation");
            if (out?.inputs?.confirmation?.length!==32) throw Error("Confirmation widget");
        }
        const targets = Object.values(check).filter(n=>names.includes(n.class_type.slice(prefix.length)) && n.class_type.startsWith(prefix));
        if (targets.length!==1 || targets[0].class_type!==prefix+names[index||6]) throw Error("Invalid active nodes "+JSON.stringify(Object.keys(check)));
        if (index===3 && !targets[0].inputs.last_frame) throw Error("Missing tail");
        if (index===4 && targets[0].inputs.confirmation) throw Error("Unsafe confirmation");
        if (index===0) {
            await new Promise(resolve => setTimeout(resolve, 950));
            const control = app.graph._nodes.find(n=>n.properties.kling45Exclusive);
            if (control.widgets.length!==6) throw Error("Missing groups");
            for (const row of control.widgets) {
                row.toggle(true);
                const active = Object.values((await app.graphToPrompt()).output)
                    .filter(n=>n.class_type.startsWith(prefix+"Kling"));
                if (active.length!==1 || active[0].class_type!==prefix+names[parseInt(row.group.title)])
                    throw Error("Non-exclusive selection " + row.group.title);
            }
        }
        return workflow;
    }, {titles,index});
}

(async()=>{
    const browser = await chromium.launch({headless:true,executablePath:process.env.CHROME});
    try {
        const page = await browser.newPage();
        page.on("pageerror",e=>console.error(e.message.slice(0,180)));
        await page.goto(address);
        await page.waitForFunction(()=>window.LiteGraph?.registered_node_types["Comfyui-Kling-Wrapper Kling 4.5 Draft2Video"]);
        await page.waitForLoadState("networkidle");
        fs.mkdirSync(destination,{recursive:true});
        for (let i=0;i<titles.length;i++) {
            const workflow = await build(page,i);
            console.log(titles[i],workflow.nodes.length);
            fs.writeFileSync(path.join(destination,"0"+i+"_Kling4.5_"+titles[i]+".json"),JSON.stringify(workflow,null,2)+"\n");
        }
    } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
