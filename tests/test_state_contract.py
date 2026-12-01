"""One set of rules for every `StateStore`: the memory store (tests) and Postgres (VPS) behave alike.
Firestore follows the same rules; it is not run here (it needs Google Cloud)."""

from __future__ import annotations

import pytest

from secondwind.adapters.state.memory import MemoryStore
from secondwind.core import answer_cache, dialog


@pytest.fixture(params=["memory", "postgres"])
def store(request):
    if request.param == "memory":
        return MemoryStore()
    url = request.getfixturevalue("pg_url")
    schema = request.getfixturevalue("pg_schema")
    from secondwind.adapters.postgres.schema import migrate
    from secondwind.adapters.postgres.state import PostgresStore
    migrate(url, schema, ["garmin"])
    return PostgresStore(url, schema)


def test_unknown_user_is_empty(store):
    assert store.get_user("nobody") == {}
    assert store.get_goal("nobody") is None and store.get_usage("nobody", "2026-11") == {}
    assert store.get_dialog("nobody") == [] and store.get_snapshot("nobody") is None
    assert store.get_cached_answer("nobody", "k") is None and store.get_identity("telegram:1") is None


def test_profile_settings_pending_guard(store):
    store.update_profile("u-1", {"weight": 70, "sex": "f"})
    store.update_profile("u-1", {"weight": None, "height": 170})      # None removes a field
    store.update_settings("u-1", {"mode": "economy"})
    store.update_settings("u-1", {"lang": "ru"})
    store.set_pending("u-1", {"kind": "goal", "step": 1})
    store.update_guard("u-1", {"calls": [1, 2]})
    u = store.get_user("u-1")
    assert u["profile"] == {"sex": "f", "height": 170}
    assert u["settings"] == {"mode": "economy", "lang": "ru"}
    assert u["pending"] == {"kind": "goal", "step": 1} and u["guard"] == {"calls": [1, 2]}
    store.set_pending("u-1", None)
    store.clear_profile("u-1")
    u = store.get_user("u-1")
    assert "pending" not in u and u["profile"] == {} and u["settings"]["lang"] == "ru"
    assert store.get_user("u-2") == {}


def test_settings_alone_create_the_user(store):
    store.update_settings("u-1", {"mode": "max"})
    assert store.get_user("u-1") == {"profile": {}, "settings": {"mode": "max"}}


def test_goal(store):
    store.set_goal("u-1", {"race": "10k", "date": "2026-12-31"})
    assert store.get_goal("u-1") == {"race": "10k", "date": "2026-12-31"}
    store.set_goal("u-1", {"race": "half"})
    assert store.get_goal("u-1") == {"race": "half"}
    store.delete_goal("u-1")
    assert store.get_goal("u-1") is None
    store.delete_goal("u-1")                                          # deleting twice is fine


def test_usage_adds_up_per_month(store):
    store.add_usage("u-1", "2026-11", 100, 50, 0.01)
    store.add_usage("u-1", "2026-11", 10, 5, 0.002)
    store.add_usage("u-1", "2026-12", 1, 1, 0.5)
    u = store.get_usage("u-1", "2026-11")
    assert (u["calls"], u["input_tokens"], u["output_tokens"]) == (2, 110, 55)
    assert u["cost_usd"] == pytest.approx(0.012)
    assert store.get_usage("u-2", "2026-11") == {}


def test_dialog_keeps_the_last_exchanges_oldest_first(store):
    for i in range(dialog.KEEP + 2):
        store.add_dialog("u-1", {"q": f"q{i}", "a": f"a{i}", "at": f"2026-11-30T10:0{i}:00+00:00"})
    got = store.get_dialog("u-1")
    assert [e["q"] for e in got] == [f"q{i}" for i in range(2, dialog.KEEP + 2)]
    assert "dialog" not in store.get_user("u-1")                      # kept apart from the user record
    assert store.get_dialog("u-2") == []


def test_answer_cache_keeps_the_newest(store):
    for i in range(answer_cache.KEEP + 2):
        store.put_cached_answer("u-1", f"k{i}", f"text {i}")
    assert store.get_cached_answer("u-1", "k0") is None and store.get_cached_answer("u-1", "k1") is None
    assert store.get_cached_answer("u-1", f"k{answer_cache.KEEP + 1}") == f"text {answer_cache.KEEP + 1}"
    store.put_cached_answer("u-1", "k5", "new")
    assert store.get_cached_answer("u-1", "k5") == "new"
    assert store.get_cached_answer("u-2", "k5") is None


def test_snapshot(store):
    snap = {"v": 2, "version": "abc", "day": "2026-11-30", "context": "text", "inputs": {"a": 1.5}}
    store.put_snapshot("u-1", snap)
    assert store.get_snapshot("u-1") == snap and "snapshot" not in store.get_user("u-1")
    store.put_snapshot("u-1", dict(snap, version="def"))
    assert store.get_snapshot("u-1")["version"] == "def"


def test_identities(store):
    store.link_identity("telegram:42", "u-1")
    assert store.get_identity("telegram:42") == "u-1"
    store.link_identity("telegram:42", "u-9")
    assert store.get_identity("telegram:42") == "u-9" and store.get_identity("telegram:43") is None
