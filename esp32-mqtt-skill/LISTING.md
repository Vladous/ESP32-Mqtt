# Podklady pro Agensi formulář (NENÍ součástí zipu)

Pravidla: název max 60 znaků, summary max 300 znaků, „What it does“ 3–6 funkcí,
**žádné externí odkazy** v textech nabídky (ani GitHub, ani vlastní web).

## Logo

512 × 512 px – doporučuji vyrobit z fotky desky nebo schématu (Images/ v repu),
bez textu, jednoduchý motiv (ESP32 čip + žárovka).

## Name (max 60 znaků)

```
ESP32 MQTT Controller: Lights, RGB & Relay for Smart Home
```
(58 znaků)

## Summary (max 300 znaků)

```
Control ESP32-based smart-home devices from your AI agent: dimmable white LEDs,
an RGB LED and a relay over your own local MQTT broker. Includes ready-to-flash
firmware, a safe Python CLI, full protocol reference and worked examples.
Runs fully on your network - no cloud, no accounts.
```
(287 znaků)

## What it does (3–6 funkcí)

1. Turns lights and relays on/off and dims LEDs (0–255) by natural-language requests
2. Sets any RGB color on the LED strip output
3. Reads live device status: states, brightness, color, temperature, humidity, Wi-Fi signal
4. Changes device settings safely through a validated whitelist (reporting interval, units, night mode)
5. Guides you through flashing the included open-source ESP32 firmware and first-boot setup
6. Keeps credentials local: broker details stay in a .env file, never in the chat

## Description

```
Turn your AI agent into a smart-home controller for ESP32 devices.

This skill contains everything needed end to end: the complete, open-source
ESP32 firmware (Arduino) for up to three dimmable white LEDs, an RGB LED and a
relay, plus a small auditable Python CLI the agent uses to publish MQTT commands,
a full protocol reference and worked request-to-command examples.

How it works: you flash the included firmware to any ESP32 board, enter your
Wi-Fi and MQTT broker details in the device's captive portal, and fill one local
.env file. From then on you just ask your agent - "turn on the desk light",
"make the strip purple", "is the relay on?" - and it runs the bundled CLI
against your own broker.

Everything runs on your network. There is no cloud service, no account, and no
telemetry; the only runtime network traffic is MQTT to the broker you configure.
Destructive actions (restart, factory reset) always require your confirmation,
and settings changes go through a validated whitelist so the agent cannot
misconfigure your device.

Requirements: an MQTT broker that accepts anonymous device connections (e.g.
Mosquitto on a private network), Python 3.9+, and an ESP32 board. Setup scripts
create an isolated Python environment - no global changes to your machine.
```

## See it in action

```
You: "Make the LED strip warm purple and dim the desk lamp to 30%."

Agent:
- runs: python scripts/mqtt_control.py rgb on --color 180 0 120
- runs: python scripts/mqtt_control.py led LED1 on --brightness 77
- replies: "Done - RGB strip is purple, desk lamp dimmed to 30%."

You: "What's the state of the workshop device?"

Agent:
- runs: python scripts/mqtt_control.py status
- replies: "RGB strip ON (purple), desk lamp ON at 30%, relay OFF,
  room 22.5 °C / 45 % humidity, Wi-Fi signal good."
```

## Technical details (volitelné)

```
Transport: MQTT 3.1.1 (PubSubClient), JSON payloads up to ~950 B.
Device topic = configurable device name; state reports published periodically.
CLI: Python 3.9+, paho-mqtt (1.x/2.x), python-dotenv; works on Windows/macOS/Linux.
Firmware: ESP32 Arduino core + ArduinoJson, PubSubClient, WiFiManager, DHTesp;
optional sensors (DHT temperature/humidity, current draw, clap, wave) and OTA.
Tested agents: works with any agent able to run local shell commands.
```

## Cena

První vydání: **Free** (bez nutnosti Stripe/KYC). Po prvních recenzích zvážit $5.
Pozor: uživatelé free verze budou po zpoplatnění muset zaplatit.
