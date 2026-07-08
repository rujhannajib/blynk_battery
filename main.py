import smbus2
import time
import paho.mqtt.client as mqtt
from dotenv import load_dotenv
import os

load_dotenv()


# ── Configuration ──────────────────────────────────────────────────────────────
BATTERY_MIN_V   = 6.0       # Voltage at 0%
BATTERY_MAX_V   = 8.4       # Voltage at 100%
POLL_INTERVAL   = 30        # Seconds between sensor readings

BLYNK_AUTH      = os.getenv("BLYNK_AUTH")  # from Blynk Cloud device info page
MQTT_BROKER     = "blynk.cloud"
MQTT_PORT       = 8883       # TLS

# Virtual pin mapping (must match your Datastream setup in Blynk)
VPIN_BATTERY_PCT = "Battery"
VPIN_VOLTAGE     = "Voltage"
VPIN_CURRENT     = "Current"


# ── MQTT Setup ─────────────────────────────────────────────────────────────────
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("Connected to Blynk MQTT broker")
    else:
        print(f"MQTT connection failed, rc={rc}")

def on_disconnect(client, userdata, rc, properties=None):
    print(f"MQTT disconnected, rc={rc}")

client = mqtt.Client(client_id="rujhanpi-battery")
client.username_pw_set("device", BLYNK_AUTH)
client.tls_set()  # uses system CA certs, standard TLS
client.on_connect = on_connect
client.on_disconnect = on_disconnect

# ── INA219 Driver ──────────────────────────────────────────────────────────────
_REG_CONFIG       = 0x00
_REG_BUSVOLTAGE   = 0x02
_REG_POWER        = 0x03
_REG_CURRENT      = 0x04
_REG_CALIBRATION  = 0x05

class INA219:
    def __init__(self, i2c_bus=1, addr=0x42):
        self.bus  = smbus2.SMBus(i2c_bus)
        self.addr = addr
        self._cal_value   = 4096
        self._current_lsb = 0.1
        self._power_lsb   = 0.002
        self._configure()

    def _configure(self):
        self.write(_REG_CALIBRATION, self._cal_value)
        config = (0x01 << 13) | (0x03 << 11) | (0x0D << 7) | (0x0D << 3) | 0x07
        self.write(_REG_CONFIG, config)

    def read(self, address):
        data = self.bus.read_i2c_block_data(self.addr, address, 2)
        return (data[0] * 256) + data[1]

    def write(self, address, data):
        self.bus.write_i2c_block_data(self.addr, address, [(data & 0xFF00) >> 8, data & 0xFF])

    def getBusVoltage_V(self):
        self.write(_REG_CALIBRATION, self._cal_value)
        return (self.read(_REG_BUSVOLTAGE) >> 3) * 0.004

    def getCurrent_mA(self):
        value = self.read(_REG_CURRENT)
        if value > 32767:
            value -= 65535
        return value * self._current_lsb

    def getPower_W(self):
        self.write(_REG_CALIBRATION, self._cal_value)
        value = self.read(_REG_POWER)
        if value > 32767:
            value -= 65535
        return value * self._power_lsb


# ── Helpers ────────────────────────────────────────────────────────────────────
def calc_percent(voltage):
    p = (voltage - BATTERY_MIN_V) / (BATTERY_MAX_V - BATTERY_MIN_V) * 100
    return max(0.0, min(100.0, p))


# ── Main Loop ──────────────────────────────────────────────────────────────────
def main():
    ina219 = INA219(addr=0x42)

    print("Battery monitor started (Blynk MQTT enabled).")
    print(f"  Poll every : {POLL_INTERVAL}s\n")

    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=45)
    client.loop_start()  # background thread handles the MQTT network loop

    try:
        while True:
            try:
                voltage = ina219.getBusVoltage_V()
                current = ina219.getCurrent_mA()
                power   = ina219.getPower_W()
                percent = calc_percent(voltage)
                ts      = time.strftime("%Y-%m-%d %H:%M:%S")

                print(f"[{ts}]  {voltage:.3f} V  |  {current/1000:.4f} A  |  {power:.3f} W  |  {percent:.1f}%")

                client.publish(f"ds/{VPIN_BATTERY_PCT}", round(percent, 1))
                client.publish(f"ds/{VPIN_VOLTAGE}", round(voltage, 3))
                client.publish(f"ds/{VPIN_CURRENT}", round(current / 1000, 4))

            except Exception as e:
                print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] ✗  Read error: {e}")

            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()