# PocketPlan • Team Project IT

**Grade 3.0 demonstration** • Local run, subject to lecturer agreement. No hosted instance.  
**Course GitHub repository** • [vistula-team-project-73195/pocketplan](https://github.com/vistula-team-project-73195/pocketplan) · [Pull requests](https://github.com/vistula-team-project-73195/pocketplan/pulls)  
[Local demonstration](http://127.0.0.1:8000/) · [Interactive API](http://127.0.0.1:8000/docs) · [Architecture](docs/design.md) · [Deployment and submission](docs/release.md) · [Course assessment](https://vistula.devlabs.pl/grading/)

PocketPlan helps students track a monthly spending limit in Polish złoty. Each account has a private ledger. Changing a purchase date moves it between months, and the dashboard recomputes both months from the stored records. Search and category filters change the visible subtotal while keeping the full monthly balance in view.

![December budget and spending categories with synthetic expenses](docs/dashboard.png)

## Run locally

Use Python 3.12 and a modern browser. Extract the archive and open a terminal in the folder containing main.py. On Windows PowerShell run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

On Linux or macOS run

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open the local demonstration above. The first run creates pocket.db in the working directory. Keep that file between runs. DB_PATH can point to another writable location. Stop with Ctrl+C. Local HTTP uses the default SECURE_COOKIE=0. Public HTTPS requires SECURE_COOKIE=1.

## Test the workflow

1. Enter a fresh username of 3–30 letters, digits or underscores and a unique password of 10–128 characters. Choose **Create account**. The lecturer can register independently without shared credentials.
2. Select December 2026 and set a budget of 100 PLN. Add a Food expense of 23.50 PLN and a Study expense of 80 PLN. The dashboard should report 3.50 PLN over budget.
3. Filter by Food. The subtotal should be 23.50 PLN. Edit the lunch date to January 2027. Return to December and check that 20 PLN remains.
4. Sign out and sign back in to verify persistence. Delete the study expense. The December balance should be 100 PLN.

[Edit dialog](docs/edit.png) · [Filtered mobile ledger](docs/mobile.png)

## Architecture and API

HTML, CSS and JavaScript in web/ call same-origin FastAPI routes in main.py. Pydantic validates input. SQLite stores users, sessions, budgets and expenses using schema.sql. The [design notes](docs/design.md) show the relationships, SQL and failure cases.

| Method and route | Result |
| --- | --- |
| POST /api/register | Create an account and session, 201 |
| POST /api/login | Begin a session, 200 |
| POST /api/logout | Revoke the current session, 200 |
| GET /api/month/{YYYY-MM} | Read budget, totals and ordered expenses |
| PUT /api/budgets/{YYYY-MM} | Create or replace the monthly limit |
| POST /api/expenses | Create an expense, 201 |
| PUT /api/expenses/{id} | Replace a record owned by the caller |
| DELETE /api/expenses/{id} | Remove a record, 204 |
| GET /api/health | Check database availability |

Run this example in a second terminal with the virtual environment active and the local server running. The generated user is disposable. The client keeps the session cookie for the example.

```python
import secrets
import httpx

with httpx.Client(trust_env=False, base_url="http://127.0.0.1:8000/api/", headers={"X-Plan": "1"}) as c:
    user = {"username": "demo_" + secrets.token_hex(4), "password": secrets.token_urlsafe(16)}
    c.post("register", json=user).raise_for_status()
    c.put("budgets/2026-12", json={"cents": 10000}).raise_for_status()
    row = {"day":"2026-12-03", "title":"Lunch", "category":"Food", "cents":2350}
    item = c.post("expenses", json=row).raise_for_status().json()["id"]
    print(c.get("month/2026-12").json())
    c.put(f"expenses/{item}", json=dict(row, cents=2500)).raise_for_status()
    c.delete(f"expenses/{item}").raise_for_status()
    c.post("logout").raise_for_status()
```

## Verification

The seven unittest cases use temporary databases. GitHub Actions is configured to run them on pushes and pull requests. For an optional browser check, stop any process on port 8765, activate the virtual environment and run the following. This replaces the three screenshots with fresh demo captures and uses a separate temporary database.

```sh
python -m pip install playwright
python -m playwright install chromium
python browser_demo.py
```

## Team and contributions

| Student | Verified work | Evidence |
| --- | --- | --- |
| Bhishma Pratap Singh Parihar · [73195](https://github.com/vistula-team-project-73195) | Pending team review | Add commit and PR links |
| Kardelen Su Kurt · [72564](https://github.com/vistula-team-project-72564) | Pending team review | Add commit and PR links |

The initial implementation, automated tests, screenshots and documentation were prepared with AI assistance. Each team member should record the changes they personally implemented, tested and reviewed. The archive alone provides no evidence of student collaboration.
