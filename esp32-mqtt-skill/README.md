# ESP32 MQTT Controller

A skill for AI agents that controls ESP32-based smart-home devices – dimmable
white LEDs, an RGB LED and a relay – over your own local MQTT broker, working
with the open-source **ESP32-Mqtt** firmware (MIT licensed, source on GitHub:
Vladous/ESP32-Mqtt).

## What's inside

| Path | Purpose |
|---|---|
| `SKILL.md` | Instructions the agent follows |
| `scripts/mqtt_control.py` | Self-contained, auditable Python CLI that publishes the MQTT messages |
| `scripts/requirements.txt` | Dependency manifest (`paho-mqtt`) |
| `LICENSE` | MIT license covering the CLI and the firmware sources |
| `templates/.env.example` | Reference copy of the configuration template (the CLI creates the real file itself via `init`) |
| `references/mqtt-protocol.md` | Complete topic & JSON payload reference |
| `examples/commands.md` | Worked request → command → payload examples |

## Requirements

- An MQTT broker on your network (e.g. Mosquitto). **It must accept anonymous
  connections**: the ESP32 firmware connects without MQTT credentials and
  without TLS. Use a private broker on a trusted network, never a public one.
- Python 3.11+ with the `paho-mqtt` package (`python -m pip install paho-mqtt`).
- A **LOLIN S2 Mini (ESP32-S2)** board flashed with ESP32-Mqtt firmware 5.5+;
  other ESP32 boards require editing the pin mapping in `devicePins.cpp`.
- An AI agent with local shell execution and network access to your broker.

**Network use:** runtime MQTT communication is limited to the broker you
configure. Installing `paho-mqtt` requires internet access to PyPI; nothing
else is downloaded or contacted. The firmware sends no telemetry to the author
or any vendor service – device data is published to your own MQTT broker. When
your AI agent requests status, that data is returned to the agent and processed
under its provider's privacy terms.

## Quick start

1. `python mqtt_control.py init` (run the script from a temporary copy, as
   your agent does) – creates the per-user config file
   (`%APPDATA%\esp32-mqtt\.env` on Windows, `~/.config/esp32-mqtt/.env`
   elsewhere, owner-only permissions). Edit it with your broker address and
   device topic.
2. Flash the ESP32-Mqtt firmware (downloaded from its GitHub repository) to
   your board; open its serial console at 9600 baud. On first boot use the
   SSID and one-time password printed there to join the WPA2 setup access point,
   then enter your Wi-Fi and broker details in the captive portal. The default
   configuration enables only the RGB LED – enable white LEDs/relay in
   `config.h`.
3. Ask your agent to "turn on the LED" – or try it yourself:
   `python mqtt_control.py rgb on --color 255 0 0`

## Privacy & security

- Broker credentials live only in your local config file; the agent is
  instructed never to print them and never to pass them on the command line.
- Runtime network traffic is MQTT to the broker **you** configure – nothing else.
- MQTT traffic is **not encrypted** (no TLS) and the device connects
  anonymously: run this only on a private, trusted network and do not send
  sensitive data over it. CLI broker credentials also travel without TLS.
- Initial setup uses a WPA2 access point with a fresh random 16-character
  password for up to five minutes. The password appears only on the USB serial
  console and changes on each portal start. Keep physical access to the console
  limited during provisioning.
- Arduino OTA is disabled by default; enabling it requires a private password
  of at least 16 characters in the local, git-ignored `ota_secrets.h` file.
- Destructive actions (restart, factory reset) require your explicit
  confirmation; settings changes go through a client-side whitelist with range
  checks (the firmware itself does not enforce those ranges).
