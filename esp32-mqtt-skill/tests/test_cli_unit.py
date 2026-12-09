"""Offline unit checks for timing and range logic used by mqtt_control.py."""
import contextlib
import io
import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mqtt_control


assert mqtt_control.state_wait_window(1, 1) == 42
assert mqtt_control.state_wait_window(20, 1) == 80
assert mqtt_control.state_wait_window(0, 1) == 1
assert mqtt_control.state_wait_window(86400, 1) == 300

observed = {"settings": None, "state": None}
sent_at = [None]
mqtt_control.record_control_message(
    observed, sent_at,
    b'{"ip":"192.168.1.42","CekejOdeslat":1,"deviceList":8}'
)
assert observed["settings"]["CekejOdeslat"] == 1
mqtt_control.record_control_message(observed, sent_at, b'{"devices":[]}')
assert observed["state"] is None
sent_at[0] = 10
mqtt_control.record_control_message(observed, sent_at, b'{"devices":[]}', 9)
assert observed["state"] is None
mqtt_control.record_control_message(observed, sent_at, b'{"devices":[]}', 11)
assert observed["state"] == {"devices": []}


class PublishInfo:
    def wait_for_publish(self, timeout=None):
        pass

    def is_published(self):
        return True


class FakeClient:
    def __init__(self):
        self.on_message = None
        self.published = []

    def publish(self, topic, payload, qos=0):
        message = json.loads(payload)
        self.published.append(message)
        if message.get("settings") == "get":
            reply = {"deviceList": 8, "CekejOdeslat": 1}
            self.on_message(self, None, SimpleNamespace(
                payload=json.dumps(reply).encode()
            ))
        elif message.get("device") == "RGB":
            state = {"devices": [{"device": "RGB", "state": "on"}]}
            threading.Timer(0.01, lambda: self.on_message(
                self, None, SimpleNamespace(payload=json.dumps(state).encode())
            )).start()
        return PublishInfo()

    def loop_stop(self):
        pass

    def disconnect(self):
        pass


fake_client = FakeClient()
wait_arguments = []
original_make_client = mqtt_control.make_client
original_subscribe_ready = mqtt_control.subscribe_ready
original_wait_window = mqtt_control.state_wait_window
mqtt_control.make_client = lambda _cfg: fake_client
mqtt_control.subscribe_ready = lambda _client, _topic: None
mqtt_control.state_wait_window = lambda cycle, minimum: (
    wait_arguments.append((cycle, minimum)) or 0.2
)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        mqtt_control.control_and_observe(
            {"topic": "test"}, {"device": "RGB", "state": "on"}
        )
finally:
    mqtt_control.make_client = original_make_client
    mqtt_control.subscribe_ready = original_subscribe_ready
    mqtt_control.state_wait_window = original_wait_window

assert fake_client.published == [
    {"settings": "get"}, {"device": "RGB", "state": "on"}
]
assert wait_arguments == [(1, 8)]
print("PASS  cli unit: DB-sync timing and command observation sequence")
