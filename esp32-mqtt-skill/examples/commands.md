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

The script subscribes before publishing, then waits up to 8 seconds for a
subsequent state report. It reports the command as **sent** when the broker
confirms delivery. A later matching state report is device-reported evidence,
not a command-specific acknowledgment or physical feedback.

## "Dim the light to about half"

```bash
python mqtt_control.py led LED1 on --brightness 128
```

Published: `{"device": "LED1", "state": "on", "brightness": 128}`

## "Make the RGB strip purple – and make sure it worked"

```bash
python mqtt_control.py rgb on --color 128 0 255
```

The command publishes `{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}`.
The CLI is already subscribed before publishing. From firmware 5.2 it can
capture the resulting immediate state report; older firmware may not report
within the 8-second window. Confirm only a matching **device-reported state**
("the device reports the RGB as on"); the firmware has no physical feedback.

## "Switch the pump relay off"

```bash
python mqtt_control.py relay off
```

Published: `{"device": "RELAY", "state": "off"}`. For relays switching real
appliances, confirm a matching state report; it still does not prove the
physical contact or appliance switched.

## "Is the light on right now?" / "What's the temperature?"

```bash
python mqtt_control.py status
```

Sends `{"settings":"get"}`, waits for BOTH the settings reply and a state
report (once the reply reveals `CekejOdeslat`, the wait extends to cover the
firmware's 30-second DB-sync timeout, up to two report cycles and 10 s of
margin, capped at 300 s) and prints one structured JSON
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
fresh boot the first report is delayed by DB-sync retries**, typically ~60 s
at the default 20 s interval). Summarize for the user, e.g.: "The device reports the RGB LED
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

The CLI publishes `{"settings":"set","CekejOdeslat":60.0,"requestId":42}` – the `set` subcommand
validates the key against its supported-key list, converts the value type and
enforces client-side safety ranges derived from the firmware sources (here
1–86400 s; the firmware itself does not validate). Out-of-range values like
`set NightStartHour 999` are rejected locally. After publishing, the CLI waits
for a correlated firmware reply that reopens NVS and reads the value back,
then reads the runtime settings. It confirms both read-backs; a physical reboot
test is still needed to verify survival across power loss. Interval changes
apply only after a device restart.

## Controlling a second device without editing the config

```bash
python mqtt_control.py --topic Svetlo_06 relay on
```
