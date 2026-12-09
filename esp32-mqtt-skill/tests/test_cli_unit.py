"""Offline unit checks for timing and range logic used by mqtt_control.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mqtt_control


assert mqtt_control.state_wait_window(1, 1) == 42
assert mqtt_control.state_wait_window(20, 1) == 80
assert mqtt_control.state_wait_window(0, 1) == 1
assert mqtt_control.state_wait_window(86400, 1) == 300
print("PASS  cli unit: state wait covers DB-sync timeout and caps at 300 s")
