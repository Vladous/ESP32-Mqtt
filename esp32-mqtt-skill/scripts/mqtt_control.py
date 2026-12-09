#!/usr/bin/env python3
"""CLI for controlling ESP32-Mqtt devices over MQTT.

Connection settings are read from a .env file (or environment variables):
MQTT_BROKER, MQTT_PORT, MQTT_USER, MQTT_PASS, DEVICE_TOPIC.
Credentials are never printed.

Network access: this script connects ONLY to the MQTT broker the user configured
in .env. It contacts no other endpoints and downloads nothing at runtime.

Examples:
    python mqtt_control.py relay on
    python mqtt_control.py led LED1 on --brightness 180
    python mqtt_control.py rgb on --color 255 0 128
    python mqtt_control.py status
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
    client.connect(cfg["broker"], cfg["port"], keepalive=30)
    return client


def publish(cfg, payload):
    client = make_client(cfg)
    client.loop_start()
    info = client.publish(cfg["topic"], json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    client.loop_stop()
    client.disconnect()
    if not info.is_published():
        sys.exit("Publish failed (broker did not confirm delivery).")
    print(f"Published to '{cfg['topic']}': {json.dumps(payload)}")


def status(cfg, timeout):
    """Request settings and print device replies until timeout."""
    replies = []

    def on_message(_client, _userdata, msg):
        text = msg.payload.decode("utf-8", errors="replace")
        replies.append(text)
        print(text)

    client = make_client(cfg)
    client.on_message = on_message
    client.subscribe(cfg["topic"], qos=1)
    client.loop_start()
    client.publish(cfg["topic"], json.dumps({"settings": "get"}), qos=1)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        # Stop early once we received something that is not our own request.
        if any('"settings"' not in r for r in replies):
            break
        time.sleep(0.2)

    client.loop_stop()
    client.disconnect()
    if not any('"settings"' not in r for r in replies):
        sys.exit(f"No reply from device on topic '{cfg['topic']}' within {timeout}s.")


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

    p_status = sub.add_parser("status", help="Request and print device status")
    p_status.add_argument("--timeout", type=float, default=10.0)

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
    elif args.command == "raw":
        try:
            payload = json.loads(args.json)
        except json.JSONDecodeError as exc:
            sys.exit(f"Invalid JSON payload: {exc}")
        publish(cfg, payload)


if __name__ == "__main__":
    main()
