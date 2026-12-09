"""Offline unit checks for timing and range logic used by mqtt_control.py."""
import sys
from pathlib import Path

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
print("PASS  cli unit: DB-sync timing and pre-command settings capture")
