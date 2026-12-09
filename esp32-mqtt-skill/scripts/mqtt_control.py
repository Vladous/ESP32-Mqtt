#!/usr/bin/env python3
"""CLI for controlling ESP32-Mqtt devices over MQTT.

Connection settings are read from a .env file (or environment variables):
MQTT_BROKER, MQTT_PORT, MQTT_USER, MQTT_PASS, DEVICE_TOPIC.
Credentials are never printed.

Network access: this script connects ONLY to the MQTT broker the user configured
in .env. It contacts no other endpoints and downloads nothing at runtime.

Note: the CLI supports broker authentication (MQTT_USER/MQTT_PASS), but the
ESP32-Mqtt firmware itself connects anonymously - the broker must accept
anonymous connections from the device.

Examples:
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

try:
    import paho.mqtt.client as mqtt
except ImportError:
    sys.exit("Missing dependency: pip install -r requirements.txt")

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

# DeviceType bitmask used by the firmware (config.h)
DEVICE_BITS = [
    (0x01, "LED1"),
    (0x02, "LED2"),
    (0x04, "LED3"),
    (0x08, "RGB"),
    (0x10, "RELAY"),
]

# Whitelist of settings:set keys the firmware accepts, with their types.
# Keys tied to a sensor are only honoured when that sensor is enabled in config.h.
SETTINGS_KEYS = {
    "CekejOdeslat": float,       # state-report interval (s)
    "CekejMereni": float,        # sensor-measure interval (s)
    "KalibrT": float,            # temperature calibration
    "KalibrV": float,            # humidity calibration
    "ClapThreshold": int,        # clap detection level
    "CekejDetectClap": int,      # clap detection delay (ms)
    "DistanceSet": int,          # wave-sensor trigger distance
    "NightStartHour": int,
    "NightStartMin": int,
    "NightEndHour": int,
    "NightEndMin": int,
    "NightKontrolLed": bool,
    "NightKontrolLedEnable": bool,
    "TempUnit": ("C", "F"),      # restricted string values
    "DistanceUnit": ("cm", "inch"),
}


def load_config():
    if load_dotenv is not None:
        # Search for .env next to this script, in its parent (skill root) and in CWD.
        for candidate in (
            Path(__file__).resolve().parent / ".env",
            Path(__file__).resolve().parent.parent / ".env",
            Path.cwd() / ".env",
        ):
            if candidate.is_file():
                load_dotenv(candidate)
                break

    broker = os.getenv("MQTT_BROKER")
    if not broker:
        sys.exit(
            "MQTT_BROKER is not set. Copy templates/.env.example to .env "
            "and fill in your broker address."
        )
    return {
        "broker": broker,
        "port": int(os.getenv("MQTT_PORT", "1883")),
        "user": os.getenv("MQTT_USER") or None,
        "password": os.getenv("MQTT_PASS") or None,
        "topic": os.getenv("DEVICE_TOPIC", ""),
    }


def make_client(cfg):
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
            "Check MQTT_BROKER/MQTT_PORT in .env and that the broker is running."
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
            "Publish failed (broker did not confirm delivery). "
            "If the broker requires authentication, set MQTT_USER/MQTT_PASS in .env."
        )
    print(f"Published to '{cfg['topic']}': {json.dumps(payload)}")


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
    """Request settings, collect replies for up to `timeout` seconds and print
    one structured JSON object the agent can interpret directly."""
    result = {
        "settings": None,        # reply to {"settings":"get"}
        "enabled_devices": None,  # decoded from settings.deviceList
        "state": None,           # latest periodic state report, if one arrived
        "other_messages": [],    # anything else seen on the topic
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

    # Collect until the settings reply arrives; keep a short grace period after
    # it so a state report published around the same moment is not lost.
    deadline = time.monotonic() + timeout
    grace_end = None
    while time.monotonic() < deadline:
        if result["settings"] is not None:
            if grace_end is None:
                grace_end = time.monotonic() + 1.0
            elif time.monotonic() >= grace_end:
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
    print(json.dumps(result, ensure_ascii=False, indent=2))


def coerce_setting(key, value):
    """Validate a settings:set key against the firmware whitelist and convert
    the string value to the proper JSON type."""
    if key not in SETTINGS_KEYS:
        valid = ", ".join(sorted(SETTINGS_KEYS))
        sys.exit(f"Unknown setting '{key}'. Supported keys: {valid}")
    rule = SETTINGS_KEYS[key]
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
        return rule(value)
    except ValueError:
        sys.exit(f"Invalid {rule.__name__} value for {key}: '{value}'")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--topic", help="Override DEVICE_TOPIC from .env")
    sub = parser.add_subparsers(dest="command", required=True)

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
        "status", help="Request device settings/state; prints structured JSON"
    )
    p_status.add_argument("--timeout", type=float, default=10.0)

    p_set = sub.add_parser("set", help="Change a device setting (validated)")
    p_set.add_argument("key", help="e.g. CekejOdeslat, TempUnit, NightStartHour")
    p_set.add_argument("value")

    p_raw = sub.add_parser("raw", help="Publish a raw JSON payload")
    p_raw.add_argument("json", help='e.g. \'{"help":1}\'')

    args = parser.parse_args()
    cfg = load_config()
    if args.topic:
        cfg["topic"] = args.topic
    if not cfg["topic"]:
        sys.exit("DEVICE_TOPIC is not set (in .env) and --topic was not given.")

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
    elif args.command == "raw":
        try:
            payload = json.loads(args.json)
        except json.JSONDecodeError as exc:
            sys.exit(f"Invalid JSON payload: {exc}")
        publish(cfg, payload)


if __name__ == "__main__":
    main()
