# Raspberry Pi Battery Monitor (Blynk MQTT)

Monitors battery voltage, current, and percentage via an INA219 sensor and
publishes live values to Blynk Cloud over MQTT.

## Hardware

- Raspberry Pi
- UPS HAT for Raspberry Pi — 5V 5A Output with 18650 Li-ion Batteries
- INA219 current/voltage sensor (onboard the UPS HAT, read over I2C)

## Requirements

```bash
pip install paho-mqtt --break-system-packages
pip install smbus2 --break-system-packages
```

Verify both are installed:

```bash
python3 -c "import smbus2, paho.mqtt.client; print('all good')"
```

## Blynk Setup

1. Log into [blynk.cloud](https://blynk.cloud) and open your device's template.
2. Go to the **Datastreams** tab and create three Virtual Pin datastreams:

   | Pin | Name         | Data Type | Min | Max |
   |-----|--------------|-----------|-----|-----|
   | V0  | BatteryPercent | Double  | 0   | 100 |
   | V1  | Voltage      | Double    | 0   | 10  |
   | V2  | Current      | Double    | 0   | 10  |

   **Names must not contain spaces** — MQTT topics break on whitespace.
   Use `BatteryPercent`, not `Battery Percent`.

3. Click **Save And Apply** — datastreams don't take effect until applied.
4. Go to your device's **Device Info** tab and copy the **Auth Token**
   (per-device token, not the template ID).
5. Add a **Gauge** widget bound to `BatteryPercent`, and optional
   **Labeled Value** widgets bound to `Voltage` and `Current`.

## Configuration

Open `battery_monitor_mqtt.py` and set:

```python
BLYNK_AUTH       = "your_device_auth_token_here"
VPIN_BATTERY_PCT = "BatteryPercent"
VPIN_VOLTAGE     = "Voltage"
VPIN_CURRENT     = "Current"
```

Adjust battery voltage range if needed:

```python
BATTERY_MIN_V = 6.0    # voltage at 0%
BATTERY_MAX_V = 8.4    # voltage at 100%
```

## Running

```bash
python3 battery_monitor_mqtt.py
```

Expected output:

```
Battery monitor started (Blynk MQTT enabled).
  Poll every : 30s

Connected to Blynk MQTT broker
[2026-07-06 10:15:00]  8.420 V  |  0.0733 A  |  0.616 W  |  95.2%
```

Values should appear live in the Blynk app/dashboard within ~30 seconds.

## Troubleshooting

**"Datastream with pin ds/X not found"**
- Datastream doesn't exist yet, or changes weren't saved — go back to
  Datastreams tab and click **Save And Apply**.
- Datastream name has a space or special character — rename it without
  spaces and update the script to match exactly.

**`[Errno -5] No address associated with hostname`**
- DNS resolution issue specific to Python, often seen in Docker containers
  using Alpine/musl base images. Test from the shell first:
  ```bash
  nc -zv blynk.cloud 8883
  ```
  If that works but Python fails, the container's base image or DNS
  config is the likely cause — switching MQTT (this script) instead of
  the old `blynklib`-based version already avoided this in practice.

**Device shows "offline" in Blynk**
- Confirm the script is actually running and printed
  `Connected to Blynk MQTT broker`.
- Double check `BLYNK_AUTH` is the per-device token, not a template ID.
- Username for MQTT must be the literal string `"device"` — the token
  goes in the password field.

## Checking it's running

```bash
pgrep -fl battery_monitor
```

## Using dotenv for Secrets

Instead of hardcoding `BLYNK_AUTH` directly in the script, you can keep it
in a `.env` file so it's not committed to git.

**1. Install:**

```bash
pip install python-dotenv --break-system-packages
```

**2. Create a `.env` file** in the same directory as the script:

```
BLYNK_AUTH=your_device_auth_token_here
```

No quotes, no spaces around `=`.

**3. Load it in the script:**

```python
from dotenv import load_dotenv
import os

load_dotenv()

BLYNK_AUTH = os.getenv("BLYNK_AUTH")
```

Put `load_dotenv()` near the top of the file, before referencing any env vars.

**4. Keep it out of git:**

```bash
echo ".env" >> .gitignore
```

## Notes

- Runs in the foreground by default. To keep it running persistently
  across reboots, this should eventually be wrapped as a `systemd`
  service — not covered in this README yet.