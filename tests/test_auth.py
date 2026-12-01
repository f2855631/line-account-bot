import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src import auth
from src.dependencies import get_db
from src.main import app
from tests.fakes import FakeSheets, row

H = {"Authorization": "Bearer good"}


def _fake_verify(token):
    if token == "good":
        return "Ugood"
    raise HTTPException(status_code=401)


@pytest.fixture
def client(monkeypatch):
    db = get_db()
    monkeypatch.setattr(db, "db", FakeSheets([
        row(1, "Ugood", "2026-03-01", "小明", 100),
        row(2, "Cgroup", "2026-03-01", "群組成員", 50),
    ]))
    auth._membership_cache.clear()
    monkeypatch.setattr(auth, "_verify_id_token", _fake_verify)
    monkeypatch.setattr(auth, "_is_member", lambda u, c: c == "Cgroup" and u == "Ugood")
    return TestClient(app)


def test_no_token_rejected(client):
    assert client.get("/api/get-members", params={"contextId": "Ugood"}).status_code == 401


def test_bad_token_rejected(client):
    r = client.get("/api/get-members", params={"contextId": "Ugood"},
                   headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_own_book_ok(client):
    r = client.get("/api/get-members", params={"contextId": "Ugood"}, headers=H)
    assert r.status_code == 200
    assert [m["target_name"] for m in r.json()["members"]] == ["小明"]


def test_other_users_book_forbidden(client):
    assert client.get("/api/get-members", params={"contextId": "Uother"}, headers=H).status_code == 403
    assert client.post("/api/delete-target", headers=H,
                       json={"contextId": "Uother", "target_name": "x"}).status_code == 403


def test_group_member_ok_non_member_forbidden(client):
    assert client.get("/api/get-members", params={"contextId": "Cgroup"}, headers=H).status_code == 200
    assert client.get("/api/get-members", params={"contextId": "Cstranger"}, headers=H).status_code == 403


def test_write_endpoints_enforce_auth(client):
    body = {"target_name": "x", "amount": 1, "contextId": "Uother"}
    assert client.post("/api/add", json=body).status_code == 401
    assert client.post("/api/add", json=body, headers=H).status_code == 403
    body["contextId"] = "Ugood"
    assert client.post("/api/add", json=body, headers=H).json() == {"success": True}


def test_health_reports_db_failure(monkeypatch):
    class Broken:
        def load(self, *a, **k):
            raise RuntimeError("down")

    monkeypatch.setattr(get_db(), "db", Broken())
    assert TestClient(app).get("/health").status_code == 503
