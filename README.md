# Projet IoT Maison

Application domotique basée sur **deux ESP32** (kit Keyestudio FKS0001), MQTT (`broker.emqx.io`), Firebase et un dashboard web.

*Site en ligne :* https://maison-iot-b2611.web.app

## Matériel et câblage

Les capteurs et les actionneurs sont répartis sur **deux cartes ESP32 distinctes**, communicant via MQTT sous le préfixe `thomas_iot` (`esp1` / `esp2`) pour éviter les conflits sur le broker public.

### ESP32 #1 (`COM8`) — Capteurs
- **DHT11 (température/humidité)** : IO17 (TX2)
- **PIR (mouvement)** : IO14
- **Bouton SW1 (ON/OFF MQTT)** : IO16 (RX2)
- **Bouton SW2 (ON/OFF PIR)** : IO27

### ESP32 #2 (`COM7`) — Actionneurs
- **Buzzer** : IO25
- **Bouton SW3 (stop alerte)** : IO26
- **LED RGB** : R sur IO18, G sur IO13, B sur IO19
- **LED WS2812** : IO23
- **Écran LCD 1602 I2C** : SCL sur IO33, SDA sur IO32 (adresse `0x27`) — utilisé à la place d'un écran OLED

## Structure du projet

- `esp1_capteurs/main.py` : code MicroPython de l'ESP32 #1 (`COM8`)
- `esp2_actionneurs/main.py` : code MicroPython de l'ESP32 #2 (`COM7`)
- `dashboard/index.html` : interface web (hébergée sur Firebase Hosting)

## Lancer le projet

1. Flasher et redémarrer l'ESP32 #1 (`COM8` — Capteurs) :
   ```bash
   mpremote connect COM8 fs cp esp1_capteurs/main.py :main.py
   mpremote connect COM8 reset