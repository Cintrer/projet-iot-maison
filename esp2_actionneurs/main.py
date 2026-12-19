import time
import network
import json
import neopixel
import gc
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

#config
WIFI_SSID = "S22"
WIFI_PASS = "thomas0209"
BROKER = "broker.emqx.io"
PREFIX = "thomas_iot"

TOPIC_SENSORS = f"{PREFIX}/esp1/sensors".encode()
TOPIC_STATUS2 = f"{PREFIX}/esp2/status".encode()
TOPIC_CMD2 = f"{PREFIX}/esp2/cmd".encode()

#Matériel
btn_stop = Pin(26, Pin.IN)
rest_stop = btn_stop.value()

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
surveillance_active = False
alert_active = False
last_temp = None
last_hum = None
cooldown_until = 0
bip_until = 0
color_step = 0
buz_state = 0
msg_until = 0

def temp_msg(l1, l2="", sec=2):
    global msg_until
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
        show_lcd(f"T:{t}C H:{h}%", f"Surv:{'ON' if surveillance_active else 'OFF'} {pitch_hz}Hz")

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
client = MQTTClient(f"esp32_2_thomas_{time.ticks_ms()}", BROKER, keepalive=60)

def publish_status():
    try:
        client.publish(TOPIC_STATUS2, json.dumps({
            "online": True, "buzzer": True, "rgb": True, "ws2812": True,
            "oled": (lcd is not None), "alert": alert_active, "tone": pitch_hz
        }))
    except Exception as e:
        print("Pub err:", e)

def on_msg(topic, msg):
    global surveillance_active, alert_active, pitch_hz, cooldown_until, bip_until, last_temp, last_hum
    try:
        d = json.loads(msg.decode())
        if topic == TOPIC_SENSORS:
            if "temp" in d:
                last_temp = d["temp"]
            if "hum" in d:
                last_hum = d["hum"]
            motion = bool(d.get("motion", False))
            if motion and surveillance_active and not alert_active and time.ticks_diff(time.ticks_ms(), cooldown_until) > 0:
                alert_active = True
                publish_status()
            refresh_lcd()
            return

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

def connect_mqtt():
    global client
    try:
        client.disconnect()
    except Exception:
        pass
    client = MQTTClient(f"esp32_2_thomas_{time.ticks_ms()}", BROKER, keepalive=60)
    client.set_callback(on_msg)
    client.connect()
    client.subscribe(TOPIC_CMD2)
    client.subscribe(TOPIC_SENSORS)

try:
    show_lcd("Connexion MQTT", BROKER)
    connect_mqtt()
    show_lcd("MQTT ESP2 OK !", PREFIX)
except Exception as e:
    show_lcd("ERR MQTT BROKER", str(e)[:16])
    time.sleep(2)

publish_status()

last_send = 0
last_blink = 0
last_deb = 0
last_reconnect = 0
last_gc = 0
mqtt_ok = True
prev_stop = rest_stop

while True:
    now = time.ticks_ms()

    if time.ticks_diff(now, last_gc) >= 15000:
        last_gc = now
        gc.collect()

    if not wlan.isconnected():
        mqtt_ok = False
        if time.ticks_diff(now, last_reconnect) >= 5000:
            last_reconnect = now
            print("Reconnexion Wi-Fi...")
            try:
                wlan.connect(WIFI_SSID, WIFI_PASS)
            except Exception:
                pass
    elif mqtt_ok:
        try:
            client.check_msg()
        except Exception as e:
            print("MQTT perdu:", e)
            mqtt_ok = False
            last_reconnect = now
    elif time.ticks_diff(now, last_reconnect) >= 4000:
        last_reconnect = now
        try:
            connect_mqtt()
            mqtt_ok = True
            print("MQTT ESP2 reconnecte !")
            publish_status()
        except Exception as e:
            print("Echec reconnexion MQTT:", e)

    if time.ticks_diff(now, last_deb) >= 150:
        cs = btn_stop.value()
        if cs != rest_stop and prev_stop == rest_stop:
            last_deb = now
            alert_active = False
            buzzer.duty(0)
            set_rgb(0, 0, 0)
            cooldown_until = time.ticks_add(now, 4000)
            temp_msg("ALARME STOP", "Bouton SW3", 2)
            if mqtt_ok:
                publish_status()
        prev_stop = cs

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

    if time.ticks_diff(now, last_send) >= 2000:
        last_send = now
        if mqtt_ok:
            publish_status()
        refresh_lcd()

    time.sleep_ms(10)