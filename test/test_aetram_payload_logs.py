"""Tests for the authenticated Aetram XTS payload-log tail."""

import json
import logging

from blueprints import log as log_blueprint
from utils.logging import (
    AetramOrderPayloadFilter,
    AetramOrderPayloadFormatter,
    AETRAM_XTS_ORDER_PAYLOAD,
)


def test_payload_filter_only_accepts_tagged_order_records():
    payload_filter = AetramOrderPayloadFilter()
    tagged = logging.LogRecord("aetram", logging.INFO, __file__, 1, "payload", (), None)
    tagged.aetram_xts_order_payload = True
    untagged = logging.LogRecord("aetram", logging.INFO, __file__, 1, "other", (), None)

    assert payload_filter.filter(tagged)
    assert not payload_filter.filter(untagged)


def test_payload_formatter_writes_timestamp_and_json_body():
    body = {"exchangeSegment": "NSECM", "orderQuantity": 2}
    message = "Aetram XTS POST /orders payload: " + json.dumps(body)
    record = logging.LogRecord("aetram", logging.INFO, __file__, 1, message, (), None)

    formatted = json.loads(AetramOrderPayloadFormatter().format(record))

    assert formatted["payload"] == body
    assert formatted["timestamp"]


def test_payload_tail_reads_rotated_then_active_entries(monkeypatch, tmp_path):
    active = tmp_path / "aetram_xts_orders.jsonl"
    rotated = tmp_path / "aetram_xts_orders.jsonl.2026-12-21"
    rotated.write_text(
        json.dumps({"timestamp": "yesterday", "payload": {"orderQuantity": 1}}) + "\n",
        encoding="utf-8",
    )
    active.write_text(
        "\n".join(
            [
                json.dumps({"timestamp": "today-1", "payload": {"orderQuantity": 2}}),
                json.dumps({"timestamp": "today-2", "payload": {"orderQuantity": 3}}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(log_blueprint, "aetram_xts_payload_log_path", lambda: active)

    entries = log_blueprint.read_aetram_xts_payload_tail(limit=2)

    assert [entry["timestamp"] for entry in entries] == ["today-1", "today-2"]


def test_payload_marker_name_is_stable():
    assert AETRAM_XTS_ORDER_PAYLOAD == "aetram_xts_order_payload"
