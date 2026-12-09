---
name: esp32-mqtt-controller
description: Controls ESP32-based smart-home devices (dimmable white LEDs, an RGB LED and a relay) over the user's local MQTT broker, using the open-source ESP32-Mqtt firmware. Use when the user asks to turn a light, LED or relay on or off, dim an LED, set an RGB color, check the state or settings of their ESP32 device, or set up and flash the ESP32-Mqtt firmware. Do not use for generic MQTT debugging or for devices that do not run the ESP32-Mqtt firmware.
---

# ESP32 MQTT Controller Skill

Controls devices built with the [ESP32-Mqtt](https://github.com/Vladous/ESP32-Mqtt) firmware:
up to 3 white LEDs (dimmable), one RGB LED and one relay, all driven by JSON messages
over MQTT.

> **Network access notice:** the only network activity in this skill is
> `scripts/mqtt_control.py` connecting to the **user's own MQTT broker**, whose
> address the user puts in a local `.env` file. The skill makes no other network
> calls, downloads nothing at runtime and sends no data to third parties.

## Prerequisites (state these to the user before doing anything)

- An MQTT broker reachable from this machine (e.g. Mosquitto on the local network).
  This skill does NOT provide a broker or any cloud service.
- Python 3.9+ with `paho-mqtt` and `python-dotenv`
  (install with `pip install -r scripts/requirements.txt`).
- An ESP32 flashed with the firmware in `firmware/` (Arduino IDE / arduino-cli).

## Setup instructions for the agent

1. Check whether a `.env` file exists in the skill folder. If not, copy
   `templates/.env.example` to `.env` and ask the user to fill in:
   - `MQTT_BROKER` – broker IP/hostname
   - `MQTT_PORT` – usually `1883`
   - `MQTT_USER` / `MQTT_PASS` – only if the broker requires authentication
   - `DEVICE_TOPIC` – the device name configured in the firmware (see below)
2. If the user has not flashed the firmware yet, guide them:
   - Edit `firmware/config.h`: set `DeskName` (this becomes the MQTT topic and the
     value for `DEVICE_TOPIC`) and `DeviceType`
     (`LED_WHITE1 | LED_WHITE2 | LED_WHITE3 | LED_RGB | DEVICE_RELAY`, combinable with `|`).
   - Flash the sketch `firmware/ESP32-Mqtt.ino` to the ESP32.
   - On first boot the device opens a WiFiManager captive portal (connect to its
     Wi-Fi access point). The user enters their Wi-Fi credentials **and the MQTT
     broker address and port there** – the broker is NOT configured in the source code.
   - The firmware itself connects to the broker anonymously (no MQTT username/password).

## How the protocol works

The device subscribes to a single command topic equal to its device name
(`DEVICE_TOPIC`, e.g. `Svetlo_05`). Every payload is JSON (max ~950 bytes). The device
also publishes its own state as JSON to the SAME topic, so both commands and state
reports appear there.

Full payload and topic reference: `references/mqtt-protocol.md`.
Worked request→command examples: `examples/commands.md`.

## Controlling devices

Run `python scripts/mqtt_control.py` from the skill folder (it loads `.env` itself):

| Goal | Command |
|---|---|
| Relay on/off | `python scripts/mqtt_control.py relay on` / `relay off` |
| White LED on/off | `python scripts/mqtt_control.py led LED1 on` (LED1/LED2/LED3) |
| White LED brightness | `python scripts/mqtt_control.py led LED1 on --brightness 180` (0–255) |
| RGB on with color | `python scripts/mqtt_control.py rgb on --color 255 0 128` (each 0–255) |
| RGB off | `python scripts/mqtt_control.py rgb off` |
| Read device status | `python scripts/mqtt_control.py status` |
| Raw JSON command | `python scripts/mqtt_control.py raw '{"help":1}'` |

A device only reacts to targets enabled in its `DeviceType` bitmask; others are
silently ignored. For admin/diagnostic payloads (`settings`, `restart`, `reset`,
`help`, version reports) use the `raw` subcommand with the payloads listed in
`references/mqtt-protocol.md`.

## Output format (how to respond to the user)

- After a control command: confirm in one sentence what was changed, e.g.
  "Turned the relay ON on device `Svetlo_05`." Include the published payload only
  if the user asks for details.
- After `status`: summarize as a short bullet list – one bullet per device with its
  state (and brightness/color), plus temperature/humidity/signal if present. Do not
  dump raw JSON unless the user asks for it.
- On failure (timeout, connection refused): state which step failed, then check in
  order: broker reachable? `.env` values correct? device powered and on Wi-Fi?
  `DEVICE_TOPIC` matching `DeskName`?

## Security rules

- NEVER read, print or echo the contents of `.env` (or any credentials) in the chat.
- Broker credentials stay in `.env` on the user's machine; pass nothing on the
  command line except topic names and device values.
- Destructive commands (`{"reset":...}`, `{"restart":1}`) require explicit user
  confirmation first. `{"reset":"wifi"}` wipes Wi-Fi + broker settings and takes the
  device offline until reconfigured via its captive portal – warn the user.
- Operate only inside this skill folder; do not modify system configuration.
