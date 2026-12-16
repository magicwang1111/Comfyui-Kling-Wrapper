"""Official asynchronous video tasks shared by Kling 4.x."""
import time

from .exceptions import KLingAPIError
from .providers.base import VideoGenerationResult


def data(response):
    if response.get("code", 0) not in (0, "0"):
        raise RuntimeError(f"Kling {response.get('request_id')}: {response.get('message')}")
    return response.get("data")


def query(client, identifier, external=False):
    identifier = identifier.strip()
    if not identifier or "," in identifier:
        raise ValueError("请输入一个任务 ID")
    key = "external_task_ids" if external else "task_ids"
    field = "external_id" if external else "id"
    records = data(client.request("GET", "/tasks", params={key: identifier}))
    matches = [row for row in records or [] if row.get(field) == identifier]
    if len(matches) != 1:
        raise RuntimeError(f"Kling task {identifier} missing or ambiguous")
    return matches[0]


def video_output(task):
    return next((v for v in task.get("outputs") or [] if v.get("type") == "video"), {})


def wait_task(client, task_id, interrupt_check=None, max_wait_seconds=3600):
    deadline = time.monotonic() + max_wait_seconds
    while time.monotonic() < deadline:
        if interrupt_check:
            interrupt_check()
        try:
            task = query(client, task_id)
        except Exception as exc:
            raise RuntimeError(f"Kling task {task_id} query failed; query before resubmitting: {exc}") from exc
        status = task.get("status")
        if status == "succeeded":
            video = video_output(task)
            if not video.get("url"):
                raise RuntimeError(f"Kling task {task_id} returned no video URL.")
            return VideoGenerationResult(url=video["url"], video_id=str(video.get("id") or ""),
                                         task_id=task_id, raw=task)
        if status == "failed":
            raise RuntimeError(f"Kling task {task_id} failed: {task.get('message') or 'Unknown error'}")
        if status not in {"submitted", "processing"}:
            raise RuntimeError(f"Kling task {task_id} returned unknown status: {status}")
        time.sleep(client.poll_interval)
    raise TimeoutError(f"Kling task {task_id} still pending; query before resubmitting.")


def submit(client, path, payload, interrupt_check=None, max_wait_seconds=3600):
    if interrupt_check:
        interrupt_check()
    external = payload.get("options", {}).get("external_task_id")
    if external:
        print(f"[Kling] external_task_id={external}")
    try:
        created = data(client.request("POST", path, json=payload))
        if not isinstance(created, dict) or not created.get("id"):
            raise ValueError("Missing task ID")
    except (OSError, ValueError, KLingAPIError) as exc:
        if isinstance(exc, KLingAPIError) and (exc.status_code or 0) < 500 and exc.code:
            raise
        if not external:
            raise
        try:
            created = query(client, external, external=True)
            if not created.get("id"):
                raise ValueError("Missing task ID")
        except Exception as lookup:
            raise RuntimeError(f"提交结果未知，请先按 external_task_id={external} 查询，勿重复提交。{exc}") from lookup
    task_id = str(created["id"])
    print(f"[Kling] task_id={task_id}，中断本地等待不会取消云端任务")
    return wait_task(client, task_id, interrupt_check, max_wait_seconds)
