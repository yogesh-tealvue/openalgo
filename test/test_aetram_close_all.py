"""Aetram close-all reports what the broker actually did.

A position book that could not be read is an error, not "no positions", and
every closing order Aetram refused or left unconfirmed is named instead of
"All Open Positions SquaredOff". Broker HTTP is replaced; nothing leaves the
process.
"""

import httpx
import pytest

from broker.aetram.api import order_api

OK = (200, {"type": "success", "result": {"AppOrderID": "123"}})
REJECT = (400, {"type": "error", "description": "Order rejected"})


def _position(instrument_id, quantity=2, symbol=None):
    row = {
        "Quantity": str(quantity),
        "ExchangeSegment": "NSEFO",
        "ExchangeInstrumentId": instrument_id,
        "ProductType": "MIS",
    }
    if symbol:
        row["TradingSymbol"] = symbol
    return row


def _book(*rows):
    return {"type": "success", "result": {"positionList": list(rows)}}


class _FakeResponse:
    def __init__(self, status_code, body=None, text=None):
        self.status_code = status_code
        if text is None:
            self._body = body
            self.text = "" if body is None else str(body)
        else:
            self._body = None
            self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


class _FakeClient:
    def __init__(self, positions, replies):
        self.positions = positions
        self.replies = list(replies)
        self.posted = []

    def get(self, url, headers=None):
        if isinstance(self.positions, Exception):
            raise self.positions
        return _FakeResponse(200, self.positions)

    def post(self, url, headers=None, json=None):
        self.posted.append(json)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, data = reply
        if isinstance(data, str):
            return _FakeResponse(status, text=data)
        return _FakeResponse(status, data)


@pytest.fixture
def close_all(monkeypatch):
    monkeypatch.setattr(order_api, "INTERACTIVE_URL", "https://xts.example/interactive")
    monkeypatch.setattr(order_api.time, "sleep", lambda _: None)

    def run(positions, replies=()):
        client = _FakeClient(positions, replies)
        monkeypatch.setattr(order_api, "get_httpx_client", lambda: client)
        body, status = order_api.close_all_positions("api-key", "token")
        return body, status, client.posted

    return run


def test_close_all_succeeds_only_when_every_order_is_accepted(close_all):
    body, status, sent = close_all(
        _book(_position(1, 2, "NIFTY"), _position(2, -3, "BANKNIFTY"), _position(3, 0)),
        [OK, OK],
    )

    assert (status, body["status"]) == (200, "success")
    assert [(row["orderSide"], row["orderQuantity"]) for row in sent] == [
        ("SELL", 2),
        ("BUY", 3),
    ]


def test_close_all_with_nothing_open_sends_no_orders(close_all):
    for book in (_book(), _book(_position(1, 0))):
        body, status, sent = close_all(book)
        assert (status, body["message"], sent) == (200, "No Open Positions Found", [])


@pytest.mark.parametrize(
    "positions",
    [
        {"type": "error", "description": "Invalid Token"},
        {"type": "success"},
        httpx.ReadTimeout("timeout"),
        _book(_position(1), {"Quantity": "1"}),
    ],
)
def test_close_all_sends_nothing_when_positions_cannot_be_read(close_all, positions):
    body, status, sent = close_all(positions)

    assert status != 200
    assert body["status"] == "error"
    assert sent == []
    if isinstance(positions, dict) and positions.get("description"):
        assert "Invalid Token" in body["message"]


def test_close_all_names_a_rejected_square_off_and_keeps_going(close_all):
    body, status, sent = close_all(
        _book(
            _position(1, 2, "NIFTY"),
            _position(2, 2, "BANKNIFTY"),
            _position(3, 2, "FINNIFTY"),
        ),
        [OK, REJECT, OK],
    )

    assert status != 200
    assert body["status"] == "error"
    assert "2 of 3" in body["message"]
    assert "BANKNIFTY" in body["message"]
    assert "Order rejected" in body["message"]
    assert len(sent) == 3


def test_close_all_reports_when_every_square_off_is_rejected(close_all):
    body, status, sent = close_all(_book(_position(1, 2, "NIFTY")), [REJECT])

    assert status != 200
    assert body["status"] == "error"
    assert "NIFTY" in body["message"]
    assert len(sent) == 1


@pytest.mark.parametrize(
    "unclear",
    [
        httpx.ReadTimeout("timeout"),
        (502, "<html>bad gateway</html>"),
        (200, {"type": "success", "result": {}}),
    ],
)
def test_close_all_stops_after_an_unconfirmed_square_off(close_all, unclear):
    body, status, sent = close_all(
        _book(
            _position(1, 2, "NIFTY"),
            _position(2, 2, "BANKNIFTY"),
            _position(3, 2, "FINNIFTY"),
        ),
        [OK, unclear],
    )

    assert status != 200
    assert body["status"] == "error"
    assert "1 of 3" in body["message"]
    assert "BANKNIFTY" in body["message"]
    assert "check the order book" in body["message"].lower()
    assert len(sent) == 2


def test_close_all_re_raises_when_the_broker_queue_is_busy(monkeypatch):
    from utils.broker_backpressure import BrokerBusyError

    def busy(_auth):
        raise BrokerBusyError()

    monkeypatch.setattr(order_api, "get_positions", busy)

    with pytest.raises(BrokerBusyError):
        order_api.close_all_positions("api-key", "token")
