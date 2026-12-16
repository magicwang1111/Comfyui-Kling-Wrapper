import base64
from io import BytesIO
from uuid import uuid4

from PIL import Image

from .video_tasks import video_output

MODEL = "kling-4.5-preview"
PATHS = {kind: f"/{kind}-to-video/{MODEL}" for kind in ("text", "image", "draft")}
RATIOS = ["adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16"]
DURATIONS = ["auto", *map(str, range(3, 46))]
MODES = ["director", "precision"]
RESOLUTIONS = ["480p", "1080p"]


def options(watermark=False, callback_url="", external_task_id=""):
    external = external_task_id.strip() or "k45_" + uuid4().hex
    if "," in external or not external.isprintable():
        raise ValueError("external_task_id 不能包含逗号或控制字符")
    result = {"external_task_id": external, "watermark_info": {"enabled": watermark}}
    if callback_url.strip():
        result["callback_url"] = callback_url.strip()
    return result


def frame(raw, index):
    if len(raw) > 30 * 1024 * 1024:
        raise ValueError("单张图片不能超过 30 MB")
    with Image.open(BytesIO(raw)) as image:
        w, h = image.size
        if image.format not in {"JPEG", "PNG"} or getattr(image, "is_animated", False):
            raise ValueError("请使用单张 JPEG 或 PNG")
        if min(w, h) < 300 or not 0.4 <= w / h <= 2.5:
            raise ValueError(f"图片 {w}×{h} 不符合要求，宽高至少 300，比例 2:5 至 5:2")
        image.verify()
    return {"type": ("first_frame", "last_frame")[index], "id": f"image_{index+1}",
            "url": base64.b64encode(raw).decode("ascii")}


def generation(prompt, resolution="480p", duration="5", prompt_mode="director",
               aspect_ratio=None, frames=None, **kwargs):
    if not prompt.strip():
        raise ValueError("请输入提示词")
    english = sum(c.isascii() for c in prompt)
    if english * 22 + (len(prompt) - english) * 52 > 52000 * 22:
        raise ValueError("提示词过长，英文最多 52000 字符，非英文最多 22000 字符，混合按比例计算")
    if resolution not in RESOLUTIONS or prompt_mode not in MODES or str(duration) not in DURATIONS:
        raise ValueError("请检查分辨率、提示词模式和时长（auto 或 3–45 秒）")
    settings = {"resolution": resolution, "prompt_mode": prompt_mode}
    if duration != "auto":
        settings["duration"] = int(duration)
    payload = {"settings": settings, "options": options(**kwargs)}
    if frames is None:
        if aspect_ratio is not None and aspect_ratio not in RATIOS:
            raise ValueError("不支持的画面比例")
        settings["aspect_ratio"] = aspect_ratio or "adaptive"
        payload["prompt"] = prompt
    else:
        if aspect_ratio is not None or len(frames) not in (1, 2) or not frames[0]:
            raise ValueError("首帧必填，尾帧可选，不接受画面比例")
        payload["contents"] = [{"type": "prompt", "text": prompt},
                               *(frame(raw, i) for i, raw in enumerate(frames))]
    return payload


def final(draft_id, **kwargs):
    if not draft_id.strip():
        raise ValueError("请输入 480p 样片的 draft_id")
    return {"draft_id": draft_id.strip(), "settings": {"resolution": "1080p"}, "options": options(**kwargs)}


def describe(task, resolution=None):
    video = video_output(task)
    expires = video.get("expires_at")
    draft = task.get("status") == "succeeded" and (resolution == "480p" or (not resolution and expires))
    return {**task, "video_id": str(video.get("id") or ""), "task_id": str(task["id"]),
            "draft_id": str(video.get("id") or "") if draft else "",
            "expires_at": expires if draft else None, "duration": video.get("duration"),
            "resolution": resolution or ("480p" if draft else None)}
