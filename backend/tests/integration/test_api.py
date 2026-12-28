import json
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.app.api.v1.routes as api


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.api, base_url="http://127.0.0.1")
        self.addCleanup(self.client.close)

    def test_contract(self):
        self.assertEqual(self.client.get("/health").json()["service"], "DeepScout")
        self.assertIn("/api/jobs", self.client.get("/openapi.json").json()["paths"])
        for url in ("/", "/docs"):
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_boundary(self):
        post = self.client.post
        self.assertEqual(post("/api/jobs", json={"q": " "}).status_code, 422)
        self.assertEqual(post("/api/jobs", content="bad").status_code, 415)
        self.assertEqual(
            post("/api/jobs", json={}, headers={"origin": "http://example.org"}).status_code, 403
        )
        self.assertEqual(
            self.client.get("/health", headers={"host": "example.org"}).status_code, 400
        )

    def frames(self, url, data):
        r = self.client.post(url, json=data)
        self.assertTrue(r.headers["content-type"].startswith("text/event-stream"))
        return [json.loads(line[5:]) for line in r.text.splitlines() if line.startswith("data:")]

    def test_offline_flow(self):
        db = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(db.close)
        with (
            patch("sqlite3.connect", return_value=db),
            patch("backend.app.services.research.closing", side_effect=lambda x: x),
        ):
            job = self.frames("/api/jobs", {"q": api.app.TOPIC})[-1]["result"]
            url = "/api/jobs/" + job["id"]
            self.assertEqual(self.client.get(url).json()["revision"], job["revision"])
            self.assertEqual(self.frames(url + "/next", {"revision": "old"})[-1]["stage"], "错误")
            step = self.frames(url + "/next", {"revision": job["revision"]})[-1]["result"]
            self.assertNotEqual(step["revision"], job["revision"])
            # A second tab retries the same request after the first one succeeded.
            replay = self.frames(url + "/next", {"revision": job["revision"]})
            self.assertEqual(replay[-1]["stage"], "错误")
            checkpoint = self.client.get(url).json()
            self.assertEqual(checkpoint["revision"], step["revision"])
            self.assertEqual(checkpoint["next"], step["next"])
