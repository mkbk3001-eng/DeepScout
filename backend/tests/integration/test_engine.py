import os
import sqlite3
import unittest
from unittest.mock import patch

import backend.app.services.research as engine
from backend.app.tools.search import clean_url


def fake(jobs, notify):
    groups = []
    for j in jobs:
        term = j["term"]
        n = 2 if j["query"] != term else 1
        items = [
            dict(
                title=term,
                body=term + " material",
                kind="test",
                url="https://example.org/" + str(i),
            )
            for i in range(n)
        ]
        groups.append(dict(**j, provider="test", items=items, failed=False))
    return groups


class EngineTests(unittest.TestCase):
    def setUp(self):
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(conn.close)
        for p in [
            patch("backend.app.services.research.sqlite3.connect", return_value=conn),
            patch("backend.app.services.research.closing", side_effect=lambda x: x),
            patch("backend.app.services.research.dispatch", side_effect=fake),
        ]:
            p.start()
            self.addCleanup(p.stop)

    def begin(self):
        return engine.command(dict(op="start", q="python", source="web", terms="python"))

    def advance(self, s, **kwargs):
        return engine.command(dict(op="next", id=s["id"], revision=s["revision"], **kwargs))

    def test_resume(self):
        s = self.begin()
        self.assertEqual(s["next"], "collect")
        self.assertEqual(engine.command(dict(op="open", id=s["id"]))["revision"], s["revision"])
        self.assertEqual(self.advance(s, terms="asyncio")["terms"], ["asyncio"])

    def test_stale(self):
        s = self.begin()
        self.advance(s)
        with self.assertRaises(ValueError):
            self.advance(s)

    def test_reflection(self):
        s = self.begin()
        for step in ["collect", "check", "extend", "check", "write"]:
            self.assertEqual(s["next"], step)
            s = self.advance(s)
        self.assertEqual(s["next"], "")
        self.assertEqual(s["round"], 1)
        self.assertEqual(len(s["refs"]), 2)
        self.assertEqual(s["gaps"], [])
        self.assertIn("[1]", s["answer"])

    def test_no_evidence(self):
        def fail(jobs, emit):
            return [dict(**j, items=[], provider="failed", failed=True) for j in jobs]

        with patch("backend.app.services.research.dispatch", side_effect=fail):
            s = self.begin()
            for i in range(5):
                s = self.advance(s)
            self.assertIn("暂不生成", s["answer"])
            self.assertEqual(s["round"], 1)
            self.assertEqual(len(s["warnings"]), 2)

    def test_invalid_scheme(self):
        self.assertEqual(clean_url("javascript:alert(1)"), "")
        self.assertEqual(clean_url("https://a.com/x#ref"), "https://a.com/x")

    def test_related(self):
        self.assertFalse(
            engine.relevant(
                "Python asyncio documentation", dict(title="gunicorn", body="event loop")
            )
        )
        self.assertTrue(engine.relevant("异步编程", dict(title="Python 异步编程", body="")))

    def test_source_modes(self):
        self.assertEqual(len(engine.SOURCES["both"]), 2)
        with self.assertRaises(ValueError):
            engine.command(dict(op="start", q="different", source="demo"))

    @patch.dict(os.environ, DEEPSEEK_API_KEY="")
    def test_no_key(self):
        with self.assertRaises(ValueError):
            engine.command(dict(op="start", q="python", source="web", ai=True))

    def test_demo(self):
        state = engine.command(dict(op="start", q=engine.TOPIC, source="demo"))
        for stage in ["collect", "check", "write"]:
            self.assertEqual(state["next"], stage)
            state = self.advance(state)
        self.assertFalse(state["next"])
        self.assertEqual(state["round"], 0)
