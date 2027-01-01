import pytest
from fastapi.testclient import TestClient

import app.main as m
from app import maintenance

client = TestClient(m.app)
KEY = {"X-Admin-Key": "k-test"}


@pytest.fixture(autouse=True)
def _off(monkeypatch):
    monkeypatch.setattr(m, "ADMIN_KEY", "k-test")
    yield
    client.post("/admin/api/maintenance", json={"on": False}, headers={"X-Admin-Key": "k-test"})


def switch(**body):
    return client.post("/admin/api/maintenance", json=body, headers=KEY)


def test_only_the_admin_can_switch():
    assert client.get("/admin/api/maintenance").status_code == 404
    assert client.post("/admin/api/maintenance", json={"on": True}, headers={"X-Admin-Key": "no"}).status_code == 404
    assert client.get("/v1/status").json() == {"maintenance": False, "message": {"tr": "", "en": ""}, "discover": True, "points": False}


def test_app_api_closes_and_reopens():
    assert client.get("/v1/me").status_code == 200
    r = switch(on=True, tr="  Bakımdayız ", en="").json()
    assert r["on"] and r["tr"] == "Bakımdayız" and r["since"]
    assert client.get("/v1/status").json() == {"maintenance": True, "message": {"tr": "Bakımdayız", "en": ""}, "discover": True, "points": False}
    r = client.get("/v1/me", headers={"Origin": "https://x.dev"})
    assert r.status_code == 503 and r.json()["detail"] == "MAINTENANCE"
    assert r.headers["access-control-allow-origin"] == "*"  # or the website sees a network error instead
    assert client.post("/v1/billing/webhook", content=b"{}").json().get("detail") != "MAINTENANCE"
    for page in ("/health", "/admin", "/privacy", "/terms"):
        assert client.get(page).status_code == 200
    since = client.get("/admin/api/maintenance", headers=KEY).json()["since"]
    assert switch(on=True, tr="Yeni yazı").json()["since"] == since  # a new text doesn't restart the clock
    assert switch(on=False).json()["since"] is None
    assert client.get("/v1/me").status_code == 200


def test_text_is_limited():
    assert switch(on=True, tr="x" * 201).status_code == 422


def test_survives_a_restart_and_a_database_error(monkeypatch):
    switch(on=True)
    maintenance._state, maintenance._read_at = maintenance.OFF, None
    assert client.get("/v1/status").json()["maintenance"]

    async def broken(*_):
        raise RuntimeError("D1 error")
    with monkeypatch.context() as mp:
        mp.setattr(m.accounts(), "q", broken)
        maintenance._read_at = None
        assert client.get("/v1/status").json()["maintenance"]  # the last known state
