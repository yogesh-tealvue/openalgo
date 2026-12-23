"""Aetram REST feed-token refreshes must remain shared with the live feed."""

import importlib


data = importlib.import_module("broker.aetram.api.data")
auth_db = importlib.import_module("database.auth_db")


def test_refresh_adopts_token_another_request_already_saved(monkeypatch):
    monkeypatch.setattr(auth_db, "get_feed_token", lambda username, bypass_cache=False: "new")

    def unexpected_login():
        raise AssertionError("should reuse the already-refreshed session")

    monkeypatch.setattr(data, "refresh_feed_token", unexpected_login)
    broker_data = data.BrokerData("auth", "old", username="alice")

    assert broker_data._refresh_feed_token()
    assert broker_data.feed_token == "new"


def test_refresh_persists_new_token_for_the_websocket(monkeypatch):
    stored = []
    monkeypatch.setattr(auth_db, "get_feed_token", lambda username, bypass_cache=False: "old")
    monkeypatch.setattr(data, "refresh_feed_token", lambda: ("new", "broker-user", None))
    monkeypatch.setattr(
        auth_db,
        "update_feed_token",
        lambda username, auth_token, feed_token: stored.append(
            (username, auth_token, feed_token)
        )
        or True,
    )
    broker_data = data.BrokerData("auth", "old", username="alice")

    assert broker_data._refresh_feed_token()
    assert stored == [("alice", "auth", "new")]
    assert broker_data.feed_token == "new"
    assert broker_data.user_id == "broker-user"


def test_refresh_without_session_owner_does_not_create_an_untracked_login(monkeypatch):
    def unexpected_login():
        raise AssertionError("must not start a market-data login without an owner")

    monkeypatch.setattr(data, "refresh_feed_token", unexpected_login)
    broker_data = data.BrokerData("auth", "old")

    assert not broker_data._refresh_feed_token()
