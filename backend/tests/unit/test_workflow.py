import os
import unittest
from unittest.mock import patch

import backend.app.legacy.workflow as w


def source(body="text", suffix="A"):
    return dict(title="title", body=body, url="https://doi.org/10.0000/" + suffix, year=2024)


class ResearchTests(unittest.TestCase):
    def execute(self, **data):
        self.events = []

        def log(stage, msg, **kw):
            self.events.append(stage)

        return w.run(dict(q=w.TOPIC, **data), log)

    def test_events(self):
        r = self.execute()
        self.assertEqual(len(r["refs"]), 3)
        self.assertEqual(self.events[-2:], ["审核", "写作"])

    @patch("backend.app.legacy.workflow.search")
    def test_plan_only(self, search):
        self.assertEqual(len(self.execute(online=True, planOnly=True)["terms"]), 3)
        search.assert_not_called()

    @patch(
        "backend.app.legacy.workflow.search",
        side_effect=lambda t: [source("", t)] if t == "A" else [source("real", t)],
    )
    def test_richer_duplicate(self, _):
        r = self.execute(online=True, terms="A\na")
        self.assertEqual(len(r["refs"]), 1)
        self.assertEqual(r["refs"][0]["body"], "real")
        self.assertEqual(r["refs"][0]["terms"], ["A", "a"])

    def test_partial_failure(self):
        def lookup(t):
            if t == "x":
                raise TimeoutError()
            return [source("")]

        with patch("backend.app.legacy.workflow.search", side_effect=lookup):
            r = self.execute(online=True, terms="x\ny")
            self.assertTrue(r["warnings"])
            self.assertFalse(r["refs"][0]["selected"])
            self.assertIn("暂不生成", r["answer"])

    @patch("backend.app.legacy.workflow.search", return_value=[])
    def test_empty(self, _):
        with self.assertRaises(ValueError):
            self.execute(online=True)

    @patch.dict(os.environ, DEEPSEEK_API_KEY="mock")
    @patch("backend.app.legacy.workflow.search", return_value=[source()])
    @patch(
        "backend.app.agents.roles.call",
        side_effect=[("a\nb\nc", 3), ('{"ids":[1,8],"limits":"test"}', 6), ("ok [1]", 4)],
    )
    def test_model_roles(self, call, _):
        r = self.execute(online=True, ai=True)
        self.assertEqual(r["tokens"], 13)
        self.assertEqual(r["answer"], "ok [1]")
        self.assertEqual(call.call_count, 3)

    @patch.dict(os.environ, DEEPSEEK_API_KEY="mock")
    @patch(
        "backend.app.agents.roles.call",
        side_effect=[('{"ids":[1],"limits":"test"}', 6), ("wrong [99]", 4)],
    )
    def test_invalid_citation(self, _):
        r = self.execute(ai=True)
        self.assertNotIn("[99]", r["answer"])
        self.assertTrue(r["warnings"])

    def test_limits(self):
        with self.assertRaises(ValueError):
            self.execute(online=True, terms="1\n2\n3\n4\n5")

    @patch.dict(os.environ, DEEPSEEK_API_KEY="")
    def test_no_key(self):
        with self.assertRaises(ValueError):
            self.execute(ai=True)

    @patch("backend.app.tools.papers.time.sleep")
    @patch("backend.app.tools.papers.urlopen", side_effect=TimeoutError)
    def test_retry(self, request, _):
        with self.assertRaises(TimeoutError):
            w.search("test")
        self.assertEqual(request.call_count, 3)
