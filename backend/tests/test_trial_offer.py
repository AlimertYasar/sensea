"""Premium 7-day trial offer: analytics events and fresh entitlements after a purchase."""
import asyncio
import time

from fastapi.testclient import TestClient

from app import entitlements as ent
from app import main

client = TestClient(main.app)

TRIAL_EVENTS = ["trial_offer_view", "trial_offer_select", "trial_purchase_start", "trial_purchase_done",
                "trial_purchase_cancel", "trial_purchase_fail", "trial_converted", "trial_expired"]


def test_trial_offer_events_are_counted_without_personal_data():
    for name in TRIAL_EVENTS:
        assert name in main.EVENTS
        assert client.post("/v1/events", json={"name": name}, headers={"X-Install-Id": "offer-test"}).status_code == 204
    main.ADMIN_KEY = "secret"
    try:
        rows = client.get("/v1/stats", headers={"X-Admin-Key": "secret"}).json()
    finally:
        main.ADMIN_KEY = ""
    got = {r["name"] for r in rows}
    assert set(TRIAL_EVENTS) <= got
    # only day, name, tier and a count are stored: no install id, price or payment details
    assert all(set(r) == {"day", "name", "tier", "count"} for r in rows)


def test_event_payload_cannot_carry_extra_fields():
    r = client.post("/v1/events", json={"name": "trial_purchase_done", "price": "149", "email": "a@b.c"})
    assert r.status_code == 204  # extra fields are ignored, only the name is read
    assert set(main.EventIn.model_fields) == {"name"}


class _Resp:
    def __init__(self, ents):
        self.status_code = 200
        self._ents = ents

    def json(self):
        return {"subscriber": {"entitlements": self._ents}}


def _fake_rc(monkeypatch, ents_ref):
    calls = []

    class Client:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def get(self, url, headers=None):
            calls.append(url)
            return _Resp(ents_ref["v"])

    monkeypatch.setattr(ent.httpx, "AsyncClient", Client)
    monkeypatch.setattr(ent, "RC_SECRET", "test")
    return calls


def test_trial_entitlement_counts_as_premium_and_free_cache_is_short(monkeypatch):
    ents = {"v": {}}
    calls = _fake_rc(monkeypatch, ents)
    uid = f"acct-{time.time_ns()}"
    assert asyncio.run(ent.resolve_plan(uid)).tier == "free"
    # the user starts the store trial; RevenueCat reports an active premium entitlement until the trial ends
    ents["v"] = {"premium": {"expires_date": "2099-01-01T00:00:00Z", "period_type": "trial"}}
    # a "free" answer from 30 seconds ago is not trusted any more
    ent._cache[uid] = (time.monotonic() - 30, ent.StorePlan())
    assert asyncio.run(ent.resolve_plan(uid)).tier == "premium"
    n = len(calls)
    # paid answers are cached for longer
    assert asyncio.run(ent.resolve_plan(uid)).tier == "premium" and len(calls) == n


def test_expired_trial_is_free(monkeypatch):
    ents = {"v": {"premium": {"expires_date": "2020-01-01T00:00:00Z", "period_type": "trial"}}}
    _fake_rc(monkeypatch, ents)
    assert asyncio.run(ent.resolve_plan(f"acct-{time.time_ns()}")).tier == "free"
