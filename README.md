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

#Auto-évaluation

| Critère | Points | Statut |
| :--- | :---: | :--- |
| ESP32 capteurs (DHT11, PIR, boutons MQTT & PIR) | 3/3 | Tout fonctionne, boutons gérés sans bloquer la boucle |
| ESP32 actionneurs (buzzer, RGB, bouton stop, écran) | 2,5/3 | Tout est sur la même carte (1 seul ESP32 au lieu de 2) et LCD 1602 à la place d'un OLED |
| Changer la tonalité du buzzer | 1/1 | OK via le curseur (400–2500 Hz) |
| Graphique temps réel température & humidité | 1/1 | OK (Chart.js, rafraîchi toutes les 2 s) |
| Histogramme détections (9h–18h / 18h–9h) | 1/1 | OK |
| Persistance des alertes sur Firebase | - | OK, enregistrées uniquement quand la page est ouverte |
| Température moyenne | 1/1 | OK (calculée sur la session + min/max et niveau d'humidité) |
| Personnalisation du dashboard (drag & drop + affichage) | 1/1 | OK (SortableJS + cases à cocher, sauvegardé en localStorage) |
| Disponibilité des composants + désactivation auto | 3/3 | OK, les contrôles se grisent si PIR ou buzzer sont inactifs |
| Scénario surveillance / alarme / arrêt | 3/3 | OK (buzzer + RGB clignotante, arrêt depuis le web ou SW3) |
| Communication MQTT | 1/1 | OK via `broker.emqx.io` |
| Broker, BDD et UI web en ligne | 2/2 | OK (emqx, Firebase RTDB, Firebase Hosting) |

*Pistes d'amélioration :*
- Séparer physiquement le montage sur 2 ESP32 distincts.
- Ajouter de l'authentification (Firebase Auth + broker MQTT privé) pour éviter que n'importe qui puisse envoyer des commandes via l'URL publique.