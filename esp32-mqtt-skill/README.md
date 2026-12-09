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
  nothing is hosted in the cloud. **The broker must accept anonymous connections**:
  the ESP32 firmware connects without MQTT credentials (the CLI supports them, the
  device does not). Use a private broker on a trusted network, never a public one.
- Python 3.9+. Run `scripts/setup.ps1` (Windows) or `scripts/setup.sh` (Linux/macOS)
  to install the dependencies into a local `.venv` – no global Python changes.
- An ESP32 board flashed with the included firmware (Arduino IDE / arduino-cli).

**Network use:** runtime MQTT communication is limited to the broker you configure
in `.env`. Installing the required Python packages requires internet access to PyPI;
nothing else is downloaded or contacted.

## Flashing the firmware

Open `firmware/ESP32-Mqtt.ino` in Arduino IDE (or arduino-cli) with the **ESP32
Arduino core** installed, plus these libraries from the Library Manager:

- `ArduinoJson`
- `PubSubClient` (knolleary) – for payloads over 238 bytes raise
  `MQTT_MAX_PACKET_SIZE` to 1024 in `PubSubClient.h`
- `WiFiManager` (tzapu)
- `DHTesp` (only needed when the DHT temperature sensor is enabled)

Before flashing set `DeskName` and `DeviceType` in `firmware/config.h`.

## Quick start

1. Run `scripts/setup.ps1` / `scripts/setup.sh` (creates `.venv` with dependencies).
2. Copy `templates/.env.example` to `.env` and fill in your broker IP, port and the
   device name (`DeskName` from `firmware/config.h`).
3. Flash the firmware to your ESP32; on first boot join its Wi-Fi
   access point and enter your Wi-Fi and broker details in the captive portal.
4. Ask your agent to "turn on the LED" – or try it yourself:
   `python scripts/mqtt_control.py led LED1 on`

## Privacy & security

- Broker credentials live only in your local `.env`; the agent is instructed never
  to print them.
- Runtime network traffic is MQTT to the broker **you** configure – nothing else.
- Destructive actions (restart, factory reset) require your explicit confirmation.
- Settings changes go through a validated `set` command with a whitelist of keys.
