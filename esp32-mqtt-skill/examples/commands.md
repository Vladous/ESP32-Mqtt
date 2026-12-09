# Worked Examples: User Request → Command → MQTT Payload

The CLI reads its configuration from a persistent per-user file created by
`python scripts/mqtt_control.py init` (broker connection and `DEVICE_TOPIC`).

## First run: "Set up my ESP32 light"

```bash
python scripts/mqtt_control.py init
```

Prints the config file path; the user edits it with their broker address and
device topic. Then verify connectivity with `status`.

## "Turn on the living-room light"

```bash
python scripts/mqtt_control.py led LED1 on
```

Published to `<DEVICE_TOPIC>`: `{"device": "LED1", "state": "on"}`

The script reports the command was **sent** (broker-confirmed). Tell the user it
was sent; to claim the light is actually on, verify with `status` first.

## "Dim the light to about half"

```bash
python scripts/mqtt_control.py led LED1 on --brightness 128
```

Published: `{"device": "LED1", "state": "on", "brightness": 128}`

## "Make the RGB strip purple – and make sure it worked"

```bash
python scripts/mqtt_control.py rgb on --color 128 0 255
python scripts/mqtt_control.py status
```

First command publishes `{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}`.
Then `status` must show the new color in `state.devices` before confirming
success to the user.

## "Switch the pump relay off"

```bash
python scripts/mqtt_control.py relay off
```

Published: `{"device": "RELAY", "state": "off"}` – for relays switching real
appliances, always verify with `status` before reporting the result.

## "Is the light on right now?" / "What's the temperature?"

```bash
python scripts/mqtt_control.py status
```

Sends `{"settings":"get"}`, then waits (default up to 35 s) for BOTH the
settings reply and a periodic state report, and prints one structured JSON
object:

```json
{
  "settings": {"ip": "192.168.1.42", "deviceList": 8, "Verze": "5.0", "TeplotaChip": 36},
  "enabled_devices": ["RGB"],
  "state": {
    "devices": [{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}],
    "temp": 22.5, "tempUnit": "C", "hum": 45, "signal": -55
  },
  "other_messages": [],
  "note": null
}
```

If `state` is `null`, the `note` field explains why and what to do (state
reports repeat every `CekejOdeslat` seconds, default 20, and can be delayed
~30 s after boot). Summarize for the user, e.g.: "RGB LED is ON (purple), room
temperature 22.5 °C, humidity 45 %, Wi-Fi signal good (−55 dBm)."

## "What settings does my device support?"

```bash
python scripts/mqtt_control.py raw '{"help":1}'
python scripts/mqtt_control.py status
```

## "Report state every 60 seconds instead of 20"

```bash
python scripts/mqtt_control.py set CekejOdeslat 60
```

Published: `{"settings": "set", "CekejOdeslat": 60.0}` – the `set` subcommand
validates the key against the firmware whitelist, converts the value type and
enforces a sanity range (here 1–86400 s). Out-of-range values like
`set NightStartHour 999` are rejected locally.

## Controlling a second device without editing the config

```bash
python scripts/mqtt_control.py --topic Svetlo_06 relay on
```
