"""Start an isolated, disposable PocketPlan demonstration on loopback."""
import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from fastapi.testclient import TestClient

from main import app


def seed_demo():
    """Exercise the same HTTP handlers as the UI before starting the server."""
    credentials = {"username": "student_demo", "password": secrets.token_urlsafe(12)}
    with TestClient(app, headers={"X-Plan": "1"}) as client:
        client.post("/api/register", json=credentials).raise_for_status()
        client.put("/api/budgets/2026-12", json={"cents": 200000}).raise_for_status()
        for day, title, category, cents in [
            ("01", "Dorm rent", "Housing", 95000),
            ("04", "Transit pass", "Travel", 5500),
            ("09", "Groceries", "Food", 14500),
            ("15", "Course book", "Study", 5000),
        ]:
            expense = dict(day="2026-12-" + day, title=title, category=category, cents=cents)
            client.post("/api/expenses", json=expense).raise_for_status()
        client.post("/api/logout").raise_for_status()
    return credentials


if __name__ == "__main__":
    with TemporaryDirectory(prefix="pocketplan-") as folder:
        os.environ["DB_PATH"] = str(Path(folder) / "demo.db")
        os.environ["SECURE_COOKIE"] = "0"
        account = seed_demo()
        print("Open http://127.0.0.1:8010 in a private window and sign in.")
        print("Username", account["username"])
        print("Password", account["password"])
        print("Select December 2026. Ctrl+C ends the demo and deletes its data.", flush=True)
        uvicorn.run(app, host="127.0.0.1", port=8010)
