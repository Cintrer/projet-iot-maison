import time
import network
import json
import dht
import neopixel
from machine import Pin, PWM, SoftI2C
from umqtt.simple import MQTTClient

time.sleep(2)

#Ecran lcd 16x2 I2C
class LCD1602:
    def __init__(self, i2c, addr=0x27):
        self.i2c = i2c
        self.addr = addr
        self.bl = 0x08
        for cmd in (0x33, 0x32, 0x28, 0x0C, 0x06, 0x01):
            self._write(cmd, 0)
            time.sleep_ms(2)

    def _write(self, data, mode):
        for nibble in (data & 0xF0, (data << 4) & 0xF0):
            val = nibble | mode | self.bl
            self.i2c.writeto(self.addr, bytes([val | 0x04]))
            time.sleep_us(80)
            self.i2c.writeto(self.addr, bytes([val & ~0x04]))
            time.sleep_us(80)

    def text(self, l1, l2=""):
        try:
            self._write(0x80, 0)
            for c in f"{l1:<16}"[:16]:
                self._write(ord(c), 1)
            self._write(0xC0, 0)
            for c in f"{l2:<16}"[:16]:
                self._write(ord(c), 1)
        except Exception:
            pass

#config wifi ect 
WIFI_SSID = "S22"
WIFI_PASS = "thomas0209"
BROKER = "broker.emqx.io"
PREFIX = "thomas_iot"

TOPIC_SENSORS = f"{PREFIX}/esp1/sensors".encode()
TOPIC_STATUS1 = f"{PREFIX}/esp1/status".encode()
TOPIC_STATUS2 = f"{PREFIX}/esp2/status".encode()
TOPIC_CMD1 = f"{PREFIX}/esp1/cmd".encode()
TOPIC_CMD2 = f"{PREFIX}/esp2/cmd".encode()

#Matériel
sensor_dht = dht.DHT11(Pin(17))
pir = Pin(14, Pin.IN)

btn_mqtt = Pin(16, Pin.IN)
btn_pir = Pin(27, Pin.IN)
btn_stop = Pin(26, Pin.IN)
rest_mqtt, rest_pir, rest_stop = btn_mqtt.value(), btn_pir.value(), btn_stop.value()

buzzer = PWM(Pin(25))
buzzer.duty(0)

led_r = Pin(18, Pin.OUT)
led_g = Pin(13, Pin.OUT)
led_b = Pin(19, Pin.OUT)
ws_led = neopixel.NeoPixel(Pin(23), 1)

lcd = None
try:
    i2c = SoftI2C(scl=Pin(33), sda=Pin(32), freq=400000)
    if 0x27 in i2c.scan():
        lcd = LCD1602(i2c, 0x27)
except Exception:
    pass

def show_lcd(l1, l2=""):
    print(l1, "|", l2)
    if lcd:
        lcd.text(l1, l2)

#etat du systeme
pitch_hz = 1000
mqtt_enabled = True
pir_enabled = True
surveillance_active = False
alert_active = False
dht_ok = False
last_temp = None
last_hum = None
last_motion = False
cooldown_until = 0
bip_until = 0
color_step = 0
buz_state = 0
msg_until = 0
msg_l1, msg_l2 = "", ""

def temp_msg(l1, l2="", sec=2):
    global msg_until, msg_l1, msg_l2
    msg_l1, msg_l2 = l1, l2
    msg_until = time.ticks_add(time.ticks_ms(), int(sec * 1000))
    show_lcd(l1, l2)

def set_rgb(r, g, b):
    led_r.value(1 if r else 0)
    led_g.value(1 if g else 0)
    led_b.value(1 if b else 0)
    ws_led[0] = (255 if r else 0, 255 if g else 0, 255 if b else 0)
    ws_led.write()

def refresh_lcd():
    if time.ticks_diff(msg_until, time.ticks_ms()) > 0:
        return
    if alert_active:
        show_lcd("!ALERTE INTRUS!", f"Buzzer: {pitch_hz}Hz")
    else:
        t = str(last_temp) if last_temp is not None else "--"
        h = str(last_hum) if last_hum is not None else "--"
        show_lcd(f"T:{t}C H:{h}%", f"MQ:{'ON' if mqtt_enabled else 'OFF'} PIR:{'ON' if pir_enabled else 'OFF'}")

#connexion au wifi
wlan = network.WLAN(network.STA_IF)
wlan.active(False)
time.sleep(0.3)
wlan.active(True)
wlan.connect(WIFI_SSID, WIFI_PASS)

show_lcd("Wi-Fi...", WIFI_SSID)
t0 = 0
while not wlan.isconnected() and t0 < 80:
    time.sleep(0.25)
    t0 += 1

if not wlan.isconnected():
    show_lcd("ERR WIFI 2.4GHz", "Verif S22 !")
    while True:
        time.sleep(1)

show_lcd("Wi-Fi OK !", wlan.ifconfig()[0])
time.sleep(1)

#conexion au broker MQTT
client = MQTTClient("esp32_thomas_998877", BROKER, keepalive=30)

