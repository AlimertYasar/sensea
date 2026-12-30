"""Guest outfit trial before sign-up: POST/GET /v1/trial."""

import uuid

import pytest
from fastapi.testclient import TestClient
from tests.agreed import AGREED

from app import main
from app.entitlements import Usage

client = TestClient(main.app)


def ip():
    return f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"


def h(install=None, addr=None, **extra):
    out = {"X-Install-Id": install or f"inst-{uuid.uuid4().hex[:10]}"}
    if addr:
        out["True-Client-IP"] = addr
    return {**out, **extra}


def trial(headers, text="Bugün biraz gerginim"):
    return client.post("/v1/trial", json={"text": text, "locale": "tr"}, headers=headers)


@pytest.fixture(autouse=True)
def _real_limits(monkeypatch):
    monkeypatch.setattr(main, "TRIALS_PER_IP_DAY", 1)
    monkeypatch.setattr(main, "TRIALS_DAILY_BUDGET", 300)


def test_first_trial_gives_one_drawing_outfit_and_logs_activity():
    hd = h(addr=ip())
    assert client.get("/v1/trial", headers=hd).json() == {"eligible": True}
    r = trial(hd)
    assert r.status_code == 200
    data = r.json()
    assert len(data["outfits"]) == 1 and data["tier"] == "free" and not data["uses_wardrobe"]
    assert client.get("/v1/trial", headers=hd).json() == {"eligible": False}
    acts = main.usage()._db.execute("SELECT kind, ip FROM activity WHERE user=?", (f"trial:{hd['X-Install-Id']}",)).fetchall()
    assert acts == [("trial", main._hash_ip(hd["True-Client-IP"]))]
    assert hd["True-Client-IP"] not in str(acts)  # only a salted hash of the address is stored


def test_same_device_cannot_try_twice():
    hd = h(addr=ip())
    assert trial(hd).status_code == 200
    r = trial(hd)
    assert r.status_code == 429 and r.json()["detail"] == "TRIAL_USED"
    # a new network does not help the same install
    assert trial({**hd, "True-Client-IP": ip()}).status_code == 429


def test_new_install_id_on_the_same_network_is_refused():
    addr = ip()
    assert trial(h(addr=addr)).status_code == 200
    r = trial(h(addr=addr))
    assert r.status_code == 429 and r.json()["detail"] == "TRIAL_USED"


def test_refused_network_does_not_burn_the_install():
    addr = ip()
    trial(h(addr=addr))
    fresh = h(addr=addr)
    assert trial(fresh).status_code == 429
    assert trial({**fresh, "True-Client-IP": ip()}).status_code == 200


def test_daily_budget_for_all_guests(monkeypatch):
    used = main.usage()._db.execute(
        "SELECT COALESCE(SUM(n),0) FROM usage WHERE user='all' AND kind='trial_budget_day'").fetchone()[0]
    monkeypatch.setattr(main, "TRIALS_DAILY_BUDGET", used)
    hd = h(addr=ip())
    assert client.get("/v1/trial", headers=hd).json() == {"eligible": False}
    r = trial(hd)
    assert r.status_code == 503 and r.json()["detail"] == "TRIALS_PAUSED"
    monkeypatch.setattr(main, "TRIALS_DAILY_BUDGET", used + 1)
    assert trial(hd).status_code == 200  # the refused attempt did not use up the device's trial


def test_trial_is_available_again_the_next_day(monkeypatch):
    hd = h(addr=ip())
    assert trial(hd).status_code == 200
    real = Usage.period

    def tomorrow(kind):
        return "2099-01-01" if kind.endswith("_day") else real(kind)
    monkeypatch.setattr(Usage, "period", staticmethod(tomorrow))
    assert client.get("/v1/trial", headers=hd).json() == {"eligible": True}
    assert trial(hd).status_code == 200


def test_missing_install_id_is_refused():
    r = client.post("/v1/trial", json={"text": "iyiyim"}, headers={"True-Client-IP": ip()})
    assert r.status_code == 400


def test_trial_only_accepts_one_short_sentence_and_no_wardrobe():
    hd = h(addr=ip())
    assert trial(hd, text="x" * 201).status_code == 422
    r = client.post("/v1/trial", json={"text": "iyiyim", "wardrobe": [{"id": "a"}], "anchor_ids": ["a"]}, headers=hd)
    assert r.status_code == 200 and not r.json()["uses_wardrobe"]


def test_app_key_and_burst_protection_still_apply(monkeypatch):
    monkeypatch.setattr(main, "APP_KEY", "k")
    assert trial(h(addr=ip())).status_code == 401
    assert trial(h(addr=ip(), **{"X-Sensea-Key": "k"})).status_code == 200
    monkeypatch.setattr(main, "APP_KEY", "")
    monkeypatch.setattr(main, "BURST_LIMIT", 1)  # the same per-client burst limit as every AI endpoint
    hd = h(addr=ip())
    assert client.get("/v1/trial", headers=hd).status_code == 200
    assert trial(hd).status_code == 200
    assert trial(hd).json()["detail"] == "RATE_LIMITED"


def test_guests_cannot_swap_or_render_in_production(monkeypatch):
    monkeypatch.setattr(main, "REQUIRE_AUTH", True)
    out = {"title": "A", "vibe": "v", "why": "w", "tip": "t", "items": [
        {"slot": "top", "type": "knit", "name": "Triko", "color_hex": "#445566", "color_name": "c"},
        {"slot": "bottom", "type": "jeans", "name": "Jean", "color_hex": "#223344", "color_name": "c"},
        {"slot": "shoes", "type": "boots", "name": "Bot", "color_hex": "#222222", "color_name": "c"}]}
    hd = h(addr=ip())
    assert client.post("/v1/swap", json={"outfit": out, "index": 0, "palette": [{"hex": "#445566", "name": "x"}]},
                       headers=hd).status_code == 401
    assert client.post("/v1/render", json={"outfit": out}, headers=hd).status_code == 401
    assert client.post("/v1/recommend", json={"text": "iyiyim"}, headers=hd).status_code == 401


def test_trial_outfit_moves_to_the_new_account_once():
    """The app uploads the trial entry with its first sync; the key is the entry id, so a repeat is an update."""
    hd = h(addr=ip())
    rec = trial(hd).json()
    reg = client.post("/v1/auth/register", json={**AGREED, "email": f"g{uuid.uuid4().hex[:8]}@example.com",
                                                  "password": "correct horse", "name": "Ece"}).json()
    auth = {"Authorization": f"Bearer {reg['token']}"}
    entry = {"id": rec["id"], "createdAt": 1, "text": "Bugün biraz gerginim", "occasion": "everyday", "style": "casual",
             "rec": rec, "favorite": None, "mode": "drawing", "trial": True}
    for _ in range(2):  # e.g. a retry after a dropped connection
        assert client.post("/v1/sync", json={"items": [{"k": f"e:{rec['id']}", "v": entry, "mtime": 5}]},
                           headers=auth).status_code == 200
    items = client.get("/v1/sync", headers=auth).json()["items"]
    assert [i["k"] for i in items if i["k"].startswith("e:")] == [f"e:{rec['id']}"]
    # after sign-up the account gets its normal free quota; the trial did not use any of it
    me = client.get("/v1/me", headers=auth).json()
    assert me["tier"] == "free"
