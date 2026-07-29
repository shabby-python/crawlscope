# Integration tests

These tests exercise real FastAPI routes against a real PostgreSQL database —
unlike `tests/unit`, they cannot run without one.

Run them with the docker-compose Postgres up (no need to start the API
container, the tests import the FastAPI app in-process):

```bash
docker compose up -d postgres
cd backend
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://crawlscope:crawlscope@localhost:5433/crawlscope_test
export TEST_DATABASE_URL=$DATABASE_URL
pytest tests/integration -v
```

Set **both** `DATABASE_URL` and `TEST_DATABASE_URL` to the same value:
`app.database` (and therefore any background task, which opens its own
session via that module) reads `DATABASE_URL`, while the `engine`/
`db_session` fixtures here read `TEST_DATABASE_URL` — they must point at the
same database or tests that touch the parsing background task won't see
data the API request created.

Most fixtures (`client`, `db_session`) wrap each test in a rolled-back
SAVEPOINT, so they don't need to clean up their own rows. `test_upload_workflow.py`
is the exception — it uses `client_committing`, which commits for real (the
background parsing task needs a separate DB connection to see the uploaded
row), and cleans up what it creates at the end of each test.

These could not be executed inside the sandbox this project was built in
(Docker Desktop cannot start there — see `docs/known-limitations.md`); they
are written to the same standard as `tests/unit` (which do pass, see that
directory) but have not been run against a live database. Run them once
before relying on this branch.
