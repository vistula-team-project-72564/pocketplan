import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from main import app

HEADERS = {"X-Plan": "1"}
USER = {"username": "student", "password": "for-tests-only"}
ROW = {"title": "Lunch", "day": "2026-12-01", "category": "Food", "cents": 2350}
MONTH = "/api/month/2026-12"


class ApiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, DB_PATH=tmp.name + "/test.db", SECURE_COOKIE="0")
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app, headers=HEADERS)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.assertEqual(self.client.post("/api/register", json=USER).status_code, 201)

    def add(self):
        r = self.client.post("/api/expenses", json=ROW)
        self.assertEqual(r.status_code, 201)
        return "/api/expenses/" + str(r.json()["id"])

    def test_crud_and_aggregation(self):
        c = self.client
        url = self.add()
        self.add()
        self.assertEqual(c.get(MONTH).json()["totals"], {"Food": 4700})
        self.assertEqual(c.put(url, json=dict(ROW, day="2027-01-02")).status_code, 200)
        self.assertEqual(c.get(MONTH).json()["totals"], {"Food": 2350})
        self.assertEqual(c.delete(url).status_code, 204)
        self.assertEqual(c.delete(url).status_code, 404)
        self.assertFalse(c.get("/api/month/2027-01").json()["expenses"])

    def test_health_category(self):
        row = dict(ROW, title="Pharmacy", category="Health", cents=2500)
        response = self.client.post("/api/expenses", json=row)
        self.assertEqual(response.status_code, 201)
        totals = self.client.get(MONTH).json()["totals"]
        self.assertEqual(totals["Health"], 2500)

    def test_isolation(self):
        c = self.client
        url = self.add()
        c.post("/api/register", json=dict(USER, username="second"))
        self.assertFalse(c.get(MONTH).json()["expenses"])
        self.assertEqual(c.put(url, json=ROW).status_code, 404)
        self.assertEqual(c.delete(url).status_code, 404)

    def test_budget_upsert(self):
        for cents in (100, 250):
            self.client.put("/api/budgets/2026-12", json={"cents": cents})
            self.assertEqual(self.client.get(MONTH).json()["budget"], cents)
        self.assertEqual(self.client.get("/api/month/2026-11").json()["budget"], 0)

    def test_bad_inputs(self):
        for change in (
            dict(cents=-1),
            dict(cents=1.5),
            dict(title="  "),
            dict(day="2026-02-29"),
            dict(category="Unknown"),
            dict(owner=3),
            dict(day=0),
        ):
            self.assertEqual(
                self.client.post("/api/expenses", json=ROW | change).status_code, 422
            )
        self.assertEqual(self.client.get("/api/month/2026-13").status_code, 422)

    def test_auth(self):
        c = self.client
        self.assertEqual(c.post("/api/register", json=USER).status_code, 409)
        token = c.cookies["sid"]
        c.post("/api/logout")
        c.cookies.set("sid", token)
        self.assertEqual(c.get(MONTH).status_code, 401)
        c.cookies.clear()
        self.assertEqual(
            c.post(
                "/api/login", json=dict(USER, password="wrong-password")
            ).status_code,
            401,
        )
        self.assertEqual(c.post("/api/login", json=USER).status_code, 200)
        self.assertEqual(c.get(MONTH).status_code, 200)

    def test_missing_header(self):
        self.client.headers.pop("X-Plan")
        self.assertEqual(self.client.post("/api/expenses", json=ROW).status_code, 403)

    def test_reopen_database(self):
        self.add()
        with TestClient(app, headers=HEADERS) as other:
            other.post("/api/login", json=USER)
            self.assertEqual(other.get(MONTH).json()["expenses"][0]["title"], "Lunch")
