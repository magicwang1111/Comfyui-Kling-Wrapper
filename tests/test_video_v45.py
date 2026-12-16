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


class Batch(unittest.TestCase):
    def test_direct(self):
        from unittest.mock import patch
        from py import nodes_v45
        node = nodes_v45.Kling45Draft2Video()
        self.assertEqual(list(node.INPUT_TYPES()["required"]), ["draft_id"])
        with patch.object(nodes_v45, "run", return_value=("u", "v", "t", "", "", "{}")) as run:
            with self.assertRaises(ValueError):
                node.generate("  ")
            run.assert_not_called()
            node.generate(draft_id="v1")
            run.assert_called_once()
            self.assertEqual(run.call_args.args[1]["draft_id"], "v1")

    def test_batch(self):
        from unittest.mock import patch
        from py import nodes_v45
        node = nodes_v45.Kling45Draft2Video()
        with patch.object(nodes_v45, "run") as run:
            with self.assertRaises(ValueError):
                node.generate("v1\nv1")
            run.assert_not_called()
            run.side_effect = [("a", "b", i, "", "", "{}") for i in ("1", "2")]
            result = node.generate("v1\nv2")
            self.assertEqual(result["result"][2], ["1", "2"])
            self.assertEqual(len({c.args[1]["options"]["external_task_id"] for c in run.call_args_list}), 2)


class NodeTests(unittest.TestCase):
    def test_registered_and_tensor_path(self):
        import torch
        from unittest.mock import patch
        from py import NODE_CLASS_MAPPINGS, nodes_v45
        node = NODE_CLASS_MAPPINGS["Comfyui-Kling-Wrapper Kling 4.5 Image2Video"]()
        tensor = torch.zeros(1, 300, 320, 3)
        with patch.object(nodes_v45, "run", return_value=("url", "v", "t", "v", "123", "{}")) as run:
            result = node.generate(prompt="test", first_frame=tensor)
            self.assertEqual(result["ui"]["kling_ids"], ["t"])
            self.assertEqual(run.call_args.args[1]["contents"][1]["id"], "image_1")
            with self.assertRaises(ValueError):
                node.generate(prompt="test", first_frame=tensor.expand(2,-1,-1,-1))
            run.assert_called_once()

    def test_file_path_and_status(self):
        from unittest.mock import patch
        import tempfile
        from py import nodes_v45
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.png"
            path.write_bytes(picture())
            with patch.object(nodes_v45, "original_image_files", return_value=[path]):
                self.assertEqual(nodes_v45.read_frame("first_frame", None, None, None), picture())
        task = {"status": "succeeded", "id": "t", "outputs": [{"type": "video", "url": "url",
                "id": "v", "expires_at": 123}], "billing": [{"amount": "0.90"}]}
        result = nodes_v45.outputs(task, "480p")
        self.assertEqual(result[:5], ("url","v","t","v","123"))
        self.assertIn("0.90", result[-1])
