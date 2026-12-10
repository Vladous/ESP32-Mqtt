#!/usr/bin/env python3
"""Control ESP32-Mqtt devices over the configured MQTT broker."""

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

CONFIG_TEMPLATE = """\
# ESP32-Mqtt controller configuration (CLI side).
# The ESP32 firmware has its own broker setting (captive portal) and connects
# anonymously - MQTT_USER/MQTT_PASS below are only for this CLI, leave empty
# if the broker allows anonymous access.
MQTT_BROKER=192.168.1.10
MQTT_PORT=1883
MQTT_USER=
MQTT_PASS=
# Device command topic = DeskName value from the firmware's config.h
DEVICE_TOPIC=Svetlo_05
"""

DEVICE_BITS = [
    (0x01, "LED1"),
    (0x02, "LED2"),
    (0x04, "LED3"),
    (0x08, "RGB"),
    (0x10, "RELAY"),
]

# Client-only ranges; firmware settings are not range-validated.
SETTINGS_KEYS = {
    "CekejOdeslat": (float, 1, 86400),      # state-report interval (s), needs restart
    "CekejMereni": (float, 0.5, 3600),      # sensor-measure interval (s), needs restart
    "KalibrT": (float, 0.01, 100),          # temperature calibration divisor
    "KalibrV": (float, 0.01, 100),          # humidity calibration divisor
    "ClapThreshold": (int, 1, 4094),        # clap detection delta over average
    "DistanceSet": (int, 2, 250),           # wave-sensor trigger distance
    "NightStartHour": (int, 0, 23),
    "NightStartMin": (int, 0, 59),
    "NightEndHour": (int, 0, 23),
    "NightEndMin": (int, 0, 59),
    "NightKontrolLed": (bool, None, None),
    "NightKontrolLedEnable": (bool, None, None),
    "TempUnit": (("C", "F"), None, None),
    "DistanceUnit": (("cm", "inch"), None, None),
}

RESTART_KEYS = ("CekejOdeslat", "CekejMereni")
DB_SYNC_TIMEOUT_SECONDS = 30
STATE_WAIT_SAFETY_SECONDS = 10
MAX_STATE_WAIT_SECONDS = 300


def state_wait_window(cycle_seconds, minimum=8):
    """Bound the wait for state deferred during boot DB sync."""
    try:
        cycle = float(cycle_seconds or 0)
    except (TypeError, ValueError):
        cycle = 0
    if cycle <= 0:
        return min(minimum, MAX_STATE_WAIT_SECONDS)
    boot_window = DB_SYNC_TIMEOUT_SECONDS + 2 * cycle + STATE_WAIT_SAFETY_SECONDS
    return min(max(minimum, boot_window), MAX_STATE_WAIT_SECONDS)


