"""Security hardening tests.

These never write to the real database: every request is rejected before any
write happens, and the SQL report tests run against a throwaway SQLite file.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.user import RoleEnum
from app.security.utils import get_current_user


def _as(role: RoleEnum):
    return lambda: SimpleNamespace(id=999, username=f"test-{role.value}", role_name=role)


@pytest.fixture()
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def scratch_db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'scratch.sqlite'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE plants (id INTEGER PRIMARY KEY, name TEXT)"))
        conn.execute(text("INSERT INTO plants (name) VALUES ('Betula'), ('Abies')"))
    Session = sessionmaker(bind=engine)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield engine
    engine.dispose()


# --- Lookup lists: anyone could create, edit and delete them -------------------

@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/api/lista_haku/"),
        ("put", "/api/lista_haku/1"),
        ("delete", "/api/lista_haku/1"),
        ("post", "/api/lista_osasto/"),
        ("delete", "/api/lista_status/1"),
    ],
)
def test_lookup_list_writes_require_login(client, method, path):
    kwargs = {"json": {}} if method in ("post", "put") else {}
    response = getattr(client, method)(path, **kwargs)
    assert response.status_code == 401


def _dep_names(dependant):
    names = set()
    for sub in dependant.dependencies:
        names.add(getattr(sub.call, "__name__", ""))
        names |= _dep_names(sub)
    return names


def test_every_data_write_route_requires_staff_or_owner():
    from fastapi.routing import APIRoute

    unguarded = [
        f"{sorted(r.methods)} {r.path}"
        for r in app.routes
        if isinstance(r, APIRoute)
        and r.path.startswith("/api/")
        and not r.path.startswith("/api/auth")
        and r.methods & {"POST", "PUT", "PATCH", "DELETE"}
        and not ({"require_staff", "require_admin"} & _dep_names(r.dependant))
    ]
    assert unguarded == []


# --- Roles: admin = owner, staff = garden staff, user = public ------------------

WRITE_SAMPLES = [
    ("post", "/api/lista_haku/"),
    ("post", "/api/taksoni/"),
    ("post", "/api/hankintatiedot/"),
    ("put", "/api/heimo/1"),
]


@pytest.mark.parametrize("method,path", WRITE_SAMPLES)
def test_public_user_accounts_cannot_change_data(client, method, path):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.USER)
    response = getattr(client, method)(path, json={"not": "valid"})
    assert response.status_code == 403
    assert response.json()["detail"] == "Staff privileges required"


@pytest.mark.parametrize("role", [RoleEnum.STAFF, RoleEnum.ADMIN])
@pytest.mark.parametrize("method,path", WRITE_SAMPLES)
def test_staff_and_owner_get_past_the_role_check(client, role, method, path):
    # An invalid body makes validation fail after the role check, so nothing is written.
    app.dependency_overrides[get_current_user] = _as(role)
    response = getattr(client, method)(path, json=[])
    assert response.status_code == 422


def test_public_users_can_still_read_while_logged_in(client):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.USER)
    assert client.get("/api/kayttajatiedot/").status_code == 200
    assert client.get("/api/lista_haku/").status_code == 200


def test_lookup_list_reads_stay_public(client):
    assert client.get("/api/lista_haku/").status_code == 200


# --- User info and system stats ------------------------------------------------

def test_user_info_requires_login(client):
    assert client.get("/api/kayttajatiedot/").status_code == 401
    assert client.get("/api/kayttajatiedot/someone").status_code == 401


def test_cache_stats_admin_only(client):
    assert client.get("/api/cache-stats").status_code == 401
    app.dependency_overrides[get_current_user] = _as(RoleEnum.USER)
    assert client.get("/api/cache-stats").status_code == 403
    app.dependency_overrides[get_current_user] = _as(RoleEnum.ADMIN)
    assert client.get("/api/cache-stats").status_code == 200


# --- SQL report: was open to anyone and could be turned into writes -------------

def test_sql_report_requires_login(client):
    assert client.post("/api/raportit/sql", json={"query": "SELECT 1"}).status_code == 401


def test_sql_report_rejects_non_admins(client):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.STAFF)
    assert client.post("/api/raportit/sql", json={"query": "SELECT 1"}).status_code == 403


@pytest.mark.parametrize(
    "query,reason",
    [
        ("SELECT 1; DROP TABLE plants", "Only one statement"),
        ("COMMIT; DELETE FROM plants", "Only one statement"),
        ("DELETE FROM plants", "Only SELECT"),
        ("UPDATE plants SET name = 'x'", "Only SELECT"),
        ("SELECT 1 -- hidden", "Comments"),
        ("SELECT /* x */ 1", "Comments"),
        ("SELECT username, password FROM users", "users table"),
        ("   ", "empty"),
    ],
)
def test_sql_report_rejects_unsafe_queries(client, scratch_db, query, reason):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.ADMIN)
    response = client.post("/api/raportit/sql", json={"query": query})
    assert response.status_code == 400
    assert reason.lower() in response.json()["detail"].lower()
    with scratch_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM plants")).scalar() == 2


def test_sql_report_runs_read_only_select_for_admin(client, scratch_db):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.ADMIN)
    response = client.post("/api/raportit/sql", json={"query": "SELECT name FROM plants ORDER BY id;"})
    assert response.status_code == 200
    assert response.json() == {"columns": ["name"], "rows": [["Betula"], ["Abies"]]}


def test_sql_report_write_inside_cte_is_blocked_by_read_only_mode(client, scratch_db):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.ADMIN)
    # Passes the text checks (starts with WITH) but must still fail in the DB.
    response = client.post(
        "/api/raportit/sql",
        json={"query": "WITH x AS (SELECT 1) INSERT INTO plants (name) SELECT 'evil' FROM x"},
    )
    assert response.status_code == 400
    assert response.json()["detail"].startswith("Query failed")
    with scratch_db.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM plants")).scalar() == 2


def test_sql_report_error_does_not_leak_database_details(client, scratch_db):
    app.dependency_overrides[get_current_user] = _as(RoleEnum.ADMIN)
    response = client.post("/api/raportit/sql", json={"query": "SELECT * FROM no_such_table"})
    assert response.status_code == 400
    assert "no_such_table" not in response.json()["detail"]


# --- Integrity errors ----------------------------------------------

def test_integrity_error_response_hides_database_details():
    import asyncio

    from sqlalchemy.exc import IntegrityError

    from app.main import sqlalchemy_integrity_error_handler

    exc = IntegrityError("INSERT INTO secret_table ...", {}, Exception("UNIQUE constraint failed: secret_table.col"))
    response = asyncio.run(sqlalchemy_integrity_error_handler(None, exc))
    assert response.status_code == 409
    assert b"secret_table" not in response.body
