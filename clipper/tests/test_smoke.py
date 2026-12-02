#!/usr/bin/env python3
"""Smoke tests — no FFmpeg render, safe for CI."""

import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

CLIPPER_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CLIPPER_DIR))

from config import SUPPORTED_FORMATS  # noqa: E402
from db import ClipperDB, ClipJob  # noqa: E402
from service import ClipperServiceHandler  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_sixteen_by_nine_is_landscape(self):
        width, height = SUPPORTED_FORMATS["16:9"]
        self.assertGreater(width, height)
        self.assertEqual((width, height), (1920, 1080))


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        os.environ["WISE2_DATA_ROOT"] = str(Path("/tmp/wise2-clipper-db-test"))
        import importlib
        import config
        import db

        importlib.reload(config)
        importlib.reload(db)
        self.db = db.ClipperDB(db_path=config.DATABASE_PATH)

    def test_create_and_list_job(self):
        job = ClipJob(id="test-job-1", source_file="/dev/null")
        self.db.create_job(job)
        jobs = self.db.list_jobs(limit=5)
        self.assertTrue(any(j.id == "test-job-1" for j in jobs))
        self.db.delete_job("test-job-1")


class HttpHealthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("WISE2_DATA_ROOT", "/tmp/wise2-clipper-http-test")
        import importlib
        import config
        import db
        import service

        importlib.reload(config)
        importlib.reload(db)
        importlib.reload(service)

        cls.db = db.ClipperDB()
        ClipperServiceHandler.db = cls.db
        ClipperServiceHandler.processor = None
        ClipperServiceHandler.hermes = None

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), ClipperServiceHandler)
        cls.host, cls.port = cls.server.server_address
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_health_endpoint(self):
        url = f"http://127.0.0.1:{self.port}/api/clipper/health"
        with urllib.request.urlopen(url, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode())
            self.assertEqual(body["status"], "ok")
            self.assertEqual(body["service"], "wise2-clipper")

    def test_dashboard_paths(self):
        for path in ("/", "/clipper", "/clipper/"):
            url = f"http://127.0.0.1:{self.port}{path}"
            with urllib.request.urlopen(url, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode()
                self.assertIn("WISE² Clipper", html)

    def test_unknown_route_404(self):
        url = f"http://127.0.0.1:{self.port}/nope"
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(url, timeout=5)
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()