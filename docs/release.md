# Release checklist

## GitHub collaboration

The [course repository](https://github.com/vistula-team-project-73195/pocketplan) is intended for public assessment. Grant write access to student 72564 for shared branches or use a fork and pull requests.

Each person should clone the repository under their own identity, make a substantive change on a feature branch, add tests and open a pull request. Review each other's diffs and run the test suite before merging. For example, one person could implement a monthly comparison query and API tests. The other could implement a dashboard comparison view with browser tests. Retain the actual commits, reviews and PR links. Update the README with verified contributions and URLs.

## Public hosting option

Use an always-on server with Docker Engine and Compose v2. Point a domain or subdomain at its public address, permit inbound TCP 80 and 443, and ensure both ports are available. Clone the reviewed repository on the server. Create a local .env file containing DOMAIN= followed by the real hostname without an HTTPS prefix or path. Do not commit this file.

```sh
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app proxy
```

Caddy handles HTTPS and forwards requests to the internal app. SQLite lives on the ledger volume. Keep the Compose project name and volume stable. Do not run down with the volume deletion flag. Back up the database using SQLite's backup API before updates. To update, pull reviewed changes and repeat the build command.

From a different network, open the public HTTPS address and /api/health. Confirm a fresh registration, budget and purchase work. Run docker compose restart app and confirm the saved purchase remains after signing back in. Verify certificates, backups and uptime regularly until at least the final grade. This configuration still needs a live server test.

## Platon

Check the [assessment page](https://vistula.devlabs.pl/grading/) and Platon. The semester project deadline listed in section 4 is **2 January 2027 at 23:59 Warsaw time**. Submit the accessible GitHub repository URL and the deployed HTTPS URL if hosted. For grades above 3.5 include the live URL prominently in README.md and keep the whole service running. For a local-only demonstration, obtain agreement from the lecturer.

## Individual practice before the defence

- Trace a click on Save through web/app.js, the FastAPI route, database transaction and refreshed monthly query.
- Explain why the edit and delete statements check both id and owner. Demonstrate the isolation test.
- Add a new category in both layers and test accepted and rejected inputs.
- Change the expense sort order, explain the index and verify two records on the same day.
- Practise a branch, commit and diff without assistance. Complete the practical assessment independently without AI.
