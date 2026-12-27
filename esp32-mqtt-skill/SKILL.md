---
name: esp32-mqtt-controller
description: Controls ESP32-based smart-home devices (dimmable white LEDs, an RGB LED and a relay) over the user's local MQTT broker, using the open-source ESP32-Mqtt firmware. Use when the user asks to turn a light, LED or relay on or off, dim an LED, set an RGB color, check the state or settings of their ESP32 device, or set up and flash the ESP32-Mqtt firmware. Do not use for generic MQTT debugging or for devices that do not run the ESP32-Mqtt firmware.
---

# ESP32 MQTT Controller Skill

Controls devices running the open-source **ESP32-Mqtt** firmware (MIT licensed):
up to 3 white LEDs (dimmable), one RGB LED and one relay, driven by JSON messages
over MQTT.

> **Network access notice:** the only network activity in this skill is
> `scripts/mqtt_control.py` connecting to the **user's own MQTT broker**. The
> script makes no other network calls and downloads nothing at runtime.
> Installing its single dependency (`paho-mqtt`) requires PyPI access once.

## How this skill runs (important)

`scripts/mqtt_control.py` is fully self-contained and does NOT read any other
file of this package. To execute it, fetch `scripts/mqtt_control.py` from this
skill, write it **unchanged** to a temporary file and run that file with
Python, e.g. `python <temp-dir>/mqtt_control.py <subcommand>`; remove the
temporary file afterwards. **In all commands below, `mqtt_control.py` means
this temporary copy** – there is no `scripts/` directory on the user's disk.

Its configuration lives in a **persistent per-user file**:

- Windows: `%APPDATA%\esp32-mqtt\.env`
- Linux/macOS: `$XDG_CONFIG_HOME/esp32-mqtt/.env` (default `~/.config/esp32-mqtt/.env`)

The `init` subcommand creates this file from a built-in template (with
owner-only permissions on Linux/macOS). An alternative path can be given with
`--config <path>`. Environment variables (`MQTT_BROKER`, `MQTT_PORT`,
`MQTT_USER`, `MQTT_PASS`, `DEVICE_TOPIC`) override the file.

## Prerequisites (state these to the user before doing anything)

- An MQTT broker reachable from this machine (e.g. Mosquitto on the local
  network). This skill does NOT provide a broker or any cloud service.
- **The broker must accept anonymous connections from the device**: the firmware
  connects without MQTT credentials and **without TLS** (plaintext). Only this
  CLI supports credentials; that does not protect the device's connection.
  CLI credentials also travel without TLS. Never use a public/shared broker;
  use a private broker on a trusted network.
- Python 3.11+ and the `paho-mqtt` package (see `scripts/requirements.txt`).
  The `init`, `check-config` and `--help` commands work without it. If
  importing it fails, ask the user for consent and install with
  `python -m pip install paho-mqtt`. If pip refuses with an
  "externally-managed-environment" error (PEP 668, common on Debian/Ubuntu):
  create a venv in the user's home and install into it –
  `python3 -m venv ~/.venvs/esp32-mqtt && ~/.venvs/esp32-mqtt/bin/python -m
  pip install paho-mqtt` – then use `~/.venvs/esp32-mqtt/bin/python` for all
  commands (Debian may also need the `python3-venv` system package).
- An ESP32 board flashed with the ESP32-Mqtt firmware (see below).
- The `set` command requires firmware 5.5+ for correlated NVS read-back;
  immediate control-state reports require firmware 5.2+.

## Setup instructions for the agent

1. Run `python mqtt_control.py init` (the temporary copy, see above). It
   prints the config file path. Ask the user to open that file in a text
   editor and fill in:
   - `MQTT_BROKER` / `MQTT_PORT` – their broker address, usually port `1883`
   - `MQTT_USER` / `MQTT_PASS` – only if the broker requires them for this CLI
   - `DEVICE_TOPIC` – the device name configured in the firmware
   Never ask the user to paste the password into the chat and never pass it as
   a command-line argument.
2. If the user has not flashed the firmware yet, guide them:
   - The firmware is the open-source **ESP32-Mqtt** project by Vladous; the
     user downloads it themselves from GitHub (`github.com/Vladous/ESP32-Mqtt`,
     MIT license). This skill intentionally ships no firmware binaries.
   - **Supported board: LOLIN S2 Mini (ESP32-S2).** The pin mapping in
     `devicePins.cpp` is fixed for this board; other ESP32 boards require
     editing that file (e.g. classic ESP32 has GPIO39 input-only and GPIO6-11
     reserved for flash).
   - Edit `config.h`: set `DeskName` (= the MQTT topic and `DEVICE_TOPIC`
     value) and `DeviceType`. **The default config enables only the RGB LED**
     (`DeviceType = LED_RGB`); white LEDs and the relay must be added
     explicitly (`LED_WHITE1 | LED_WHITE2 | LED_WHITE3 | LED_RGB |
     DEVICE_RELAY`, combinable with `|`) and the matching hardware must be
     connected. Sensors (DHT, clap, wave, current) are enabled separately in
     `config.h`.
   - Build with Arduino IDE / arduino-cli: ESP32 Arduino core + libraries
     `ArduinoJson`, `PubSubClient`, `WiFiManager`, `DHTesp`
     (only with the DHT sensor).
   - OTA is disabled unless a private password of at least 16 characters is
    configured. Copy `ota_secrets.example.h` to `ota_secrets.h`, set the
    password locally, and never commit or share `ota_secrets.h`. Without this
    file the firmware still builds, but Arduino OTA stays off.
   - On first boot or after Wi-Fi settings are cleared, connect a USB serial
     console at 9600 baud. The device prints the temporary WPA2 setup AP name
     and a fresh random 16-character password, valid for up to five minutes.
     Enter Wi-Fi credentials **and the MQTT broker address and port** in its
     captive portal; the broker is NOT configured in the source code.
     After provisioning, the firmware reuses the saved SSID and password for
     every access point with that network name; it does not pin one router.
     If none connect for three minutes, WiFiManager opens the setup AP as a
     fallback; when saved credentials work, they need not be entered again.

