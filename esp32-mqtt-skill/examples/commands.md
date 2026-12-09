# Worked Examples: User Request → Command → MQTT Payload

All commands are run from the skill folder; `mqtt_control.py` reads the broker
connection and `DEVICE_TOPIC` from `.env`.

## "Turn on the living-room light"

```bash
python scripts/mqtt_control.py led LED1 on
```

Published to `<DEVICE_TOPIC>`: `{"device": "LED1", "state": "on"}`

## "Dim the light to about half"

```bash
python scripts/mqtt_control.py led LED1 on --brightness 128
```

Published: `{"device": "LED1", "state": "on", "brightness": 128}`

## "Make the RGB strip purple"

```bash
python scripts/mqtt_control.py rgb on --color 128 0 255
```

Published: `{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}`

## "Switch the pump relay off"

```bash
python scripts/mqtt_control.py relay off
```

Published: `{"device": "RELAY", "state": "off"}`

## "Is the light on right now?" / "What's the temperature?"

```bash
python scripts/mqtt_control.py status
```

Sends `{"settings":"get"}` and prints the device replies. A typical state report:

```json
{
  "devices": [{"device": "RGB", "state": "on", "spectrumRGB": [128, 0, 255]}],
  "temp": 22.5,
  "tempUnit": "C",
  "hum": 45,
  "signal": -55,
  "bssid": "AA:BB:CC:DD:EE:FF"
}
```

Summarize this for the user, e.g.: "RGB LED is ON (purple), room temperature 22.5 °C,
humidity 45 %, Wi-Fi signal good (−55 dBm)."

## "What settings does my device support?"

```bash
python scripts/mqtt_control.py raw '{"help":1}'
python scripts/mqtt_control.py status --timeout 10
```

## "Report state every 60 seconds instead of 20"

```bash
python scripts/mqtt_control.py raw '{"settings":"set","CekejOdeslat":60}'
```

## Controlling a second device without editing .env

```bash
python scripts/mqtt_control.py --topic Svetlo_06 relay on
```
