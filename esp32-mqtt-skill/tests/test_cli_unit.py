"""Offline unit checks for timing and range logic used by mqtt_control.py."""
import ast
import contextlib
import io
import json
import sys
import threading
import tokenize
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mqtt_control

script_path = Path(mqtt_control.__file__)
source = script_path.read_text(encoding="utf-8")
tree = ast.parse(source)
docstrings = sum(
    len(ast.get_docstring(node, clean=False))
    for node in ast.walk(tree)
    if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
    and ast.get_docstring(node, clean=False)
)
comments = sum(
    len(token.string) + 1
    for token in tokenize.generate_tokens(io.StringIO(source).readline)
    if token.type == tokenize.COMMENT
)
data_names = {
    "CONFIG_TEMPLATE", "DEVICE_BITS", "SETTINGS_KEYS", "RESTART_KEYS",
    "DB_SYNC_TIMEOUT_SECONDS", "STATE_WAIT_SAFETY_SECONDS",
    "MAX_STATE_WAIT_SECONDS",
}
literal_data = sum(
    len(ast.get_source_segment(source, node) or "")
    for node in tree.body
    if isinstance(node, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id in data_names
            for target in node.targets)
)
logic_bytes = len(source.encode("utf-8")) - docstrings - comments - literal_data
assert logic_bytes < 20 * 1024, f"CLI logic estimate is {logic_bytes} bytes"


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

pending_settings = {"settings": None, "settingsRequestId": None}
mqtt_control.record_settings_reply(pending_settings, {"NightStartHour": 22})
assert pending_settings["settings"] is None
pending_settings["settingsRequestId"] = 123
mqtt_control.record_settings_reply(
    pending_settings, {"requestId": 122, "NightStartHour": 21}
)
assert pending_settings["settings"] is None
mqtt_control.record_settings_reply(
    pending_settings, {"requestId": 123, "NightStartHour": 22}
)
assert pending_settings["settings"]["NightStartHour"] == 22


class PublishInfo:
    def wait_for_publish(self, timeout=None):
        pass

    def is_published(self):
        return True


class FakeClient:
    def __init__(self, boot=False, nvs_ok=True):
        self.on_message = None
        self.published = []
        self.boot = boot
        self.nvs_ok = nvs_ok

    def publish(self, topic, payload, qos=0):
        message = json.loads(payload)
        self.published.append(message)
        if message.get("settings") == "get":
            reply = {"deviceList": 8, "CekejOdeslat": 20 if self.boot else 1,
                     "NightStartHour": 22}
            if "requestId" in message:
                reply["requestId"] = message["requestId"]
            self.on_message(self, None, SimpleNamespace(
                payload=json.dumps(reply).encode()
            ))
            if self.boot:
                fallback = {
                    "device": "Svetlo_05", "action": "dbSyncResult",
                    "status": "timeout", "fallback": "localDefault",
                }
                state = {"devices": [{"device": "RGB", "state": "on"}]}
                threading.Timer(0.01, lambda: self.on_message(
                    self, None, SimpleNamespace(payload=json.dumps(fallback).encode())
                )).start()
                threading.Timer(0.04, lambda: self.on_message(
                    self, None, SimpleNamespace(payload=json.dumps(state).encode())
                )).start()
        elif message.get("settings") == "set":
            key = next(k for k in message if k not in ("settings", "requestId"))
            reply = {
                "settingsWrite": "setResult",
                "requestId": message["requestId"],
                "nvsVerified": self.nvs_ok,
                "checked": {key: self.nvs_ok},
            }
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

boot_client = FakeClient(boot=True)
mqtt_control.make_client = lambda _cfg: boot_client
mqtt_control.subscribe_ready = lambda _client, _topic: None
try:
    with contextlib.redirect_stdout(io.StringIO()) as output:
        mqtt_control.status({"topic": "test"}, 0.01)
    boot_result = json.loads(output.getvalue())
finally:
    mqtt_control.make_client = original_make_client
    mqtt_control.subscribe_ready = original_subscribe_ready
assert boot_result["settings"]["CekejOdeslat"] == 20
assert boot_result["state"]["devices"][0]["state"] == "on"
assert boot_result["other_messages"][0]["action"] == "dbSyncResult"

write_client = FakeClient()
mqtt_control.make_client = lambda _cfg: write_client
mqtt_control.subscribe_ready = lambda _client, _topic: None
try:
    with contextlib.redirect_stdout(io.StringIO()):
        assert mqtt_control.verify_setting({"topic": "test"}, "NightStartHour", 22)
finally:
    mqtt_control.make_client = original_make_client
    mqtt_control.subscribe_ready = original_subscribe_ready
assert write_client.published[0]["settings"] == "set"
assert write_client.published[1]["settings"] == "get"
assert isinstance(write_client.published[1]["requestId"], int)

failed_write = FakeClient(nvs_ok=False)
mqtt_control.make_client = lambda _cfg: failed_write
mqtt_control.subscribe_ready = lambda _client, _topic: None
try:
    with contextlib.redirect_stdout(io.StringIO()):
        assert not mqtt_control.verify_setting({"topic": "test"}, "NightStartHour", 22)
finally:
    mqtt_control.make_client = original_make_client
    mqtt_control.subscribe_ready = original_subscribe_ready
print(f"PASS  cli logic estimate: {logic_bytes} bytes (<20 KiB)")
print("PASS  cli unit: delayed DB-sync state and correlated NVS verification")
