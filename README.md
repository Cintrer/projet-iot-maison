# Projet IoT Maison

Application domotique basée sur un ESP32 (kit Keyestudio FKS0001), MQTT (`broker.emqx.io`), Firebase et un dashboard web.

*Site en ligne :* https://maison-iot-b2611.web.app

## Matériel et câblage

Tout est branché sur un seul ESP32 (au lieu de deux), mais les topics MQTT restent séparés en logique `esp1` / `esp2` sous le préfixe `thomas_iot` pour éviter les conflits sur le broker public.

-*DHT11 (température/humidité)* : IO17
-*PIR (mouvement)* : IO14
-*Bouton SW1 (ON/OFF MQTT)*: IO16
-*Bouton SW2 (ON/OFF PIR)*: IO27
-*Bouton SW3 (stop alerte)* : IO26
-*Buzzer actif* : IO25 (sur la broche `Buzzer`)
-*LED RGB* : R sur IO18, G sur IO13, B sur IO19
-*LED WS2812* : IO23
-*Écran LCD 1602 I2C*: SCL sur IO33, SDA sur IO32 (adresse `0x27`)

## Structure du projet

-`esp1_capteurs/main.py` : code MicroPython tournant sur l'ESP32
-`dashboard/index.html` : interface web (hébergée sur Firebase Hosting)

## Lancer le projet

1. Flasher `main.py` sur l'ESP32 :
   ```bash
   mpremote connect COM7 fs cp esp1_capteurs/main.py :main.py
   mpremote connect COM7 reset