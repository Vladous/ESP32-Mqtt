#!/usr/bin/env python3
"""CLI for controlling ESP32-Mqtt devices over MQTT.

Self-contained: needs only Python 3.9+ and the 'paho-mqtt' package
(install with: python -m pip install paho-mqtt).

Configuration lives in a persistent per-user file (this script may be executed
from a temporary location, so nothing is stored next to it):
  - Windows:     %APPDATA%\\esp32-mqtt\\.env
  - Linux/macOS: $XDG_CONFIG_HOME/esp32-mqtt/.env (default ~/.config/esp32-mqtt/.env)
Run 'init' to create the file, then edit it in a text editor. Never pass the
password as a command-line argument. Environment variables (MQTT_BROKER,
MQTT_PORT, MQTT_USER, MQTT_PASS, DEVICE_TOPIC) override the file; --config
points to an alternative file. Credentials are never printed.

Network access: this script connects ONLY to the MQTT broker the user
configured. It contacts no other endpoints and downloads nothing at runtime.

Note: the CLI supports broker authentication (MQTT_USER/MQTT_PASS), but the
ESP32-Mqtt firmware itself connects anonymously and without TLS - use a
private broker on a trusted network only.

Examples:
    python mqtt_control.py init
    python mqtt_control.py relay on
    python mqtt_control.py led LED1 on --brightness 180
    python mqtt_control.py rgb on --color 255 0 128
    python mqtt_control.py status
    python mqtt_control.py set CekejOdeslat 60
    python mqtt_control.py raw '{"help":1}'
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

# Template written by 'init'. Embedded here because this script must be
# self-contained (it cannot read other files of the skill package).
CONFIG_TEMPLATE = """\
# ESP32-Mqtt controller configuration
# MQTT broker connection (used by the CLI; the ESP32 firmware has its own
# broker setting entered in its captive portal and connects anonymously).
MQTT_BROKER=192.168.1.10
MQTT_PORT=1883
# Leave empty if the broker allows anonymous access for this CLI too
MQTT_USER=
MQTT_PASS=
# Device command topic = DeskName value from the firmware's config.h
DEVICE_TOPIC=Svetlo_05
"""

# DeviceType bitmask used by the firmware (config.h)
DEVICE_BITS = [
    (0x01, "LED1"),
    (0x02, "LED2"),
    (0x04, "LED3"),
    (0x08, "RGB"),
    (0x10, "RELAY"),
]

# Whitelist of settings:set keys the firmware accepts: type and value range.
# Ranges derived from the firmware sources:
#  - ClapThreshold is an offset over a running average of a 12-bit ADC reading
#    (analogReadResolution(12) -> 0-4095).
#  - KalibrT/KalibrV are DIVISORS of the raw DHT readings - they must be
#    positive (zero would divide by zero).
#  - DistanceSet: the HC-SR04 pulseIn timeout of 15 ms caps measurable distance
#    at ~255 cm and detection requires a value above 1; in inch mode the
#    physical maximum is ~100.
#  - CekejOdeslat/CekejMereni feed Ticker timers attached once at boot, so the
#    firmware applies a change only after a device restart.
# Note: CekejDetectClap is stored by the firmware but currently unused by the
# clap-detection logic (it uses a fixed 500 ms window), so it is not offered.
SETTINGS_KEYS = {
    "CekejOdeslat": (float, 1, 86400),      # state-report interval (s), needs restart
    "CekejMereni": (float, 0.5, 3600),      # sensor-measure interval (s), needs restart
    "KalibrT": (float, 0.01, 100),          # temperature calibration divisor
    "KalibrV": (float, 0.01, 100),          # humidity calibration divisor
    "ClapThreshold": (int, 1, 4095),        # clap detection level (12-bit ADC)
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

# Keys the firmware only applies after a reboot (Ticker timers attach at boot).
RESTART_KEYS = ("CekejOdeslat", "CekejMereni")


def default_config_path():
    if os.name == "nt":
        base = Path(os.getenv("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.getenv("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "esp32-mqtt" / ".env"


def read_env_file(path):
    """Parse a simple KEY=VALUE file (comments and blank lines ignored)."""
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
        print("Edit it in a text editor to change broker or device settings.")
        return
    # Restrict permissions so other local users cannot read MQTT_PASS
    # (chmod is a no-op concept on Windows, where profile ACLs apply).
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(path.parent, 0o700)
    path.write_text(CONFIG_TEMPLATE, encoding="utf-8")
    if os.name != "nt":
        os.chmod(path, 0o600)
    print(f"Created config file: {path}")
    print("Open it in a text editor and fill in your MQTT broker address, port,")
    print("optional credentials and the device topic (DeskName from config.h).")


def load_config(config_arg):
    path = Path(config_arg) if config_arg else default_config_path()
    file_values = read_env_file(path) if path.is_file() else {}

    def get(key, default=""):
        # Environment variables take precedence over the config file.
        return os.environ.get(key) or file_values.get(key) or default

    broker = get("MQTT_BROKER")
    if not broker:
        sys.exit(
            f"MQTT_BROKER is not configured. Run '{Path(sys.argv[0]).name} init' "
            f"to create {path}, then edit it with your broker address."
        )
    return {
        "broker": broker,
        "port": int(get("MQTT_PORT", "1883")),
        "user": get("MQTT_USER") or None,
        "password": get("MQTT_PASS") or None,
        "topic": get("DEVICE_TOPIC"),
        "config_path": path,
    }


def make_client(cfg):
    try:
        import paho.mqtt.client as mqtt  # imported lazily: 'init'/--help work without it
    except ImportError:
        sys.exit("Missing dependency. Install it with: python -m pip install paho-mqtt")
    try:  # paho-mqtt >= 2.0
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:  # paho-mqtt 1.x
        client = mqtt.Client()
    if cfg["user"]:
        client.username_pw_set(cfg["user"], cfg["password"])
    try:
        client.connect(cfg["broker"], cfg["port"], keepalive=30)
    except OSError as exc:
        sys.exit(
            f"Cannot connect to MQTT broker {cfg['broker']}:{cfg['port']}: {exc}\n"
            f"Check MQTT_BROKER/MQTT_PORT in {cfg['config_path']} and that the "
            "broker is running."
        )
    return client


def publish(cfg, payload):
    client = make_client(cfg)
    client.loop_start()
    info = client.publish(cfg["topic"], json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    client.loop_stop()
    client.disconnect()
    if not info.is_published():
        sys.exit(
            "Publish failed (broker did not confirm delivery). If the broker "
            "requires authentication, set MQTT_USER/MQTT_PASS in the config file."
        )
    print(f"Command sent to topic '{cfg['topic']}': {json.dumps(payload)}")
    print(
        "Note: the broker confirmed delivery (QoS 1); this does NOT confirm the "
        "device received or executed it. Run 'status' to verify the actual state."
    )


def decode_device_list(bitmask):
    """Translate the firmware's DeviceType bitmask into device names."""
    try:
        mask = int(bitmask)
    except (TypeError, ValueError):
        return None
    return [name for bit, name in DEVICE_BITS if mask & bit]


