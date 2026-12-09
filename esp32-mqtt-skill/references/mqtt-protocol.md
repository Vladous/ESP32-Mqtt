# ESP32-Mqtt MQTT Protocol Reference

Complete reference of topics and JSON payloads understood by the
[ESP32-Mqtt firmware](https://github.com/Vladous/ESP32-Mqtt).

## Topics

| Topic | Direction | Purpose |
|---|---|---|
| `<DEVICE_TOPIC>` (= `DeskName` from `config.h`) | both | Commands TO the device and state reports FROM the device |
| `Led_brightness` | to device | Global control-LED brightness + local time for night mode |
| `logs` | from device | Debug log messages (JSON) from all devices |
| `version` | from device | Retained firmware-version report (after `reportFirmwareVersion`) |
| `<DEVICE_TOPIC>/db-sync` | from device | Request to an optional external state database after boot |
| `<DEVICE_TOPIC>/db-sync-result` | from device | Result of the DB sync attempt |

All payloads are JSON. Maximum payload size is ~950 bytes
(`MQTT_MAX_PACKET_SIZE 1024` in PubSubClient).

## Device control payloads (publish to `<DEVICE_TOPIC>`)

| Target | Payload |
|---|---|
| White LED 1/2/3 | `{"device":"LED1","state":"on","brightness":180}` (`LED1`/`LED2`/`LED3`, brightness 0–255, optional) |
| RGB LED | `{"device":"RGB","state":"on","spectrumRGB":[255,0,128]}` (each component 0–255, `spectrumRGB` optional) |
| Relay | `{"device":"RELAY","state":"on"}` (`"on"`/`"off"`) |

The device only reacts to targets enabled in its `DeviceType` bitmask
(`LED_WHITE1 | LED_WHITE2 | LED_WHITE3 | LED_RGB | DEVICE_RELAY`); other targets are
silently ignored.

## Administration / diagnostics payloads (publish to `<DEVICE_TOPIC>`)

| Payload | Effect |
|---|---|
| `{"settings":"get"}` | Device replies on its topic with IP, hostname, firmware version, configuration and chip temperature |
| `{"settings":"set","<key>":<value>}` | Change stored settings (persisted in NVS Preferences) |
| `{"help":1}` | Device replies with the list of supported commands and setting keys |
| `{"restart":1}` | Reboot the device |
| `{"reset":"calibre"}` | Reset calibration data |
| `{"reset":"wifi"}` | Wipe Wi-Fi + broker settings; device reopens its captive portal (goes offline!) |
| `{"boardVersion":1}` | Reply with chip model/revision, MAC, SDK and board info |
| `{"reportFirmwareVersion":1}` | Publish per-module firmware versions to `version` (retained) and to the device topic |

### `settings:set` keys

`CekejOdeslat` (s, state-report interval), `CekejMereni` (s, sensor-measure interval),
`KalibrT` / `KalibrV` (temperature calibration), `TempUnit` (`"C"`/`"F"`),
`ClapThreshold`, `CekejDetectClap` (clap detection), `DistanceSet`,
`DistanceUnit` (`"cm"`/`"inch"`) (wave sensor), `NightKontrolLed`,
`NightKontrolLedEnable`, `NightStartHour`, `NightStartMin`, `NightEndHour`,
`NightEndMin` (night mode of the control LEDs).

Keys related to a sensor are accepted only when that sensor is enabled in `config.h`;
the `{"help":1}` reply lists exactly which keys the device supports.

## State reports (published by the device to `<DEVICE_TOPIC>`)

Published periodically (every `CekejOdeslat` seconds) and after each state change:

```json
{
  "devices": [
    {"device": "LED1", "state": "on", "brightness": 180},
    {"device": "RGB", "state": "on", "spectrumRGB": [255, 0, 128]},
    {"device": "RELAY", "state": "off"}
  ],
  "temp": 22.5,
  "tempUnit": "C",
  "hum": 45,
  "Amp": 0.12,
  "signal": -55,
  "bssid": "AA:BB:CC:DD:EE:FF"
}
```

`temp`/`tempUnit`/`hum` appear only with the DHT sensor enabled, `Amp` only with the
current sensor enabled. Only devices enabled in `DeviceType` appear in `devices`.

## Boot behaviour: DB sync

After boot the device publishes a request to `<DEVICE_TOPIC>/db-sync` asking an
optional external database service to restore its last state, and holds periodic
state reports until it gets an answer. If nothing answers, it retries up to 6 times
(every 5 s) and gives up after ~30 s, falling back to local defaults – this is normal
when no such service exists. Publishing `{"dbSyncDone":1}` to `<DEVICE_TOPIC>` ends
the wait immediately.

## Connection facts

- The firmware connects to the broker **anonymously** (no MQTT username/password)
  and **without TLS** – all traffic is plaintext. The broker must allow
  anonymous connections (e.g. `allow_anonymous true` in Mosquitto). There is no
  per-device access separation: any client on the broker can publish to any
  device topic. Do not use a public or shared broker and do not send sensitive
  data over this link; run a private broker on a trusted network, optionally
  with ACLs for other clients. CLI-side credentials do not protect the device's
  own connection.
- Broker address and port are entered in the WiFiManager captive portal on first
  boot (or after `{"reset":"wifi"}`), not in the source code.
- The MQTT client ID is `<DeskName>-<random suffix>`, so multiple devices may share
  a broker as long as their `DeskName` values differ.

## Firmware source and building

The firmware is the open-source **ESP32-Mqtt** project (MIT license); the user
downloads the source from its GitHub repository (Vladous/ESP32-Mqtt) – this
package intentionally contains no firmware files.

- **Supported board: LOLIN S2 Mini (ESP32-S2).** Pin assignments in
  `devicePins.cpp` are fixed for this board; other ESP32 boards require editing
  that file (e.g. classic ESP32 has GPIO39 input-only and GPIO6–11 reserved).
- **Default configuration enables only the RGB LED** (`DeviceType = LED_RGB` in
  `config.h`). White LEDs and the relay must be enabled there explicitly and
  the matching hardware connected; sensors have separate `use*` switches.
- Arduino libraries required (Library Manager): `ArduinoJson`, `PubSubClient`
  (knolleary), `WiFiManager` (tzapu), `DHTesp` (only with the DHT sensor
  enabled), on top of the standard ESP32 Arduino core (provides WiFi, Ticker,
  Preferences, ArduinoOTA). For payloads over 238 bytes raise
  `MQTT_MAX_PACKET_SIZE` to 1024 in `PubSubClient.h`.
