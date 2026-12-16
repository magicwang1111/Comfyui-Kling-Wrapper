import json
from pathlib import Path

import comfy.model_management
from .api import video_v45 as api
from .api.capabilities import NODE_CATEGORY
from .api.video_tasks import submit, video_output
from .image_files import original_image_files, required_image_inputs
from .nodes import _runtime_client, _tensor2images, _encode_image

CATEGORY = NODE_CATEGORY + "/Kling 4.5 Preview"
OUTPUTS = ("url", "video_id", "task_id", "draft_id", "expires_at", "info_json")
interrupt = comfy.model_management.throw_exception_if_processing_interrupted


def optional_inputs():
    return {"watermark": ("BOOLEAN", {"default": False}),
            "callback_url": ("STRING", {"default": ""}),
            "external_task_id": ("STRING", {"default": "", "tooltip": "留空自动生成，手填须全账户唯一。"})}


def outputs(task, resolution=None):
    info = api.describe(task, resolution)
    if resolution:
        info["model"] = api.MODEL
    return (video_output(task).get("url") or "", info["video_id"], info["task_id"],
            info["draft_id"], str(info["expires_at"] or ""), json.dumps(info, ensure_ascii=False))


def recorded(result):
    return {"ui": {"kling_ids": [result[2]]}, "result": result}


def run(kind, payload):
    with _runtime_client() as client:
        result = submit(client, api.PATHS[kind], payload, interrupt)
    return outputs(result.raw, payload["settings"]["resolution"])


class Kling45Text2Video:
    CATEGORY = CATEGORY
    RETURN_NAMES = OUTPUTS
    RETURN_TYPES = ("STRING",) * len(OUTPUTS)
    FUNCTION = "generate"

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "prompt": ("STRING", {"multiline": True}),
            "resolution": (api.RESOLUTIONS, {"default": "480p"}),
            "duration": (api.DURATIONS, {"default": "5", "tooltip": "auto 按提示词选择，未指定时为 30 秒"}),
            "prompt_mode": (api.MODES, {"tooltip": "precision 仅企业白名单可用"}),
            "aspect_ratio": (api.RATIOS,),
        }, "optional": optional_inputs()}

    def generate(self, **kwargs):
        return recorded(run("text", api.generation(**kwargs)))


def read_frame(name, tensor, dynprompt, unique_id):
    if tensor is None:
        paths = original_image_files(dynprompt, unique_id, name)
        if not paths:
            raise ValueError(f"{name} 无法读取，请检查图片并重新运行")
        if len(paths) != 1:
            raise ValueError(f"{name} 只接受单张图片")
        path = Path(paths[0])
        if path.stat().st_size > 30 * 1024 * 1024:
            raise ValueError("图片超过 30 MB")
        return path.read_bytes()
    if len(tensor) != 1:
        raise ValueError(f"{name} 只接受单张图片")
    return _encode_image(_tensor2images(tensor)[0].convert("RGB"))


class Kling45Image2Video(Kling45Text2Video):
    @classmethod
    def INPUT_TYPES(cls):
        fields = super().INPUT_TYPES()
        del fields["required"]["aspect_ratio"]
        fields["required"]["first_frame"] = ("IMAGE", {"lazy": True, "tooltip": "@image_1"})
        fields["optional"]["last_frame"] = ("IMAGE", {"lazy": True, "tooltip": "@image_2"})
        fields["hidden"] = {"dynprompt": "DYNPROMPT", "unique_id": "UNIQUE_ID"}
        return fields

    def check_lazy_status(self, dynprompt=None, unique_id=None, **kwargs):
        return required_image_inputs(dynprompt, unique_id, {
            k: v for k, v in kwargs.items() if k in {"first_frame", "last_frame"}})

    def generate(self, first_frame=None, last_frame=None, dynprompt=None, unique_id=None, **kwargs):
        frames = [read_frame("first_frame", first_frame, dynprompt, unique_id)]
        if last_frame is not None or (dynprompt and "last_frame" in dynprompt.get_node(unique_id)["inputs"]):
            frames.append(read_frame("last_frame", last_frame, dynprompt, unique_id))
        return recorded(run("image", api.generation(frames=frames, **kwargs)))


class Kling45Draft2Video:
    CATEGORY = CATEGORY
    RETURN_NAMES = ("url", "video_id", "task_id", "info_json")
    RETURN_TYPES = ("STRING",) * 4
    OUTPUT_IS_LIST = (True,) * 4
    FUNCTION = "generate"

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "draft_id": ("STRING", {"multiline": True, "tooltip": "每行一个样片 ID，14 天内有效，每份独立计费"}),
            "confirmation": ("STRING", {"default": "", "tooltip": "点击确认按钮生成一次性确认码"}),
        }, "optional": optional_inputs()}

    def generate(self, draft_id, confirmation, **kwargs):
        import folder_paths
        from .api.draft_confirm import claim
        ids = [v.strip() for v in draft_id.splitlines() if v.strip()]
        if not ids or len(set(ids)) != len(ids) or any("," in v for v in ids):
            raise ValueError("请每行填写一个不同的样片 ID")
        if len(ids) > 1 and kwargs.get("external_task_id", "").strip():
            raise ValueError("批量转正请留空 external_task_id，每项自动生成独立 ID")
        jobs = [api.final(v, **kwargs) for v in ids]
        interrupt()
        claim(folder_paths.get_user_directory(), confirmation)
        results = []
        for job in jobs:
            try:
                url, video, task, _, _, info = run("draft", job)
            except Exception:
                print(f"[Kling] 已完成任务 {[row[2] for row in results]}，停止于样片 {job['draft_id']}")
                raise
            results.append((url, video, task, info))
        columns = tuple(map(list, zip(*results)))
        return {"ui": {"kling_ids": columns[2]}, "result": columns}
