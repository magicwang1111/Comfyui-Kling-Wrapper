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
        return (*result[:4], task["status"], *result[4:])
