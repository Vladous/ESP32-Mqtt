# ESP32 MQTT Controller

A skill for AI agents (Claude, ChatGPT, Cursor, Codex, Gemini CLI…) that controls
ESP32-based smart-home devices – dimmable white LEDs, an RGB LED and a relay – over
your own local MQTT broker, using the open-source
[ESP32-Mqtt firmware](https://github.com/Vladous/ESP32-Mqtt).

## What's inside

| Path | Purpose |
|---|---|
| `SKILL.md` | Instructions the agent follows |
| `scripts/mqtt_control.py` | Small, auditable Python CLI that publishes the MQTT messages |
| `scripts/requirements.txt` | `paho-mqtt`, `python-dotenv` |
| `templates/.env.example` | Template for your broker address and device topic |
| `references/mqtt-protocol.md` | Complete topic & JSON payload reference |
| `examples/commands.md` | Worked request → command → payload examples |
| `firmware/` | Full ESP32 firmware source (Arduino) to flash your own device |

## Requirements

- An MQTT broker on your network (e.g. [Mosquitto](https://mosquitto.org/)) –
  nothing is hosted in the cloud and no data leaves your network.
- Python 3.9+ (`pip install -r scripts/requirements.txt`).
- An ESP32 board flashed with the included firmware (Arduino IDE / arduino-cli).

## Quick start

1. Copy `templates/.env.example` to `.env` and fill in your broker IP, port and the
   device name (`DeskName` from `firmware/config.h`).
2. Flash `firmware/ESP32-Mqtt.ino` to your ESP32; on first boot join its Wi-Fi
   access point and enter your Wi-Fi and broker details in the captive portal.
3. Ask your agent to "turn on the LED" – or try it yourself:
   `python scripts/mqtt_control.py led LED1 on`

## Privacy & security

- Broker credentials live only in your local `.env`; the agent is instructed never
  to print them.
- The only network connection is to the MQTT broker **you** configure.
- Destructive actions (restart, factory reset) require your explicit confirmation.
