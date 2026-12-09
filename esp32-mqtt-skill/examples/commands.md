# Worked Examples: User Request → Command → MQTT Payload

`mqtt_control.py` below means the temporary copy of `scripts/mqtt_control.py`
(the agent fetches the file, writes it unchanged to a temporary location and
runs it with Python). The CLI reads its configuration from a persistent
per-user file created by `python mqtt_control.py init` (broker connection and
`DEVICE_TOPIC`).

## First run: "Set up my ESP32 light"

```bash
python mqtt_control.py init
```

Prints the config file path; the user edits it with their broker address and
device topic. Then verify connectivity with `status`.

## "Turn on the living-room light"

```bash
python mqtt_control.py led LED1 on
```

Published to `<DEVICE_TOPIC>`: `{"device": "LED1", "state": "on"}`

The script reports the command was **sent** (broker-confirmed). Tell the user it
was sent; to claim the light is actually on, verify with `status` first.

## "Dim the light to about half"

```bash
python mqtt_control.py led LED1 on --brightness 128
```

Published: `{"device": "LED1", "state": "on", "brightness": 128}`

## "Make the RGB strip purple – and make sure it worked"

```bash
python mqtt_control.py rgb on --color 128 0 255
python mqtt_control.py status
```

First command publishes `{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}`.
From firmware 5.2 the device reports its state immediately after the command,
so `status` confirms quickly (older firmware reports on the next periodic
cycle). `status` must show the new color in `state.devices` before confirming
to the user – phrased as the **device-reported state** ("the device reports the
RGB as on"), since the firmware has no physical feedback on outputs.

## "Switch the pump relay off"

```bash
python mqtt_control.py relay off
```

Published: `{"device": "RELAY", "state": "off"}` – for relays switching real
appliances, always verify with `status` before reporting the result.

## "Is the light on right now?" / "What's the temperature?"

```bash
python mqtt_control.py status
```

Sends `{"settings":"get"}`, waits for BOTH the settings reply and a state
report (once the reply reveals the device's `CekejOdeslat`, the wait extends to
cover one full report cycle, capped at 300 s) and prints one structured JSON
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

If `state` is `null`, the `note` field explains why and what to do (**after a
fresh boot the first report takes ~2–3 report cycles**, ~60 s at the default
20 s interval). Summarize for the user, e.g.: "The device reports the RGB LED
ON (purple), room temperature 22.5 °C, humidity 45 %, Wi-Fi signal good
(−55 dBm)."

## "What settings does my device support?"

```bash
python mqtt_control.py raw '{"help":1}'
python mqtt_control.py status
```

## "Report state every 60 seconds instead of 20"

```bash
python mqtt_control.py set CekejOdeslat 60
```

Published: `{"settings": "set", "CekejOdeslat": 60.0}` – the `set` subcommand
validates the key against its supported-key list, converts the value type and
enforces client-side safety ranges derived from the firmware sources (here
1–86400 s; the firmware itself does not validate). Out-of-range values like
`set NightStartHour 999` are rejected locally. After publishing, the CLI reads
the settings back from the device and prints a verification line
(`confirmed` / `NOT confirmed`), and reminds you that interval changes apply
only after a device restart.

## Controlling a second device without editing the config

```bash
python mqtt_control.py --topic Svetlo_06 relay on
```
