# Podklady pro Agensi formulář (NENÍ součástí zipu)

Pole podle aktuálního formuláře (docs/submit-on-the-website). Pravidla: název
max 60 znaků (ne jako název souboru), summary max 300 znaků, „What it does“
3–6 položek začínajících slovesem, **žádné odkazy na jiné weby** v textech
nabídky (ani GitHub, ani vlastní web) – službu lze jmenovat, ale bez odkazu.

## Logo

512 × 512 px, do 5 MB – vyrobit z fotky desky nebo schématu (Images/ v repu),
bez textu, jednoduchý motiv (ESP32 čip + žárovka).

## Name (max 60 znaků)

```
ESP32 MQTT Controller: Lights, RGB & Relay for Smart Home
```
(58 znaků)

## Summary (max 300 znaků)

```
Control ESP32 smart-home devices from your AI agent: dimmable white LEDs, an
RGB LED and a relay. Everything runs through your own local MQTT broker - no
separate IoT cloud service or vendor account required. Works with the
open-source ESP32-Mqtt firmware (MIT).
```
(263 znaků)

## What it does (3–6, začínat slovesem)

1. Turns lights and relays on/off and dims LEDs (0–255) from natural-language requests
2. Sets any RGB color on the LED output
3. Reads live device status and verifies the device-reported state after commands: states, brightness, color, temperature, humidity, Wi-Fi signal
4. Changes device settings safely through a validated whitelist with range checks (reporting interval, units, night mode)
5. Guides you through building and flashing the open-source ESP32-Mqtt firmware and first-boot setup
6. Keeps credentials local: broker details stay in a per-user config file, never in the chat

## Who it's for (max 4)

| Who | What they get | A request to try |
|---|---|---|
| Smart-home tinkerers | Voice-of-agent control of DIY ESP32 lights without any cloud | "Turn the workshop RGB strip blue" |
| Home-lab owners | A safe CLI bridge between their agent and a private Mosquitto broker | "Is the grow-light relay on right now?" |
| ESP32 beginners | A guided path from bare board to agent-controlled device | "Help me flash and configure my ESP32 light" |

## Description (Markdown, „About this skill“)

```
Your ESP32 lights and relays, controlled by your AI agent - with no IoT cloud
in between.

**The problem:** DIY ESP32 devices are easy to build but awkward to control.
Vendor apps want accounts and clouds; raw MQTT means remembering topics and
JSON payloads.

**How it works:** this skill teaches your agent the complete MQTT protocol of
the open-source ESP32-Mqtt firmware (MIT licensed). A small, auditable Python
CLI publishes the commands: on/off and dimming for up to three white LEDs, any
RGB color, and a relay. A status command reads the device-reported state back,
so the agent can verify a command was accepted by the device instead of just
assuming it did. Configuration lives in one per-user file created by an init
command; your broker password never appears in the chat or in command lines.

**Why this beats prompting it yourself:** the agent gets the exact topic
structure, payload schemas, a validated settings whitelist with range checks,
troubleshooting steps and worked examples - no guessing, no malformed
payloads, no accidental misconfiguration.

**Requirements:** your own MQTT broker (e.g. Mosquitto) on a private, trusted
network; it must accept anonymous device connections. Python 3.11+ with the
paho-mqtt package. A LOLIN S2 Mini (ESP32-S2) board flashed with the
ESP32-Mqtt firmware, which you download from its public repository (MIT).

**Known limitations:** the firmware connects to the broker anonymously and
without TLS - use a private broker only. The default firmware configuration
enables just the RGB LED; white LEDs, the relay and sensors are enabled in
config.h. Other ESP32 boards than the LOLIN S2 Mini require editing the pin
mapping. Status shows the device-reported logical state; the hardware has no
physical feedback on outputs (it does not measure the relay contact or light).
Interval settings are applied by the firmware only after a device restart. The
firmware sends no telemetry to the author or any vendor service - device data
is published to your MQTT broker, and status data requested by your AI agent
is processed under that agent provider's privacy terms.
```

## See it in action (700+ znaků doporučeno)

