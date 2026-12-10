"""Fake ESP32-Mqtt device used by run-tests.ps1 to exercise the 'status'
subcommand without real hardware.

Usage: python fake_device.py <topic> <full|partial|boot> [broker]
  full    - replies to {"settings":"get"} with a settings reply and, 2 s later,
            a periodic-style state report
  partial - replies with the settings reply only (tests the 'note' path)
  boot    - holds the first state report for 27 s (short report interval plus
            firmware DB-sync retry/fallback protocol and emits its real
            request/result payload shapes; timing is accelerated to 1 s cycles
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
boot_started = False
boot_command_received = threading.Event()


def publish_delayed_state(client, delay):
    def send():
        global boot_report_pending
        boot_report_pending = False
        client.publish(TOPIC, json.dumps(STATE_REPORT))
    threading.Timer(delay, send).start()


def run_boot_db_sync(client):
    """Model one-second firmware report cycles and its real DB-sync messages."""
    started = time.monotonic()
    last_request = None
    retries = 0
    while True:
        if boot_command_received.wait(1):
            return  # Firmware ends the DB-sync wait when a control arrives.
        now = time.monotonic()
        if retries < 6 and (last_request is None or now - last_request >= 5):
            request = {
                "device": TOPIC,
                "action": "dbSyncRequest",
                "message": "Zarizeni nacist hodnoty z DB",
                "replyTopic": TOPIC,
            }
            client.publish(TOPIC + "/db-sync", json.dumps(request))
            last_request = now
            retries += 1
        if now - started >= 30:
            status = "timeout"
            reason = "DB sync timeout, odpoved neprisla."
        elif retries >= 6:
            status = "noResponse"
            reason = "DB sync bez odpovedi po max poctu pokusu."
        else:
            continue

        result = {
            "device": TOPIC,
            "action": "dbSyncResult",
            "status": status,
            "reason": reason,
            "fallback": "localDefault",
            "brightness": "NaN",
            "note": "Vim o tobe, ale nic pro tebe nemam.",
        }
        client.publish(TOPIC, json.dumps(result))
        time.sleep(1)  # next Ticker cycle releases the deferred state report
        client.publish(TOPIC, json.dumps(STATE_REPORT))
        return


def on_message(client, _userdata, msg, *_args):
    global boot_report_pending, boot_started
    try:
        doc = json.loads(msg.payload)
    except json.JSONDecodeError:
        return
    if not isinstance(doc, dict):
        return
    if msg.topic == TOPIC + "/db-sync":
        return  # no database responder: firmware retries, then falls back
    if doc.get("settings") == "get":
        reply = dict(SETTINGS_REPLY)
        if "requestId" in doc:
            reply["requestId"] = doc["requestId"]
        client.publish(TOPIC, json.dumps(reply))
        if MODE == "full":
            publish_delayed_state(client, 2)
        elif MODE == "boot":
            if not boot_started:
                boot_started = True
                threading.Thread(target=run_boot_db_sync, args=(client,), daemon=True).start()
    elif doc.get("settings") == "set":
        changed = [key for key in SETTINGS_REPLY if key in doc]
        for key in changed:
            SETTINGS_REPLY[key] = doc[key]
        if "requestId" in doc:
            client.publish(TOPIC, json.dumps({
                "settingsWrite": "setResult",
                "requestId": doc["requestId"],
                "nvsVerified": True,
                "checked": {key: True for key in changed},
            }))
    elif doc.get("device") in ("RGB", "RELAY", "LED1", "LED2", "LED3"):
        # Firmware 5.2 behavior: control command triggers an immediate state report.
        STATE_REPORT["devices"] = [
            {"device": doc["device"], "state": doc.get("state", "off")}
        ]
        if "spectrumRGB" in doc:
            STATE_REPORT["devices"][0]["spectrumRGB"] = doc["spectrumRGB"]
        if "brightness" in doc:
            STATE_REPORT["devices"][0]["brightness"] = doc["brightness"]
        if MODE == "boot" and boot_report_pending:
            boot_report_pending = False
            boot_command_received.set()
        if not boot_report_pending:
            client.publish(TOPIC, json.dumps(STATE_REPORT))


try:
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
except AttributeError:
    c = mqtt.Client()
c.on_message = on_message
c.connect(BROKER, 1883, 30)
c.subscribe(TOPIC)
c.subscribe(TOPIC + "/db-sync")
print("responder ready", flush=True)
c.loop_start()
time.sleep(45)
c.loop_stop()
c.disconnect()
