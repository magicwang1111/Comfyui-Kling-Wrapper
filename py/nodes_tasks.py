from .api.capabilities import NODE_CATEGORY
from .api.video_tasks import query, wait_task
from .nodes import _runtime_client
from .nodes_v45 import interrupt, outputs


class KlingVideoTaskQuery:
    CATEGORY = NODE_CATEGORY + "/Tasks"
    FUNCTION = "lookup"
    RETURN_NAMES = ("url", "video_id", "task_id", "draft_id", "status", "expires_at", "info_json")
    RETURN_TYPES = ("STRING",) * len(RETURN_NAMES)

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"query_type": (["task_id", "external_task_id"],),
                             "identifier": ("STRING", {"default": ""}),
                             "wait_until_done": ("BOOLEAN", {"default": True})}}

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def lookup(self, query_type, identifier, wait_until_done=True):
        interrupt()
        with _runtime_client() as client:
            task = query(client, identifier, external=query_type == "external_task_id")
            if wait_until_done and task["status"] in {"submitted", "processing"}:
                task = wait_task(client, task["id"], interrupt).raw
        result = outputs(task)
        return {"ui": {"kling_ids": [task["id"]]}, "result": (*result[:4], task["status"], *result[4:])}


class KlingVideoHistory:
    CATEGORY = NODE_CATEGORY + "/Tasks"
    FUNCTION = "list_tasks"
    RETURN_NAMES = ("history_json", "next_cursor")
    RETURN_TYPES = ("STRING", "STRING")
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "status": (["all", "succeeded", "processing", "submitted", "failed"],),
            "days": ("INT", {"default": 30, "min": 1, "max": 30}),
            "limit": ("INT", {"default": 100, "min": 1, "max": 500}),
            "cursor": ("STRING", {"default": ""}),
            "task_ids": ("STRING", {"default": "", "tooltip": "逗号分隔，浏览器自动补入本机任务"}),
        }}

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def list_tasks(self, status, days, limit, cursor, task_ids):
        import json
        from pathlib import Path
        from comfy.cli_args import args
        from .api.video_history import history
        shared = args.multi_user or (Path(__file__).resolve().parents[2] / "ComfyUI-Account-Manager").is_dir()
        ids = {v.strip() for v in task_ids.split(",") if v.strip()}
        if shared and not ids:
            page = {"tasks": [], "next_cursor": "", "notice": "共享环境仅显示本机记录，请先生成视频或填写自己的任务 ID"}
        else:
            with _runtime_client() as client:
                page = history(client, status, limit, cursor, days, ids or None)
        return {"ui": {"kling_history": [page]},
                "result": (json.dumps(page, ensure_ascii=False), page["next_cursor"] or "")}
