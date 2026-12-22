"""Regression tests for the Aetram XTS order request and response contract."""

import importlib

import pytest

transform = importlib.import_module("broker.aetram.mapping.transform_data")
order_api = importlib.import_module("broker.aetram.api.order_api")


def test_transform_emits_numeric_xts_order_fields():
    payload = transform.transform_data(
        {
            "symbol": "SBIN",
            "exchange": "NSE",
            "product": "MIS",
            "pricetype": "MARKET",
            "action": "BUY",
            "quantity": "5",
            "price": "0",
            # Trigger price is normally absent for a market order.
        },
        "3045",
    )

    assert payload == {
        "exchangeSegment": "NSECM",
        "exchangeInstrumentID": 3045,
        "productType": "MIS",
        "orderType": "MARKET",
        "orderSide": "BUY",
        "timeInForce": "DAY",
        "disclosedQuantity": 0,
        "orderQuantity": 5,
        "limitPrice": 0,
        "stopPrice": 0,
        "orderUniqueIdentifier": "openalgo",
    }


class _FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body
        self.text = str(body)

    def json(self):
        return self._body


class _FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, *, headers, json):
        self.calls.append((url, headers, json))
        return self.response


def _direct_payload():
    return {
        "exchangeSegment": "NSECM",
        "exchangeInstrumentID": "3045",
        "productType": "MIS",
        "orderType": "MARKET",
        "orderSide": "BUY",
        "timeInForce": "DAY",
        "disclosedQuantity": "0",
        "orderQuantity": "5",
        "limitPrice": "0",
        "stopPrice": "0",
        "orderUniqueIdentifier": "openalgo",
    }


def _run_order(monkeypatch, status_code, body):
    response = _FakeResponse(status_code, body)
    client = _FakeClient(response)
    monkeypatch.setattr(order_api, "INTERACTIVE_URL", "https://xts.example/interactive")
    monkeypatch.setattr(order_api, "get_httpx_client", lambda: client)

    result = order_api.place_order_api(_direct_payload(), "auth-token")

    return result, client


def test_place_order_passes_numeric_fields_and_requires_xts_success(monkeypatch):
    (response, body, order_id), client = _run_order(
        monkeypatch,
        200,
        {"type": "success", "result": {"AppOrderID": "123456"}},
    )

    assert response.status == 200
    assert order_id == "123456"
    sent = client.calls[0][2]
    assert sent["exchangeInstrumentID"] == 3045
    assert sent["orderQuantity"] == 5
    assert sent["limitPrice"] == 0
    assert sent["stopPrice"] == 0
    assert body["type"] == "success"


@pytest.mark.parametrize(
    ("status_code", "body", "expected_status", "expected_message"),
    [
        (
            400,
            {
                "type": "error",
                "code": "e-orders-0001",
                "description": "RMS validation failed",
            },
            400,
            "XTS HTTP 400: e-orders-0001: RMS validation failed",
        ),
        (
            200,
            {
                "type": "error",
                "code": "e-orders-0002",
                "description": "Invalid instrument",
            },
            502,
            "XTS HTTP 200: e-orders-0002: Invalid instrument",
        ),
        (
            200,
            {"type": "success", "result": {}},
            502,
            "XTS HTTP 200: XTS reported order success but did not return result.AppOrderID",
        ),
    ],
)
def test_place_order_preserves_xts_error_and_rejects_invalid_success(
    monkeypatch, status_code, body, expected_status, expected_message
):
    (response, result, order_id), _ = _run_order(monkeypatch, status_code, body)

    assert response.status == expected_status
    assert result["message"].startswith(expected_message)
    assert order_id is None