def publish_status(force=False):
    if not mqtt_enabled and not force:
        return
    try:
        client.publish(TOPIC_STATUS1, json.dumps({
            "online": True, "dht": dht_ok, "pir": pir_enabled, "mqtt_enabled": mqtt_enabled
        }))
        client.publish(TOPIC_STATUS2, json.dumps({
            "online": True, "buzzer": True, "rgb": True, "ws2812": True,
            "oled": (lcd is not None), "alert": alert_active, "tone": pitch_hz
        }))
    except Exception as e:
        print("Pub err:", e)

def on_msg(topic, msg):
    global surveillance_active, alert_active, pitch_hz, cooldown_until, bip_until
    try:
        d = json.loads(msg.decode())
        if "tone" in d:
            pitch_hz = max(400, min(2500, int(d["tone"])))
            if not alert_active:
                bip_until = time.ticks_add(time.ticks_ms(), 120)
        if "surveillance" in d:
            surveillance_active = bool(d["surveillance"])
            if not surveillance_active:
                alert_active = False
                buzzer.duty(0)
            temp_msg("Surveillance:", "ON" if surveillance_active else "OFF", 2)
        if "alert" in d:
            alert_active = bool(d["alert"])
            if not alert_active:
                buzzer.duty(0)
                cooldown_until = time.ticks_add(time.ticks_ms(), 4000)
        if d.get("stop_audio"):
            alert_active = False
            buzzer.duty(0)
            cooldown_until = time.ticks_add(time.ticks_ms(), 4000)
        refresh_lcd()
        publish_status()
    except Exception as e:
        print("Msg err:", e)

client.set_callback(on_msg)
try:
    show_lcd("Connexion MQTT", BROKER)
    client.connect()
    client.subscribe(TOPIC_CMD1)
    client.subscribe(TOPIC_CMD2)
    show_lcd("MQTT CONNECTE !", PREFIX)
except Exception as e:
    show_lcd("ERR MQTT BROKER", str(e)[:16])
    time.sleep(3)

publish_status(force=True)

last_send = 0
last_dht = 0
last_blink = 0
last_deb = 0
prev_mqtt, prev_pir, prev_stop = rest_mqtt, rest_pir, rest_stop

while True:
    now = time.ticks_ms()
    if mqtt_enabled:
        try:
            client.check_msg()
        except Exception:
            try:
                client.connect()
                client.subscribe(TOPIC_CMD1)
                client.subscribe(TOPIC_CMD2)
            except Exception:
                pass

    if time.ticks_diff(now, last_deb) >= 150:
        cm, cp, cs = btn_mqtt.value(), btn_pir.value(), btn_stop.value()
        if cm != rest_mqtt and prev_mqtt == rest_mqtt:
            last_deb = now
            mqtt_enabled = not mqtt_enabled
            temp_msg("MQTT:", "ON" if mqtt_enabled else "OFF", 2)
            publish_status(force=True)
        if cp != rest_pir and prev_pir == rest_pir:
            last_deb = now
            pir_enabled = not pir_enabled
            temp_msg("Capteur PIR:", "ON" if pir_enabled else "OFF", 2)
            publish_status()
        if cs != rest_stop and prev_stop == rest_stop:
            last_deb = now
            alert_active = False
            buzzer.duty(0)
            set_rgb(0, 0, 0)
            cooldown_until = time.ticks_add(now, 4000)
            temp_msg("ALARME STOP", "Bouton SW3", 2)
            publish_status()
        prev_mqtt, prev_pir, prev_stop = cm, cp, cs

    motion = bool(pir_enabled and pir.value() == 1)
    if motion != last_motion:
        last_motion = motion
        if mqtt_enabled:
            try:
                client.publish(TOPIC_SENSORS, json.dumps({"temp": last_temp, "hum": last_hum, "motion": motion}))
            except Exception:
                pass

    if motion and surveillance_active and not alert_active and time.ticks_diff(now, cooldown_until) > 0:
        alert_active = True
        refresh_lcd()
        publish_status()

    if alert_active:
        if time.ticks_diff(now, last_blink) >= 200:
            last_blink = now
            buz_state = 1 - buz_state
            if buz_state:
                buzzer.freq(pitch_hz)
                buzzer.duty(512)
            else:
                buzzer.duty(0)
            color_step = (color_step + 1) % 3
            set_rgb(color_step == 0, color_step == 1, color_step == 2)
    elif bip_until != 0 and time.ticks_diff(bip_until, now) > 0:
        buzzer.freq(pitch_hz)
        buzzer.duty(512)
    else:
        bip_until = 0
        buzzer.duty(0)
        set_rgb(0, 0, 0)

    if time.ticks_diff(now, last_dht) >= 3000:
        last_dht = now
        try:
            sensor_dht.measure()
            last_temp = sensor_dht.temperature()
            last_hum = sensor_dht.humidity()
            dht_ok = True
        except Exception:
            dht_ok = False
        refresh_lcd()

    if time.ticks_diff(now, last_send) >= 1500:
        last_send = now
        if mqtt_enabled:
            publish_status()
            try:
                client.publish(TOPIC_SENSORS, json.dumps({"temp": last_temp, "hum": last_hum, "motion": motion}))
            except Exception:
                pass

    time.sleep_ms(10)