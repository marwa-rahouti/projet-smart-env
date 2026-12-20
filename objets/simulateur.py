import json
import os
import random
import threading
import time
from datetime import datetime, timezone
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "broker")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")

lock = threading.Lock()

# Donnees initiales et comportement des 3 salles
salles = {
    "salle_a1": {
        "temperature": 23.0,
        "humidite": 48.0,
        "co2": 550.0,
        "derive_temp": 0.08,   # Exposition Sud
        "derive_co2": 12.0,    # Forte occupation (40 etudiants)
        "ventilation": "OFF",
        "clim": "OFF",
    },
    "labo_b2": {
        "temperature": 24.0,
        "humidite": 44.0,
        "co2": 500.0,
        "derive_temp": 0.14,   # PC / serveurs qui chauffent
        "derive_co2": 6.0,
        "ventilation": "OFF",
        "clim": "OFF",
    },
    "bureau_c3": {
        "temperature": 21.5,
        "humidite": 45.0,
        "co2": 450.0,
        "derive_temp": 0.02,   # Exposition Nord, stable
        "derive_co2": 3.0,
        "ventilation": "OFF",
        "clim": "OFF",
    },
}


def horodatage_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Envoie l'etat reel (ON/OFF) avec retain=True pour garder la derniere valeur
def publier_etat_actionneurs(client, id_salle):
    payload = {
        "id_objet": f"actionneurs_{id_salle}",
        "id_salle": id_salle,
        "horodatage": horodatage_utc(),
        "ventilation": salles[id_salle]["ventilation"],
        "clim": salles[id_salle]["clim"],

    }
    client.publish(
        f"smartenv/raw/{id_salle}/etat_actionneurs",
        json.dumps(payload),
        qos=1,
        retain=True,
    )


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[MQTT] Connecte au broker (code={reason_code})")
    client.publish("smartenv/raw/simulateur/statut", "online", qos=1, retain=True)
    # Ecouter les commandes venues de la passerelle et les demandes de degradation (demo)
    client.subscribe("smartenv/raw/+/commande", qos=1)
    client.subscribe("smartenv/sim/+/degrader", qos=1)
    for id_salle in salles:
        publier_etat_actionneurs(client, id_salle)


def on_message(client, userdata, msg):
    topic_parts = msg.topic.split("/")
    try:
        # Reception d'une commande pour la ventilation ou la clim
        if len(topic_parts) == 4 and topic_parts[1] == "raw" and topic_parts[3] == "commande":
            id_salle = topic_parts[2]
            if id_salle not in salles:
                print(f"[ERREUR] Salle inconnue dans la commande : {id_salle}")
                return

            data = json.loads(msg.payload.decode("utf-8"))
            equipement = data.get("equipement")  # "ventilation" ou "clim"
            commande = data.get("commande")      # "ON" ou "OFF"

            if equipement not in ("ventilation", "clim") or commande not in ("ON", "OFF"):
                print(f"[ERREUR] Commande invalide recue : {data}")
                return

            with lock:
                salles[id_salle][equipement] = commande
                publier_etat_actionneurs(client, id_salle)
            print(f"[ACTIONNEUR] {id_salle} -> {equipement} passe a {commande}")

        # Bouton de demo pour simuler une degradation
        elif len(topic_parts) == 4 and topic_parts[1] == "sim" and topic_parts[3] == "degrader":
            id_salle = topic_parts[2]
            if id_salle in salles:
                with lock:
                    salles[id_salle]["temperature"] = 32.5
                    salles[id_salle]["humidite"] = 68.0
                    salles[id_salle]["co2"] = 1450.0
                print(f"[DEMO] Degradation provoquee dans {id_salle} !")

    except Exception as e:
        print(f"[ERREUR] Message ignore (format invalide) : {e}")


# Simule l'evolution de la salle (refroidissement/ventilation si ON)
def mettre_a_jour_physique(salle):
    if salle["clim"] == "ON":
        salle["temperature"] = max(20.5, salle["temperature"] - 0.8)
    else:
        salle["temperature"] += salle["derive_temp"] + random.uniform(-0.05, 0.08)

    if salle["ventilation"] == "ON":
        salle["co2"] = max(420.0, salle["co2"] - 55.0)
        salle["humidite"] = max(40.0, salle["humidite"] - 1.2)
    else:
        salle["co2"] += salle["derive_co2"] + random.uniform(-3.0, 5.0)
        salle["humidite"] = min(85.0, max(30.0, salle["humidite"] + random.uniform(-0.4, 0.5)))

    salle["temperature"] = round(min(45.0, max(15.0, salle["temperature"])), 2)
    salle["humidite"] = round(salle["humidite"], 2)
    salle["co2"] = round(min(3000.0, max(400.0, salle["co2"])), 1)


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="simulateur_objets")
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    # Testament MQTT si le simulateur coupe brutalement
    client.will_set("smartenv/raw/simulateur/statut", "offline", qos=1, retain=True)
    client.on_connect = on_connect
    client.on_message = on_message

    # Attend que le broker soit pret au demarrage
    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
            break
        except Exception as e:
            print(f"[ATTENTE] Broker indisponible ({e}), nouvelle tentative dans 3s...")
            time.sleep(3)

    client.loop_start()

    # Boucle d'envoi des mesures toutes les 3 secondes
    while True:
        with lock:
            for id_salle, salle in salles.items():
                mettre_a_jour_physique(salle)
                message = {
                    "id_objet": f"capteur_{id_salle}",
                    "id_salle": id_salle,
                    "horodatage": horodatage_utc(),
                    "valeurs": {
                        "temperature": salle["temperature"],
                        "humidite": salle["humidite"],
                        "co2": salle["co2"],
                    },
                }
                client.publish(f"smartenv/raw/{id_salle}/telemetry", json.dumps(message), qos=1)
                print(f"[MESURE] {id_salle} -> T={salle['temperature']}C, H={salle['humidite']}%, CO2={salle['co2']}ppm")
        time.sleep(3)


if __name__ == "__main__":
    main()