"""PocketPlan REST endpoints. Monetary values are integer grosze."""

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager, closing
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).parent
Month = Annotated[str, Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


def connect():
    db = sqlite3.connect(os.getenv("DB_PATH", "pocket.db"), check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


@asynccontextmanager
async def lifespan(app):
    with closing(connect()) as db:
        db.executescript((ROOT / "schema.sql").read_text())
    yield


app = FastAPI(title="PocketPlan", lifespan=lifespan)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method not in ("GET", "HEAD") and request.headers.get("X-Plan") != "1":
        return JSONResponse({"detail": "Send X-Plan header with value 1"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    if request.url.path == "/":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'"
        )
    return response


@app.exception_handler(sqlite3.OperationalError)
async def unavailable(request, error):
    return JSONResponse({"detail": "Storage unavailable. Please retry."}, 503)


def database():
    with closing(connect()) as db, db:
        yield db


DB = Annotated[sqlite3.Connection, Depends(database, scope="function")]


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,30}$")
    password: str = Field(min_length=10, max_length=128)


class Amount(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    cents: int = Field(strict=True, gt=0, le=99999999)


class Expense(Amount):
    title: str = Field(min_length=1, max_length=70)
    day: date
        category: Literal["Food", "Housing", "Travel", "Study", "Leisure", "Health", "Other"]

    @field_validator("day", mode="before")
    @classmethod
    def iso_day(cls, value):
        if (
            not isinstance(value, str)
            or len(value) != 10
            or value[4] != "-"
            or value[7] != "-"
        ):
            raise ValueError("Use YYYY-MM-DD")
        return value


def token_id(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def start_session(db, response, owner, username):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?)", (token_id(token), owner, now + 86400)
    )
    response.set_cookie(
        "sid",
        token,
        httponly=True,
        samesite="strict",
        secure=os.getenv("SECURE_COOKIE") == "1",
        max_age=86400,
    )
    return {"username": username}


@app.post("/api/register", status_code=201)
def register(data: Credentials, response: Response, db: DB):
    name = data.username.lower()
    salt = secrets.token_bytes(16)
    try:
        row = db.execute(
            "INSERT INTO users(username,salt,digest) VALUES(?,?,?)",
            (name, salt, password_hash(data.password, salt)),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already taken")
    return start_session(db, response, row.lastrowid, name)


@app.post("/api/login")
def login(data: Credentials, response: Response, db: DB):
    user = db.execute(
        "SELECT * FROM users WHERE username=?", (data.username.lower(),)
    ).fetchone()
    digest = password_hash(data.password, user["salt"] if user else bytes(16))
    if not user or not hmac.compare_digest(digest, user["digest"]):
        raise HTTPException(401, "Incorrect username or password")
    return start_session(db, response, user["id"], user["username"])


@app.post("/api/logout")
def logout(request: Request, response: Response, db: DB):
    db.execute(
        "DELETE FROM sessions WHERE token=?",
        (token_id(request.cookies.get("sid", "")),),
    )
    response.delete_cookie("sid")
    return {"ok": True}


def current(request: Request, db: DB):
    user = db.execute(
        """SELECT id,username FROM sessions JOIN users ON owner=users.id
                         WHERE token=? AND expires>?""",
        (token_id(request.cookies.get("sid", "")), int(time.time())),
    ).fetchone()
    if not user:
        raise HTTPException(401, "Please sign in again")
    return user["id"]


Owner = Annotated[int, Depends(current)]


@app.get("/api/health")
def health(db: DB):
    db.execute("SELECT id FROM users LIMIT 1")
    return {"ok": True}


@app.get("/api/month/{month}")
def overview(month: Month, owner: Owner, db: DB):
    db.execute("BEGIN")
    args = (owner, month + "-01", month + "-31")
    rows = db.execute(
        """SELECT id,title,category,day,cents FROM expenses
                         WHERE owner=? AND day BETWEEN ? AND ? ORDER BY day DESC,id DESC""",
        args,
    )
    totals = db.execute(
        """SELECT category,SUM(cents) AS total FROM expenses
                           WHERE owner=? AND day BETWEEN ? AND ?
                           GROUP BY category ORDER BY total DESC,category""",
        args,
    )
    user = db.execute(
        """SELECT username,COALESCE(cents,0) AS budget FROM users
                         LEFT JOIN budgets ON owner=users.id AND month=? WHERE users.id=?""",
        (month, owner),
    ).fetchone()
    return {
        **user,
        "expenses": [dict(row) for row in rows],
        "totals": dict(totals.fetchall()),
    }


@app.put("/api/budgets/{month}")
def budget(month: Month, data: Amount, owner: Owner, db: DB):
    db.execute(
        """INSERT INTO budgets VALUES(?,?,?)
                  ON CONFLICT(owner,month) DO UPDATE SET cents=excluded.cents""",
        (owner, month, data.cents),
    )
    return data


@app.post("/api/expenses", status_code=201)
def create(data: Expense, owner: Owner, db: DB):
    row = db.execute(
        """INSERT INTO expenses(owner,title,category,day,cents)
                        VALUES(:owner,:title,:category,:day,:cents)""",
        dict(data.model_dump(mode="json"), owner=owner),
    )
    return {"id": row.lastrowid, **data.model_dump()}


@app.put("/api/expenses/{item}")
def update(item: int, data: Expense, owner: Owner, db: DB):
    result = db.execute(
        """UPDATE expenses SET title=:title,category=:category,day=:day,cents=:cents
                           WHERE owner=:owner AND id=:item""",
        dict(data.model_dump(mode="json"), owner=owner, item=item),
    )
    if not result.rowcount:
        raise HTTPException(404, "Expense unavailable")
    return {"id": item, **data.model_dump()}


@app.delete("/api/expenses/{item}", status_code=204)
def remove(item: int, owner: Owner, db: DB):
    if not db.execute(
        "DELETE FROM expenses WHERE owner=? AND id=?", (owner, item)
    ).rowcount:
        raise HTTPException(404, "Expense unavailable")


app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
