import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

# Background work (upload parsing, verification, exports, ...) runs via FastAPI
# BackgroundTasks, not a separate worker process. Starlette's TestClient waits
# for a request's background tasks to finish before `.post()`/`.get()` return,
# so no special "eager mode" setup is needed here — it's just how BackgroundTasks
# behave under TestClient.

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://crawlscope:crawlscope@localhost:5433/crawlscope_test",
)


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_DATABASE_URL, future=True)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db_session(engine):
    connection = engine.connect()
    transaction = connection.begin()
    SessionLocal = sessionmaker(bind=connection, future=True)
    session = SessionLocal()
    session.begin_nested()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def client_committing(engine):
    """Like `client`, but commits for real instead of rolling back a SAVEPOINT.

    Needed for any test that exercises a background task (upload parsing,
    verification, ...): the task opens its own DB connection via the
    module-level SessionLocal (app.database), so it can only see data the API
    request actually committed — a session held inside an uncommitted outer
    transaction (the `db_session`/`client` fixtures above) is invisible to
    it. Callers are responsible for cleaning up the rows they create (see
    test_upload_workflow.py).
    """
    SessionLocal = sessionmaker(bind=engine, future=True)

    def _get_real_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_real_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def registered_user(client):
    payload = {"email": "alice@example.com", "password": "supersecret123", "full_name": "Alice"}
    client.post("/api/v1/auth/register", json=payload)
    login = client.post("/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]})
    token = login.json()["access_token"]
    return {"email": payload["email"], "token": token, "headers": {"Authorization": f"Bearer {token}"}}
