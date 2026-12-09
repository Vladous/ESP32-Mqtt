"""Fake ESP32-Mqtt device used by run-tests.ps1 to exercise the 'status'
subcommand without real hardware.

Usage: python fake_device.py <topic> <full|partial|boot> [broker]
  full    - replies to {"settings":"get"} with a settings reply and, 2 s later,
            a periodic-style state report
  partial - replies with the settings reply only (tests the 'note' path)
  boot    - holds the first state report for 27 s (short report interval plus
            simulated DB-sync retry/fallback); timing simulation only, not the
            firmware's actual DB-sync protocol
"""
import json
import sys
import time
import threading

import paho.mqtt.client as mqtt

TOPIC = sys.argv[1]
MODE = sys.argv[2]
BROKER = sys.argv[3] if len(sys.argv) > 3 else "test.mosquitto.org"

SETTINGS_REPLY = {
    "ip": "192.168.1.42",
    "deviceList": 24,  # RGB (8) + RELAY (16)
    "Verze": "5.0",
    "TeplotaChip": 36,
    "CekejOdeslat": 1,
    "NightKontrolLed": False,
    "NightKontrolLedEnable": True,
    "NightStartHour": 21,
    "NightStartMin": 0,
    "NightEndHour": 7,
    "NightEndMin": 0,
}
STATE_REPORT = {
    "devices": [
        {"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]},
        {"device": "RELAY", "state": "off"},
    ],
    "signal": -55,
}
boot_report_pending = MODE == "boot"


def publish_delayed_state(client, delay):
    def send():
        global boot_report_pending
        boot_report_pending = False
        client.publish(TOPIC, json.dumps(STATE_REPORT))
    threading.Timer(delay, send).start()


def on_message(client, _userdata, msg, *_args):
    try:
        doc = json.loads(msg.payload)
    except json.JSONDecodeError:
        return
    if not isinstance(doc, dict):
        return
    if doc.get("settings") == "get":
        client.publish(TOPIC, json.dumps(SETTINGS_REPLY))
        if MODE in ("full", "boot"):
            publish_delayed_state(client, 27 if MODE == "boot" else 2)
    elif doc.get("settings") == "set":
        for key in SETTINGS_REPLY:
            if key in doc:
                SETTINGS_REPLY[key] = doc[key]
    elif doc.get("device") in ("RGB", "RELAY", "LED1", "LED2", "LED3"):
        # Firmware 5.2 behavior: control command triggers an immediate state report.
        STATE_REPORT["devices"] = [
            {"device": doc["device"], "state": doc.get("state", "off")}
        ]
        if "spectrumRGB" in doc:
            STATE_REPORT["devices"][0]["spectrumRGB"] = doc["spectrumRGB"]
        if "brightness" in doc:
            STATE_REPORT["devices"][0]["brightness"] = doc["brightness"]
        if not boot_report_pending:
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
