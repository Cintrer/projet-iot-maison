import time
import network
import json
import dht
import gc
from machine import Pin
from umqtt.simple import MQTTClient

time.sleep(2)

#config
WIFI_SSID = "S22"
WIFI_PASS = "thomas0209"
BROKER = "broker.emqx.io"
PREFIX = "thomas_iot"

TOPIC_SENSORS = f"{PREFIX}/esp1/sensors".encode()
TOPIC_STATUS1 = f"{PREFIX}/esp1/status".encode()
TOPIC_CMD1 = f"{PREFIX}/esp1/cmd".encode()

#Matériel (broches P sur l'ESP32 seul)
sensor_dht = dht.DHT11(Pin(17))
pir = Pin(14, Pin.IN)

btn_mqtt = Pin(16, Pin.IN)
btn_pir = Pin(27, Pin.IN)
rest_mqtt, rest_pir = btn_mqtt.value(), btn_pir.value()

#etat du systeme
mqtt_enabled = True
pir_enabled = True
dht_ok = False
last_temp = None
last_hum = None
last_motion = False

#connexion au wifi
wlan = network.WLAN(network.STA_IF)
wlan.active(False)
time.sleep(0.3)
wlan.active(True)
wlan.connect(WIFI_SSID, WIFI_PASS)

print("Wi-Fi...", WIFI_SSID)
t0 = 0
while not wlan.isconnected() and t0 < 80:
    time.sleep(0.25)
    t0 += 1

if not wlan.isconnected():
    print("ERR WIFI 2.4GHz | Verif S22 !")
    while True:
        time.sleep(1)

print("Wi-Fi OK !", wlan.ifconfig()[0])

#conexion au broker MQTT
client = MQTTClient(f"esp32_1_thomas_{time.ticks_ms()}", BROKER, keepalive=60)

def publish_status(force=False):
    if not mqtt_enabled and not force:
        return
    try:
        client.publish(TOPIC_STATUS1, json.dumps({
            "online": True, "dht": dht_ok, "pir": pir_enabled, "mqtt_enabled": mqtt_enabled
        }))
    except Exception as e:
        print("Pub err:", e)

def on_msg(topic, msg):
    global pir_enabled, mqtt_enabled
    try:
        d = json.loads(msg.decode())
        if "pir" in d:
            pir_enabled = bool(d["pir"])
        if "mqtt_enabled" in d:
            mqtt_enabled = bool(d["mqtt_enabled"])
        publish_status(force=True)
    except Exception as e:
        print("Msg err:", e)

def connect_mqtt():
    global client
    try:
        client.disconnect()
    except Exception:
        pass
    client = MQTTClient(f"esp32_1_thomas_{time.ticks_ms()}", BROKER, keepalive=60)
    client.set_callback(on_msg)
    client.connect()
    client.subscribe(TOPIC_CMD1)

try:
    connect_mqtt()
    print("MQTT ESP1 CONNECTE !", PREFIX)
except Exception as e:
    print("ERR MQTT BROKER:", e)
    time.sleep(2)

publish_status(force=True)

last_send = 0
last_dht = 0
last_deb = 0
last_reconnect = 0
last_gc = 0
mqtt_ok = True
prev_mqtt, prev_pir = rest_mqtt, rest_pir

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
    elif mqtt_enabled:
        if mqtt_ok:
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
                print("MQTT ESP1 reconnecte !")
                publish_status(force=True)
            except Exception as e:
                print("Echec reconnexion MQTT:", e)

    if time.ticks_diff(now, last_deb) >= 150:
        cm, cp = btn_mqtt.value(), btn_pir.value()
        if cm != rest_mqtt and prev_mqtt == rest_mqtt:
            last_deb = now
            mqtt_enabled = not mqtt_enabled
            print("MQTT:", "ON" if mqtt_enabled else "OFF")
            if mqtt_ok:
                publish_status(force=True)
        if cp != rest_pir and prev_pir == rest_pir:
            last_deb = now
            pir_enabled = not pir_enabled
            print("Capteur PIR:", "ON" if pir_enabled else "OFF")
            if mqtt_ok:
                publish_status()
        prev_mqtt, prev_pir = cm, cp

    motion = bool(pir_enabled and pir.value() == 1)
    if motion != last_motion:
        last_motion = motion
        if mqtt_enabled and mqtt_ok:
            try:
                client.publish(TOPIC_SENSORS, json.dumps({"temp": last_temp, "hum": last_hum, "motion": motion}))
            except Exception:
                mqtt_ok = False

    if time.ticks_diff(now, last_dht) >= 3000:
        last_dht = now
        try:
            sensor_dht.measure()
            last_temp = sensor_dht.temperature()
            last_hum = sensor_dht.humidity()
            dht_ok = True
            print(f"T:{last_temp}C H:{last_hum}% PIR:{motion}")
        except Exception:
            dht_ok = False

    if time.ticks_diff(now, last_send) >= 2000:
        last_send = now
        if mqtt_enabled and mqtt_ok:
            publish_status()
            try:
                client.publish(TOPIC_SENSORS, json.dumps({"temp": last_temp, "hum": last_hum, "motion": motion}))
            except Exception:
                mqtt_ok = False

    time.sleep_ms(10)