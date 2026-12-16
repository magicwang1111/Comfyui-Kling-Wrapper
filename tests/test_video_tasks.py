import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root.parent.parent)]
from py.api.video_tasks import submit


class Recovery(unittest.TestCase):
    def test_uncertain_post(self):
        client = Mock()
        client.request.side_effect = [TimeoutError(), {"data": [{"id": "t", "external_id": "e"}]},
                                      {"data": [{"id": "t", "status": "succeeded",
                                                 "outputs": [{"type": "video", "url": "v"}]}]}]
        result = submit(client, "/create", {"options": {"external_task_id": "e"}})
        self.assertEqual(result.url, "v")
        self.assertEqual([c.args[0] for c in client.request.call_args_list], ["POST", "GET", "GET"])
        self.assertEqual(client.request.call_args_list[1].kwargs["params"], {"external_task_ids": "e"})


class History(unittest.TestCase):
    def test_history_boundaries(self):
        from py.api.video_history import history
        client = Mock()
        client.request.return_value = {"data": {"result": [{"id": "a"}, {"id": "b"}],
                                                 "has_more": True, "next_cursor": "next"}}
        page = history(client, "succeeded", 500, "cursor", identifiers={"a"})
        self.assertEqual([r["id"] for r in page["tasks"]], ["a"])
        self.assertEqual(page["next_cursor"], "next")
        self.assertNotIn("start_time", client.request.call_args.kwargs["json"])