def default_config_path():
    if os.name == "nt":
        base = Path(os.getenv("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.getenv("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "esp32-mqtt" / ".env"


def read_env_file(path):
    """Parse KEY=VALUE settings."""
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def init_config(path):
    if path.is_file():
        print(f"Config file already exists: {path}")
        print("Edit it in a text editor to change settings.")
        _fix_perms(path)
        return
    # Never chmod a pre-existing parent supplied through --config.
    created_dir = not path.parent.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    if created_dir and os.name != "nt":
        os.chmod(path.parent, 0o700)
    # O_EXCL and mode 600 avoid a world-readable creation window.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(CONFIG_TEMPLATE)
    print(f"Created config file: {path}")
    print("Edit it with your broker address, port, optional credentials and the "
          "device topic (DeskName from config.h).")


def _fix_perms(path):
    """Tighten POSIX config permissions."""
    if os.name == "nt":
        return
    if path.stat().st_mode & 0o077:
        os.chmod(path, 0o600)
        print(f"Tightened permissions of {path} to 600.")
    if path.parent == default_config_path().parent and path.parent.stat().st_mode & 0o077:
        os.chmod(path.parent, 0o700)


def check_config(path):
    """Validate config without printing its password."""
    print(f"Config file: {path}")
    if not path.is_file():
        sys.exit("Missing. Run 'init' to create it.")
    _fix_perms(path)
    values = read_env_file(path)
    problems = 0
    for key in ("MQTT_BROKER", "MQTT_PORT", "MQTT_USER", "MQTT_PASS", "DEVICE_TOPIC"):
        val = values.get(key, "")
        shown = ("(set)" if val else "(empty)") if key == "MQTT_PASS" else (val or "(empty)")
        print(f"  {key} = {shown}")
    if not values.get("MQTT_BROKER"):
        print("  PROBLEM: MQTT_BROKER is required."); problems += 1
    port = values.get("MQTT_PORT", "1883")
    if not (port.isdigit() and 1 <= int(port) <= 65535):
        print(f"  PROBLEM: MQTT_PORT '{port}' is not 1-65535."); problems += 1
    if not values.get("DEVICE_TOPIC"):
        print("  PROBLEM: DEVICE_TOPIC is empty (or pass --topic)."); problems += 1
    if problems:
        sys.exit(1)
    print("Config OK.")


def load_config(config_arg):
    path = Path(config_arg) if config_arg else default_config_path()
    file_values = read_env_file(path) if path.is_file() else {}

    def get(key, default=""):
        return os.environ.get(key) or file_values.get(key) or default

    broker = get("MQTT_BROKER")
    if not broker:
        sys.exit(f"MQTT_BROKER is not configured. Run 'init' to create {path}, "
                 "then edit it with your broker address.")
    port_raw = get("MQTT_PORT", "1883")
    try:
        port = int(port_raw)
    except ValueError:
        port = -1
    if not 1 <= port <= 65535:
        sys.exit(f"Invalid MQTT_PORT '{port_raw}' - must be a number 1-65535.")
    return {
        "broker": broker,
        "port": port,
        "user": get("MQTT_USER") or None,
        "password": get("MQTT_PASS") or None,
        "topic": get("DEVICE_TOPIC"),
        "config_path": path,
    }


def make_client(cfg):
    try:
        import paho.mqtt.client as mqtt  # lazy: init/--help work without it
    except ImportError:
        sys.exit("Missing dependency: python -m pip install paho-mqtt")
    try:  # paho-mqtt >= 2.0
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:  # paho-mqtt 1.x
        client = mqtt.Client()
    if cfg["user"]:
        client.username_pw_set(cfg["user"], cfg["password"])
    try:
        client.connect(cfg["broker"], cfg["port"], keepalive=30)
    except OSError as exc:
        sys.exit(f"Cannot connect to MQTT broker {cfg['broker']}:{cfg['port']}: "
                 f"{exc}\nCheck MQTT_BROKER/MQTT_PORT in {cfg['config_path']} "
                 "and that the broker is running.")
    return client


def publish(cfg, payload):
    client = make_client(cfg)
    client.loop_start()
    info = client.publish(cfg["topic"], json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    client.loop_stop()
    client.disconnect()
    if not info.is_published():
        sys.exit("Publish failed (no broker confirmation). If the broker needs "
                 "auth, set MQTT_USER/MQTT_PASS in the config file.")
    print(f"Command sent to topic '{cfg['topic']}': {json.dumps(payload)}")
    print(
        "Broker confirmed delivery (QoS 1) - this does NOT prove the device "
        "executed it; verify with 'status'."
    )


def subscribe_ready(client, topic):
    """Start the loop and wait for SUBACK."""
    subscribed = threading.Event()
    client.on_subscribe = lambda *_args: subscribed.set()
    client.loop_start()
    client.subscribe(topic, qos=1)
    if not subscribed.wait(10):
        client.loop_stop()
        client.disconnect()
        sys.exit("Broker did not confirm the MQTT subscription within 10 s.")


def control_and_observe(cfg, payload, wait_seconds=8):
    """Subscribe before sending and allow time for boot DB sync."""
    observed = {"state": None, "settings": None}
    sent_at = [None]

    def on_message(_client, _userdata, msg, *_args):
        record_control_message(observed, sent_at, msg.payload)

    client = make_client(cfg)
    client.on_message = on_message
    subscribe_ready(client, cfg["topic"])
    # Learn the device's reporting interval before sending.
    client.publish(cfg["topic"], json.dumps({"settings": "get"}), qos=1)
    settings_deadline = time.monotonic() + 3
    while observed["settings"] is None and time.monotonic() < settings_deadline:
        time.sleep(0.05)

    sent_at[0] = time.monotonic()
    info = client.publish(cfg["topic"], json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    if not info.is_published():
        client.loop_stop()
        client.disconnect()
        sys.exit("Publish failed (no broker confirmation). Check broker access/auth.")
    print(f"Command sent to topic '{cfg['topic']}': {json.dumps(payload)}")
    print("Broker confirmed delivery (QoS 1); waiting for a device state report.")
    wait_window = state_wait_window(
        (observed["settings"] or {}).get("CekejOdeslat"), wait_seconds
    )
    deadline = time.monotonic() + wait_window
    while observed["state"] is None and time.monotonic() < deadline:
        time.sleep(0.05)
    client.loop_stop()
    client.disconnect()
    if observed["state"] is None:
        print("Verification: no state report observed after command - NOT confirmed.")
    else:
        print("State report observed after command (not a command-specific ACK):")
        print(json.dumps(observed["state"], ensure_ascii=False, indent=2))


def decode_device_list(bitmask):
    """Translate a DeviceType bitmask."""
    try:
        mask = int(bitmask)
    except (TypeError, ValueError):
        return None
    return [name for bit, name in DEVICE_BITS if mask & bit]


def classify_message(doc):
    """Classify a device-topic JSON message."""
    if not isinstance(doc, dict):
        return "other"
    if doc.get("settingsWrite") == "setResult":
        return "settingsWrite"
    if doc.get("settings") in ("get", "set"):
        return "request"   # our own (or another controller's) request
    if "deviceList" in doc or "ip" in doc or "Verze" in doc:
        return "settings"  # reply to {"settings":"get"}
    if "devices" in doc or "signal" in doc:
        return "state"
    if "device" in doc and "state" in doc:
        return "command"   # control command from another controller
    return "other"


def record_control_message(observed, sent_at, payload, received_at=None):
    """Capture settings and only accept post-publish state."""
    try:
        doc = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
        return
    kind = classify_message(doc)
    if kind == "settings":
        observed["settings"] = doc
    elif kind == "state" and sent_at[0] is not None:
        now = time.monotonic() if received_at is None else received_at
        if now >= sent_at[0]:
            observed["state"] = doc


def status(cfg, timeout):
    """Request settings and wait for state, including the boot DB-sync window."""
    result = {
        "settings": None,         # reply to {"settings":"get"}
        "enabled_devices": None,  # from settings.deviceList
        "state": None,            # periodic state report
        "other_messages": [],     # anything else on the topic
        "note": None,             # set when the result is partial
    }

    def on_message(_client, _userdata, msg, *_args):
        raw = msg.payload.decode("utf-8", errors="replace")
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError:
            result["other_messages"].append(raw)
            return
        kind = classify_message(doc)
        if kind == "settings":
            result["settings"] = doc
            result["enabled_devices"] = decode_device_list(doc.get("deviceList"))
        elif kind == "state":
            result["state"] = doc
        elif kind in ("other", "command"):
            result["other_messages"].append(doc)

    client = make_client(cfg)
    client.on_message = on_message
    subscribe_ready(client, cfg["topic"])
    client.publish(cfg["topic"], json.dumps({"settings": "get"}), qos=1)

    start = time.monotonic()
    wait_cap = min(timeout, 300)
    deadline = start + wait_cap
    extended = False
    while time.monotonic() < deadline:
        if result["settings"] is not None and result["state"] is not None:
            break
        if result["settings"] is not None and not extended:
            extended = True
            try:
                cycle = float(result["settings"].get("CekejOdeslat") or 0)
            except (TypeError, ValueError):
                cycle = 0
            if cycle > 0:
                window = state_wait_window(cycle, timeout)
                deadline = max(deadline, min(start + window, start + 300))
        time.sleep(0.1)

    client.loop_stop()
    client.disconnect()

    if result["settings"] is None and result["state"] is None:
        sys.exit(
            f"No reply from device on topic '{cfg['topic']}' within {wait_cap:g}s. "
            "Check: device powered and on Wi-Fi, DEVICE_TOPIC matches DeskName, "
            "device and this machine on the same broker."
        )
    if result["state"] is None:
        cycle = (result["settings"] or {}).get("CekejOdeslat", "CekejOdeslat")
        result["note"] = (
            f"Settings received but no state report in the wait window. This "
            f"device reports every {cycle} s; after a fresh boot the first "
            "report may be delayed by DB-sync timeout/retries and report cycles. "
            "Re-run status later or "
            "with a longer --timeout."
        )
    elif result["settings"] is None:
        result["note"] = (
            f"State report received but no settings reply within {timeout}s; "
            "device configuration is unknown."
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


def coerce_setting(key, value):
    """Validate a setting key, type, and client-side safety range."""
    if key not in SETTINGS_KEYS:
        valid = ", ".join(sorted(SETTINGS_KEYS))
        sys.exit(f"Unknown setting '{key}'. Supported keys: {valid}")
    rule, low, high = SETTINGS_KEYS[key]
    if isinstance(rule, tuple):  # restricted string values
        if value not in rule:
            sys.exit(f"Invalid value for {key}: '{value}'. Allowed: {', '.join(rule)}")
        return value
    if rule is bool:
        lowered = value.lower()
        if lowered in ("true", "1", "on", "yes"):
            return True
        if lowered in ("false", "0", "off", "no"):
            return False
        sys.exit(f"Invalid boolean for {key}: '{value}'. Use true/false.")
    try:
        number = rule(value)
    except ValueError:
        sys.exit(f"Invalid {rule.__name__} value for {key}: '{value}'")
    if number != number or number in (float("inf"), float("-inf")):
        sys.exit(f"Invalid {rule.__name__} value for {key}: '{value}'")
    if low is not None and not low <= number <= high:
        sys.exit(f"Value for {key} out of range: {number}. Allowed: {low} to {high}.")
    return number


def record_settings_reply(replies, doc):
    """Accept only the settings response correlated with our pending request."""
    request_id = replies["settingsRequestId"]
    if request_id is not None and doc.get("requestId") == request_id:
        replies["settings"] = doc


def verify_setting(cfg, key, expected):
    """Require correlated NVS and runtime read-backs after a setting change."""
    request_id = time.monotonic_ns()
    replies = {"write": None, "settings": None, "settingsRequestId": None}

    def on_message(_client, _userdata, msg, *_args):
        try:
            doc = json.loads(msg.payload)
        except json.JSONDecodeError:
            return
        kind = classify_message(doc)
        if kind == "settingsWrite" and doc.get("requestId") == request_id:
            replies["write"] = doc
        elif kind == "settings":
            record_settings_reply(replies, doc)

    client = make_client(cfg)
    client.on_message = on_message
    try:
        subscribe_ready(client, cfg["topic"])
        payload = {"settings": "set", key: expected, "requestId": request_id}
        info = client.publish(cfg["topic"], json.dumps(payload), qos=1)
        info.wait_for_publish(timeout=10)
        if not info.is_published():
            print("Verification: settings command was not delivered - NOT confirmed.")
            return False
        print(f"Command sent to topic '{cfg['topic']}': {json.dumps(payload)}")
        print("Broker confirmed delivery (QoS 1); waiting for NVS read-back.")

        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and replies["write"] is None:
            time.sleep(0.05)
        write_reply = replies["write"]
        if write_reply is None:
            print("Verification: no correlated NVS read-back in 10 s - NOT confirmed.")
            return False
        if (not write_reply.get("nvsVerified")
                or write_reply.get("checked", {}).get(key) is not True):
            print(f"Verification: NVS write/read-back failed for {key} - NOT confirmed.")
            return False

        replies["settings"] = None
        replies["settingsRequestId"] = time.monotonic_ns()
        client.publish(cfg["topic"], json.dumps({
            "settings": "get", "requestId": replies["settingsRequestId"]
        }), qos=1)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and replies["settings"] is None:
            time.sleep(0.05)
        reply = replies["settings"]
        if reply is None or key not in reply:
            print(f"Verification: NVS read-back passed, runtime reply lacks {key} - NOT confirmed.")
            return False
        if reply[key] != expected and str(reply[key]) != str(expected):
            print(f"Verification: NVS read-back passed, runtime {key} is {reply[key]}, "
                  f"expected {expected} - NOT confirmed.")
            return False
        print(f"Verification: {key} = {reply[key]} - runtime and NVS read-back confirmed.")
        return True
    finally:
        client.loop_stop()
        client.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--topic", help="Override DEVICE_TOPIC from the config file")
    parser.add_argument("--config", help="Path to an alternative config file")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create the per-user config file")
    sub.add_parser("check-config", help="Validate the config file")

    p_led = sub.add_parser("led", help="Control a white LED")
    p_led.add_argument("target", choices=["LED1", "LED2", "LED3"])
    p_led.add_argument("state", choices=["on", "off"])
    p_led.add_argument("--brightness", type=int, metavar="0-255")

    p_rgb = sub.add_parser("rgb", help="Control the RGB LED")
    p_rgb.add_argument("state", choices=["on", "off"])
    p_rgb.add_argument("--color", type=int, nargs=3, metavar=("R", "G", "B"))

    p_relay = sub.add_parser("relay", help="Control the relay")
    p_relay.add_argument("state", choices=["on", "off"])

    p_status = sub.add_parser("status", help="Read device settings and state (JSON)")
    p_status.add_argument("--timeout", type=float, default=35.0)

    p_set = sub.add_parser("set", help="Change a device setting (validated)")
    p_set.add_argument("key", help="e.g. CekejOdeslat, TempUnit, NightStartHour")
    p_set.add_argument("value")
    p_set.add_argument("--no-verify", action="store_true",
                       help="Skip reading the setting back")

    p_raw = sub.add_parser("raw", help="Publish a raw JSON payload")
    p_raw.add_argument("json", help='e.g. \'{"help":1}\'')

    args = parser.parse_args()

    if args.command == "init":
        init_config(Path(args.config) if args.config else default_config_path())
        return
    if args.command == "check-config":
        check_config(Path(args.config) if args.config else default_config_path())
        return

    cfg = load_config(args.config)
    if args.topic:
        cfg["topic"] = args.topic
    if not cfg["topic"]:
        sys.exit(
            f"DEVICE_TOPIC is not set (in {cfg['config_path']}) and --topic "
            "was not given."
        )

    if args.command == "led":
        if args.brightness is not None and not 0 <= args.brightness <= 255:
            sys.exit("Brightness must be 0-255.")
        payload = {"device": args.target, "state": args.state}
        if args.brightness is not None:
            payload["brightness"] = args.brightness
        control_and_observe(cfg, payload)
    elif args.command == "rgb":
        payload = {"device": "RGB", "state": args.state}
        if args.color:
            if any(not 0 <= v <= 255 for v in args.color):
                sys.exit("Each RGB component must be 0-255.")
            payload["spectrumRGB"] = args.color
        control_and_observe(cfg, payload)
    elif args.command == "relay":
        control_and_observe(cfg, {"device": "RELAY", "state": args.state})
    elif args.command == "status":
        if not (args.timeout > 0 and args.timeout < float("inf")):  # rejects nan too
            sys.exit("--timeout must be a positive finite number of seconds.")
        status(cfg, args.timeout)
    elif args.command == "set":
        value = coerce_setting(args.key, args.value)
        if args.key == "DistanceSet" and value > 100:
            print("Warning: in 'inch' mode values above ~100 exceed the "
                  "sensor's range (~255 cm).")
        if args.no_verify:
            publish(cfg, {"settings": "set", args.key: value})
        elif not verify_setting(cfg, args.key, value):
            sys.exit(1)
        if args.key in RESTART_KEYS:
            print(f"Note: the firmware applies {args.key} only after a device restart.")
    elif args.command == "raw":
        try:
            payload = json.loads(args.json)
        except json.JSONDecodeError as exc:
            sys.exit(f"Invalid JSON payload: {exc}")
        # Keep raw MQTT from bypassing the validated settings path.
        if isinstance(payload, dict) and payload.get("settings") == "set":
            sys.exit("Refusing raw settings:set - use the validated 'set' subcommand.")
        publish(cfg, payload)


if __name__ == "__main__":
    main()
