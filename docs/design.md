# Design and data flow

```mermaid
flowchart TD
    A[Browser] -->|HTTPS in production| B[Caddy]
    B --> C[FastAPI]
    C --> D[Session lookup]
    C --> E[Pydantic validation]
    D --> F[Owner scoped SQL]
    E --> F
    F --> G[(SQLite volume)]
```

Local Uvicorn serves the UI and API directly. A single deployment avoids separate frontend build steps and cross-origin configuration. The browser requests a new month snapshot after each write. A sequence number prevents an older response replacing a later month selection.

## Relational model

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : opens
    USERS ||--o{ EXPENSES : records
    USERS ||--o{ BUDGETS : sets
    USERS {
        int id PK
        text username UK
        blob salt
        blob digest
    }
    SESSIONS {
        text token PK
        int owner FK
        int expires
    }
    EXPENSES {
        int id PK
        int owner FK
        text day
        text title
        text category
        int cents
    }
    BUDGETS {
        int owner PK,FK
        text month PK
        int cents
    }
```

One złoty is 100 grosze. The API uses integer cents for grosze to avoid floating-point accumulation. Dates are calendar dates. ISO formatting lets the ledger index serve both date ranges and newest-first sorting. The upper bound of day 31 covers shorter months because the API only accepts valid dates.

## SQL demonstration

Open a local demo database in a SQLite client. Use a month with saved data. This query compares each budget with actual spending, including months without any expenses.

```sql
SELECT b.owner, b.month, b.cents AS planned,
       COALESCE(SUM(e.cents),0) AS spent,
       b.cents - COALESCE(SUM(e.cents),0) AS remaining
FROM budgets AS b
LEFT JOIN expenses AS e
  ON e.owner=b.owner AND e.day BETWEEN b.month || '-01' AND b.month || '-31'
GROUP BY b.owner, b.month, b.cents;

EXPLAIN QUERY PLAN
SELECT id, title FROM expenses
WHERE owner=1 AND day BETWEEN '2026-12-01' AND '2026-12-31'
ORDER BY day DESC, id DESC;
```

Look for the ledger index in the query plan. In main.py, overview uses a read transaction for a consistent snapshot, GROUP BY for category totals and a LEFT JOIN for an optional budget. The budget endpoint uses ON CONFLICT to update exactly one owner/month pair. Writes commit on success and roll back on exceptions.

## Failure cases and limits

- Each request derives the owner from a server-side session. Passwords use salted PBKDF2-HMAC-SHA256. Only token digests are stored. Sessions expire after 24 hours. Logging out revokes the current token.
- Writes require X-Plan with value 1. Cookies are HttpOnly and SameSite Strict. The UI renders user data through textContent. SQL uses bound parameters.
- Missing sessions return 401, missing write headers 403, unknown or inaccessible expense IDs 404, duplicate names 409 and invalid input 422. SQLite operational failures return 503.
- SQLite suits a single small server. Writes serialize and simultaneous edits use the last committed version. Large ledgers would need pagination. This course demo has no password recovery or built-in account rate limiter. Use synthetic entries and configure request limits before wider use.
