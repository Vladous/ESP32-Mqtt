"""POSIX-only config permission checks for mqtt_control.py."""
import contextlib
import io
import os
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mqtt_control


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


with tempfile.TemporaryDirectory(prefix="esp32-mqtt-posix-") as temp_dir:
    root = Path(temp_dir)

    created = root / "new-config" / ".env"
    with contextlib.redirect_stdout(io.StringIO()):
        mqtt_control.init_config(created)
    assert mode(created.parent) & 0o077 == 0
    assert mode(created) & 0o077 == 0

    existing_dir = root / "existing-config"
    existing_dir.mkdir(mode=0o700)
    existing = existing_dir / ".env"
    existing.write_text(
        "MQTT_BROKER=localhost\nMQTT_PORT=1883\nMQTT_USER=\n"
        "MQTT_PASS=\nDEVICE_TOPIC=unit-test\n",
        encoding="utf-8",
    )
    os.chmod(existing, 0o644)
    with contextlib.redirect_stdout(io.StringIO()):
        mqtt_control.check_config(existing)
    assert mode(existing) == 0o600

print("PASS POSIX config permissions: new file/directory and existing file")