## How the protocol works

The device subscribes to a single command topic equal to its device name
(`DEVICE_TOPIC`, e.g. `Svetlo_05`). Every payload is JSON (max ~950 bytes). The
device also publishes its own state as JSON to the SAME topic, so both commands
and state reports appear there.

Full payload and topic reference: `references/mqtt-protocol.md`.
Worked request→command examples: `examples/commands.md`.

## Controlling devices

| Goal | Command |
|---|---|
| Create/locate the config file | `python mqtt_control.py init` |
| Validate the config file | `python mqtt_control.py check-config` (never shows the password) |
| Relay on/off | `python mqtt_control.py relay on` / `relay off` |
| White LED on/off | `python mqtt_control.py led LED1 on` (LED1/LED2/LED3) |
| White LED brightness | `python mqtt_control.py led LED1 on --brightness 180` (0–255) |
| RGB on with color | `python mqtt_control.py rgb on --color 255 0 128` (each 0–255) |
| RGB off | `python mqtt_control.py rgb off` |
| Read device status | `python mqtt_control.py status` (see timing below) |
| Change a setting (validated + read back) | `python mqtt_control.py set CekejOdeslat 60` |
| Raw JSON command | `python mqtt_control.py raw '{"help":1}'` |

A device only reacts to targets enabled in its `DeviceType` bitmask; others are
silently ignored. For settings changes always use the `set` subcommand – it
validates the key, value type AND value range (client-side safety ranges
derived from the firmware sources; the firmware itself does not enforce
ranges), and afterwards requires the firmware to reopen NVS and read the value
back, then checks the runtime settings reply (skip with `--no-verify`; keys
omitted by disabled features cannot pass runtime verification). This confirms
the current NVS read-back; surviving a physical power cycle still requires a
device reboot test. Interval changes (`CekejOdeslat`,
`CekejMereni`) are written to Preferences but applied only after a device
restart. `raw` refuses
`{"settings":"set",...}` payloads – use it only for the remaining
admin/diagnostic payloads (`restart`, `reset`, `help`, version reports) listed
in `references/mqtt-protocol.md`.

## Output format (how to respond to the user)

- **A sent command is not a confirmed change.** For `led`, `rgb`, and `relay`,
  the script subscribes first, reads `CekejOdeslat`, publishes the command,
  and waits for a subsequent state report (8 seconds normally; after boot,
  up to the firmware's 30-second DB-sync timeout plus two report cycles and
  10 seconds of margin, capped at 300 seconds).
  The broker's QoS 1 confirmation proves only broker delivery. A later state
  report is not a command-specific ACK; check that its reported value matches
  the request. If no state arrives, use `status` to wait for the next periodic
  report. **Note this is the device-reported logical
  state** – the firmware reports its internal variables and has no physical
  feedback (it does not measure whether the relay contact actually closed or
  the LED actually lit). Say "the device reports the relay as ON", not "the
  pump is definitely running". Verify when the user asks for certainty or when
  the action matters (e.g. relay switching real appliances).
- `status` prints one structured JSON object with these fields:
  - `settings` – the device's reply to `{"settings":"get"}` (IP, firmware
    version, configuration, chip temperature) or `null`;
  - `enabled_devices` – list like `["LED1","RGB"]` decoded from the device's
    `DeviceType` bitmask (only these targets accept commands);
  - `state` – the latest periodic state report (device states,
    brightness/color, `temp`/`hum`/`Amp`/`signal`) or `null`;
  - `note` – set when the result is partial (e.g. settings arrived but no
    state report within the timeout) with advice on what to do;
  - `other_messages` – anything else seen on the topic.
  It waits until BOTH settings and a state report arrive. The settings reply
  is immediate; once it reveals the device's actual `CekejOdeslat`, the wait
  extends automatically to cover the firmware's 30-second DB-sync timeout,
  up to two report cycles, and 10 seconds of margin (hard cap 300 s);
  `--timeout` is a minimum wait. From
  firmware 5.2 (mqttHandler) the device also reports immediately after each
  MQTT command once its boot DB-sync wait has resolved; control commands
  subscribe before publishing and extend their wait to cover a deferred report.
  **After a fresh boot the first state report may be delayed by DB-sync
  retries.** At the default 20 s interval it is typically around 60 s;
  the timing depends on `CekejOdeslat`. Summarize for the
  user as a short bullet list; mention the `note` if present; do not dump raw
  JSON unless asked.
- On failure (timeout, connection refused): the script prints which step failed
  and what to check (broker reachable? config values correct? device powered
  and on Wi-Fi? `DEVICE_TOPIC` matching `DeskName`?). Relay that to the user.

## Security rules

- NEVER read, print or echo the contents of the config file (or any
  credentials) in the chat. Never pass passwords as command-line arguments;
  the user edits the config file themselves.
- Destructive commands (`{"reset":...}`, `{"restart":1}`) require explicit user
  confirmation first. `{"reset":"wifi"}` wipes Wi-Fi + broker settings and
  takes the device offline until reconfigured via its captive portal – warn
  the user.
- Change settings only through the `set` subcommand (supported-key list, typed
  and range-checked values, read-back confirmation); `raw` refuses
  `settings:set` payloads by design.
- The CLI persists only its own config file at the documented per-user
  location. The host may also stage and remove a temporary copy of the script
  for execution; do not modify any other system configuration.