```
You: "Make the RGB strip purple, and make sure it really happened."

Agent:
1. Runs: python mqtt_control.py rgb on --color 128 0 255
   Output: Command sent to topic 'Svetlo_05':
   {"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}
   Note: the broker confirmed delivery; this does NOT confirm the device
   executed it.
2. Runs: python mqtt_control.py status
   Output (shortened): {"enabled_devices": ["RGB"], "state": {"devices":
   [{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}],
   "signal": -55}}
3. Replies: "The command was sent, and the device subsequently reported the
   requested state - RGB strip ON with color 128/0/255 (purple). Wi-Fi signal
   is good (-55 dBm). Note this is the state the device reports; the hardware
   has no physical light sensor."

You: "What's the temperature in the workshop?"

Agent runs status again and replies: "22.5 °C at 45 % humidity, measured by
the DHT sensor on your ESP32."
```

## Technical details (volitelné)

```
Transport: MQTT 3.1.1 (PubSubClient), JSON payloads up to ~950 B, QoS 1.
Device topic = configurable device name; state reports published periodically.
CLI: single-file Python 3.11+ script, dependency paho-mqtt (1.x/2.x);
config in %APPDATA%\esp32-mqtt\.env or ~/.config/esp32-mqtt/.env, created by
an init command; env-var overrides; --config for custom paths.
Firmware: ESP32 Arduino core + ArduinoJson, PubSubClient, WiFiManager, DHTesp;
board LOLIN S2 Mini (ESP32-S2); optional sensors (DHT, current, clap, wave)
and OTA. Source public under MIT.
```

## Compatibility note

```
Requires an AI agent with local shell execution and network access to your
MQTT broker (cloud-hosted agents without access to your LAN will not work).
Python 3.11+. Device: LOLIN S2 Mini (ESP32-S2); other boards need a pin-map
edit.
```

## Categories / Tags

Kategorie: Smart home / IoT / Developer tools (max 3, první určuje stránku).
Tagy: esp32, mqtt, smart home, iot, lights, relay, home automation, mosquitto.

## Permissions (kontrola po detekci ze ZIPu)

Očekávané: shell/python execution; síť (MQTT broker uživatele); čtení a zápis
jednoho konfiguračního souboru v uživatelském profilu
(`%APPDATA%\esp32-mqtt\.env` / `~/.config/esp32-mqtt/.env`); čtení proměnných
prostředí (MQTT_BROKER, MQTT_PORT, MQTT_USER, MQTT_PASS, DEVICE_TOPIC). Nic
dalšího.

## Cena a plán monetizace

**Start: Free** (bez nutnosti Stripe/KYC) – cíl: recenze, ověření instalace u
reálných uživatelů, data o zájmu z Creator Studia (page views, uses).

**Přechod na placené – připraveno od začátku:**

1. **Kritéria pro přepnutí** (stačí splnit většinu):
   - alespoň ~5 recenzí / vyšší desítky uses,
   - žádné nevyřešené problémy s instalací od uživatelů,
   - ověřeno na min. 2 agentech (Claude + další).
2. **Před přepnutím** dokončit Stripe Connect onboarding + KYC (IBAN, doklad,
   FO/OSVČ) – bez toho nelze placený skill aktivovat. Lze udělat kdykoli předem.
3. **Cena po přepnutí: $5** (z toho 70 % = $3.50/prodej). Pozn.: pod $5 platí
   zákazníci jen z Agensi kreditu, od $5 i kartou – další důvod pro $5.
   Po dalších recenzích případně $9.99 (medián placených skillů).
4. **Pozor:** stávající free uživatelé po zpoplatnění ztrácí přístup a museli by
   koupit (potvrzuje se při změně). Proto přepnout spíš dřív (malá báze), nebo
   alternativa: nechat free verzi a vydat placenou „Pro“ variantu + bundle.
5. **Při přepnutí** využít time-boxed launch slevu a ohlásit jako update.

**Průběžně:** shipovat updaty (pro kupce zdarma), sbírat feedback z recenzí.
