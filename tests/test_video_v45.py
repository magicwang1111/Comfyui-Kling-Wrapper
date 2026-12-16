import sys
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root.parent.parent)]
from py.api import video_v45 as api


def picture(size=(300, 300)):
    buf = BytesIO()
    Image.new("RGB", size).save(buf, "PNG")
    return buf.getvalue()


class Payload(unittest.TestCase):
    def test_text(self):
        self.assertNotIn("duration", api.generation("x", duration="auto")["settings"])
        self.assertEqual(api.generation("x", duration="45")["settings"]["duration"], 45)
        api.generation("a"*26000+"中"*11000)
        for args in ({"duration": 46}, {"duration": 2}, {"resolution": "720p"}, {"prompt_mode": "unknown"}):
            with self.assertRaises(ValueError):
                api.generation("x", **args)
        with self.assertRaises(ValueError):
            api.generation("a"*26001+"中"*11000)

    def test_frames(self):
        p = api.generation("x", frames=[picture(), picture((750, 300))])
        self.assertNotIn("aspect_ratio", p["settings"])
        self.assertEqual([c["type"] for c in p["contents"]], ["prompt", "first_frame", "last_frame"])
        for frames in ([], [picture((299,300))], [picture((751,300))], [picture()]*3):
            with self.assertRaises(ValueError):
                api.generation("x", frames=frames)

    def test_draft(self):
        self.assertEqual(set(api.final("v")), {"draft_id", "settings", "options"})
        t = {"id": "t", "status": "succeeded", "outputs": [{"id": "v", "type": "video", "expires_at": 100}]}
        self.assertEqual(api.describe(t)["draft_id"], "v")
        self.assertEqual(api.describe(t, "1080p")["draft_id"], "")


class Confirmation(unittest.TestCase):
    def test_once(self):
        from tempfile import TemporaryDirectory
        from py.api.draft_confirm import claim
        with TemporaryDirectory() as directory:
            claim(directory, "a"*32)
            for invalid in ("a"*32, "", "test"):
                with self.assertRaises(ValueError):
                    claim(directory, invalid)


class Batch(unittest.TestCase):
    def test_batch(self):
        from unittest.mock import patch
        from py import nodes_v45
        node = nodes_v45.Kling45Draft2Video()
        with patch("py.api.draft_confirm.claim") as claim, patch.object(nodes_v45, "run") as run:
            with self.assertRaises(ValueError):
                node.generate("v1\nv1", "")
            claim.assert_not_called()
            run.side_effect = [("a", "b", i, "", "", "{}") for i in ("1", "2")]
            result = node.generate("v1\nv2", "a"*32)
            self.assertEqual(result["result"][2], ["1", "2"])
            claim.assert_called_once()
            self.assertEqual(len({c.args[1]["options"]["external_task_id"] for c in run.call_args_list}), 2)
