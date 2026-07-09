import json

import pytest

from sim.consumer import consume


class _FakeMsg:
    def __init__(self, value):
        self._value = value

    def error(self):
        return None

    def value(self):
        return self._value


class _FakeErrorMsg:
    def error(self):
        return "kafka error: broker down"

    def value(self):
        raise AssertionError("value() should not be called when error() is set")


class FakeKafkaConsumer:
    def __init__(self, messages):
        self._messages = list(messages)
        self.subscribed = None
        self.closed = False

    def subscribe(self, topics):
        self.subscribed = topics

    def poll(self, timeout):
        return self._messages.pop(0) if self._messages else None

    def close(self):
        self.closed = True


def test_consume_decodes_json_values_offline():
    payloads = [json.dumps({"vessel_id": "ferry-1", "heave_m": 0.5}).encode(),
                json.dumps({"vessel_id": "ferry-1", "heave_m": 0.7}).encode()]
    fake = FakeKafkaConsumer([_FakeMsg(p) for p in payloads])
    out = consume(topic="vessel.telemetry", max_messages=2, consumer=fake)
    assert fake.subscribed == ["vessel.telemetry"]
    assert [r["heave_m"] for r in out] == [0.5, 0.7]
    assert fake.closed is True


def test_consume_raises_on_message_error_offline():
    fake = FakeKafkaConsumer([_FakeErrorMsg()])
    with pytest.raises(RuntimeError):
        consume(topic="vessel.telemetry", max_messages=1, consumer=fake)
    assert fake.closed is True


@pytest.mark.integration
def test_end_to_end_produce_then_consume():
    # requires `make kafka-up`
    from sim.producer import run as produce_run
    n = produce_run(duration=0.5, dt=0.1, seed=1, source="constant", speed=0.0,
                    vessel_id="e2e")
    out = consume(topic="vessel.telemetry", group_id="e2e-test", max_messages=n)
    assert len(out) >= 1
    assert any(r["vessel_id"] == "e2e" for r in out)
