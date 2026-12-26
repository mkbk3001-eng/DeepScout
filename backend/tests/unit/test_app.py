import unittest
from unittest.mock import patch

import backend.app.legacy.application as app


class TestApp(unittest.TestCase):
    def test_sample(self):
        self.assertEqual(len(app.action(dict(q=app.TOPIC, terms="test"))["refs"]), 3)

    def test_dedup(self):
        with patch.object(app, "search", return_value=[("A", "B", "https://doi.org/test")]):
            r = app.action(dict(q="test", terms="a\nb", online=True))
            self.assertEqual(len(r["refs"]), 1)

    def test_unrelated(self):
        with self.assertRaises(ValueError):
            app.action(dict(q="x", terms="y"))
