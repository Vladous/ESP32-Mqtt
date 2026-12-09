"""Fake ESP32-Mqtt device used by run-tests.ps1 to exercise the 'status'
subcommand without real hardware.

Usage: python fake_device.py <topic> <full|partial> [broker]
  full    - replies to {"settings":"get"} with a settings reply and, 2 s later,
            a periodic-style state report
  partial - replies with the settings reply only (tests the 'note' path)
"""
import json
import sys
import time

import paho.mqtt.client as mqtt

TOPIC = sys.argv[1]
MODE = sys.argv[2]
BROKER = sys.argv[3] if len(sys.argv) > 3 else "test.mosquitto.org"

SETTINGS_REPLY = {
    "ip": "192.168.1.42",
    "deviceList": 24,  # RGB (8) + RELAY (16)
    "Verze": "5.0",
    "TeplotaChip": 36,
}
STATE_REPORT = {
    "devices": [
        {"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]},
        {"device": "RELAY", "state": "off"},
    ],
    "signal": -55,
}


def on_message(client, _userdata, msg, *_args):
    try:
        doc = json.loads(msg.payload)
    except json.JSONDecodeError:
        return
    if isinstance(doc, dict) and doc.get("settings") == "get":
        client.publish(TOPIC, json.dumps(SETTINGS_REPLY))
        if MODE == "full":
            time.sleep(2)  # state report arrives a bit later, as in reality
            client.publish(TOPIC, json.dumps(STATE_REPORT))


try:
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
except AttributeError:
    c = mqtt.Client()
c.on_message = on_message
c.connect(BROKER, 1883, 30)
c.subscribe(TOPIC)
print("responder ready", flush=True)
c.loop_start()
time.sleep(45)
c.loop_stop()
c.disconnect()
