from .video_tasks import data
from .video_v45 import describe


def history(client, status, limit, cursor="", days=30, identifiers=None):
    import time
    if not 1 <= limit <= 500 or not 1 <= days <= 30:
        raise ValueError("每页 1–500 条，查询最近 1–30 天")
    body = {"limit": limit, "filters": [{"key": "product_type", "values": ["video"]}]}
    if status != "all":
        body["filters"].append({"key": "status", "values": [status]})
    if cursor:
        body["cursor"] = cursor
    else:
        now = int(time.time() * 1000)
        body.update(start_time=str(now - days * 86400000), end_time=str(now))
    result = data(client.request("POST", "/tasks", json=body))
    rows = [describe(row) for row in result["result"]
            if identifiers is None or row["id"] in identifiers]
    return {"tasks": rows, "next_cursor": result.get("next_cursor") if result.get("has_more") else ""}
