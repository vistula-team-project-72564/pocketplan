import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from demo import seed_demo
from main import app


class DemoTest(unittest.TestCase):
    def test_seeded_month_after_restart(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
            os.environ, DB_PATH=folder + "/demo.db", SECURE_COOKIE="0"
        ):
            account = seed_demo()
            with TestClient(app, headers={"X-Plan": "1"}) as client:
                self.assertEqual(client.get("/api/month/2026-12").status_code, 401)
                self.assertEqual(client.post("/api/login", json=account).status_code, 200)
                month = client.get("/api/month/2026-12").json()
                self.assertEqual(len(month["expenses"]), 4)
                self.assertEqual(month["budget"], 200000)
                self.assertEqual(sum(month["totals"].values()), 120000)
                self.assertEqual(client.get("/api/month/2027-01").json()["expenses"], [])