def classify_message(doc):
    """Classify a JSON message seen on the device topic."""
    if not isinstance(doc, dict):
        return "other"
    if doc.get("settings") in ("get", "set"):
        return "request"            # our own (or another controller's) request
    if "deviceList" in doc or "ip" in doc or "Verze" in doc:
        return "settings"           # reply to {"settings":"get"}
    if "devices" in doc or "signal" in doc:
        return "state"              # periodic state report
    if "device" in doc and "state" in doc:
        return "command"            # a control command from another controller
    return "other"


def status(cfg, timeout):
    """Request settings, wait for BOTH the settings reply and a periodic state
    report (or until timeout) and print one structured JSON object.

    The settings reply is immediate; state reports repeat every CekejOdeslat
    seconds (default 20), so the default timeout of 35 s suits a device that is
    already running. After a fresh boot the firmware first waits for an
    optional DB sync (started by its first report cycle, timing out after
    ~30 s), so the first state report can take roughly 60-80 s - use
    --timeout 90 right after a device restart.
    """
    result = {
        "settings": None,         # reply to {"settings":"get"}
        "enabled_devices": None,  # decoded from settings.deviceList
        "state": None,            # periodic state report
        "other_messages": [],     # anything else seen on the topic
        "note": None,             # filled in when the result is partial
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
        # "request" messages (our own publish) are ignored

    client = make_client(cfg)
    client.on_message = on_message
    client.subscribe(cfg["topic"], qos=1)
    client.loop_start()
    client.publish(cfg["topic"], json.dumps({"settings": "get"}), qos=1)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        # Finish early only once BOTH kinds of data have arrived.
        if result["settings"] is not None and result["state"] is not None:
            break
        time.sleep(0.1)

    client.loop_stop()
    client.disconnect()

    if result["settings"] is None and result["state"] is None:
        sys.exit(
            f"No reply from device on topic '{cfg['topic']}' within {timeout}s.\n"
            "Check that: the device is powered and on Wi-Fi, DEVICE_TOPIC matches "
            "DeskName in the firmware, and both device and this machine use the "
            "same broker."
        )
    if result["state"] is None:
        result["note"] = (
            f"Settings were received but no periodic state report arrived within "
            f"{timeout}s. State reports repeat every CekejOdeslat seconds "
            "(default 20); after a fresh device boot the first report can take "
            "60-80 s because of the firmware's DB-sync wait - re-run with "
            "--timeout 90 in that case."
        )
    elif result["settings"] is None:
        result["note"] = (
            f"A state report was received but the settings reply did not arrive "
            f"within {timeout}s; device configuration is unknown."
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


def coerce_setting(key, value):
    """Validate a settings:set key against the firmware whitelist, convert the
    string value to the proper JSON type and enforce the sanity range."""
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


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--topic", help="Override DEVICE_TOPIC from the config file")
    parser.add_argument("--config", help="Path to an alternative config file")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create the per-user config file")

    p_led = sub.add_parser("led", help="Control a white LED")
    p_led.add_argument("target", choices=["LED1", "LED2", "LED3"])
    p_led.add_argument("state", choices=["on", "off"])
    p_led.add_argument("--brightness", type=int, metavar="0-255")

    p_rgb = sub.add_parser("rgb", help="Control the RGB LED")
    p_rgb.add_argument("state", choices=["on", "off"])
    p_rgb.add_argument("--color", type=int, nargs=3, metavar=("R", "G", "B"))

    p_relay = sub.add_parser("relay", help="Control the relay")
    p_relay.add_argument("state", choices=["on", "off"])

    p_status = sub.add_parser(
        "status", help="Request device settings and state; prints structured JSON"
    )
    p_status.add_argument("--timeout", type=float, default=35.0)

    p_set = sub.add_parser("set", help="Change a device setting (validated)")
    p_set.add_argument("key", help="e.g. CekejOdeslat, TempUnit, NightStartHour")
    p_set.add_argument("value")

    p_raw = sub.add_parser("raw", help="Publish a raw JSON payload")
    p_raw.add_argument("json", help='e.g. \'{"help":1}\'')

    args = parser.parse_args()

    if args.command == "init":
        init_config(Path(args.config) if args.config else default_config_path())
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
        publish(cfg, payload)
    elif args.command == "rgb":
        payload = {"device": "RGB", "state": args.state}
        if args.color:
            if any(not 0 <= v <= 255 for v in args.color):
                sys.exit("Each RGB component must be 0-255.")
            payload["spectrumRGB"] = args.color
        publish(cfg, payload)
    elif args.command == "relay":
        publish(cfg, {"device": "RELAY", "state": args.state})
    elif args.command == "status":
        status(cfg, args.timeout)
    elif args.command == "set":
        value = coerce_setting(args.key, args.value)
        publish(cfg, {"settings": "set", args.key: value})
        if args.key in RESTART_KEYS:
            print(
                f"Note: the firmware applies {args.key} only after a device "
                "restart (its timers are attached at boot)."
            )
    elif args.command == "raw":
        try:
            payload = json.loads(args.json)
        except json.JSONDecodeError as exc:
            sys.exit(f"Invalid JSON payload: {exc}")
        publish(cfg, payload)


if __name__ == "__main__":
    main()
