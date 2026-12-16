"""Explicit paid smoke test. Never dump signed URLs or credentials."""
import argparse
import json
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root.parent.parent)]
from py.api import video_v45 as api
from py.api.video_tasks import submit, wait_task
from py.nodes import _runtime_client


def scene(x):
    img = Image.new("RGB", (768, 512), "#203c60")
    draw = ImageDraw.Draw(img)
    draw.ellipse((x, 70, x+96, 166), fill="#ffce70")
    draw.polygon([(0, 420), (224, 200), (418, 390), (594, 275), (768, 405), (768,512), (0,512)], fill="#127975")
    buf = BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["text", "image", "draft", "resume"])
    parser.add_argument("--id")
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    if args.kind != "resume" and not args.paid:
        parser.error("Creating a billable task requires --paid")
    if args.kind in {"draft", "resume"} and not args.id:
        parser.error("--id required")
    with _runtime_client() as client:
        client.poll_interval = 8
        if args.kind == "resume":
            result = wait_task(client, args.id)
        else:
            payload = api.final(args.id) if args.kind == "draft" else api.generation(
                "Silent animation, no audio. A golden sun glides to the right above teal hills, flat cut paper.",
                duration="3", frames=[scene(140), scene(510)] if args.kind == "image" else None)
            result = submit(client, api.PATHS[args.kind], payload)
        info = api.describe(result.raw)
        print(json.dumps({k: info.get(k) for k in ("task_id", "video_id", "draft_id", "expires_at",
                                                    "duration", "status", "usage", "billing")}))
        assert result.url and info["video_id"]


if __name__ == "__main__":
    main()
