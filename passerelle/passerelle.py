
import json
import os
import time
from datetime import datetime, timezone
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "broker")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")

# On regroupe 3 mesures par salle avant d'envoyer la moyenne au Cloud
TAILLE_PAQUET = 3
tampon = {}


def horodatage_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def est_nombre(val):
    return type(val) in (int, float)


# Filtre les messages invalides et calcule la moyenne par paquets de 3
def traiter_mesure(client, id_salle, payload_bytes):
    # 1. Verifier que le message est bien du JSON valide
    try:
        data = json.loads(payload_bytes.decode("utf-8"))
    except Exception:
        print(f"[FILTRE] Message non-JSON ignore pour {id_salle}")
        return

    # 2. Verifier la presence des champs obligatoires
    if not isinstance(data, dict) or "valeurs" not in data or "id_objet" not in data:
        print(f"[FILTRE] Structure JSON incomplete ignoree pour {id_salle} : {data}")
        return

    valeurs = data["valeurs"]
    if not isinstance(valeurs, dict):
        print(f"[FILTRE] Champ 'valeurs' invalide pour {id_salle}")
        return

    t = valeurs.get("temperature")
    h = valeurs.get("humidite")
    c = valeurs.get("co2")

    # 3. Verifier les types et les bornes realistes
    if not (est_nombre(t) and est_nombre(h) and est_nombre(c)):
        print(f"[FILTRE] Valeurs non numeriques ignorees pour {id_salle} : {valeurs}")
        return

    if not (-10 <= t <= 60 and 0 <= h <= 100 and 300 <= c <= 5000):
        print(f"[FILTRE] Valeur aberrante rejetee pour {id_salle} : T={t}, H={h}, CO2={c}")
        return

    # 4. Agregation : on ajoute au tampon et on envoie la moyenne toutes les 3 mesures
    if id_salle not in tampon:
        tampon[id_salle] = []

    tampon[id_salle].append({"temperature": t, "humidite": h, "co2": c})

    if len(tampon[id_salle]) >= TAILLE_PAQUET:
        paquet = tampon[id_salle]
        moy_t = round(sum(m["temperature"] for m in paquet) / len(paquet), 2)
        moy_h = round(sum(m["humidite"] for m in paquet) / len(paquet), 2)
        moy_c = round(sum(m["co2"] for m in paquet) / len(paquet), 1)
        tampon[id_salle] = []

        msg_edge = {
            "id_objet": data["id_objet"],
            "id_salle": id_salle,
            "horodatage": horodatage_utc(),
            "nb_echantillons": len(paquet),
            "valeurs": {
                "temperature": moy_t,
                "humidite": moy_h,
                "co2": moy_c,
            },
        }
        client.publish(f"smartenv/edge/{id_salle}/telemetry", json.dumps(msg_edge), qos=1)
        print(f"[EDGE -> CLOUD] {id_salle} (moyenne de {len(paquet)}) : T={moy_t}C, H={moy_h}%, CO2={moy_c}ppm")


# Verifie et transmet les commandes de Node-RED vers le simulateur
def relayer_commande(client, id_salle, payload_bytes):
    try:
        data = json.loads(payload_bytes.decode("utf-8"))
        equipement = data.get("equipement")
        commande = data.get("commande")
        if equipement not in ("ventilation", "clim") or commande not in ("ON", "OFF"):
            print(f"[FILTRE] Commande Cloud invalide ignoree : {data}")
            return

        client.publish(f"smartenv/raw/{id_salle}/commande", json.dumps(data), qos=1)
        print(f"[CLOUD -> OBJET] Commande relayee vers {id_salle} : {equipement} -> {commande}")
    except Exception as e:
        print(f"[ERREUR] Impossible de relayer la commande : {e}")


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[MQTT] Passerelle connectee au broker (code={reason_code})")
    client.publish("smartenv/edge/passerelle/statut", "online", qos=1, retain=True)
    # Abonnements cote objets (raw) et cote plateforme (cloud)
    client.subscribe("smartenv/raw/+/telemetry", qos=1)
    client.subscribe("smartenv/raw/+/etat_actionneurs", qos=1)
    client.subscribe("smartenv/raw/simulateur/statut", qos=1)
    client.subscribe("smartenv/cloud/+/commande", qos=1)


# Redirige chaque message recu selon son topic
def on_message(client, userdata, msg):
    parts = msg.topic.split("/")
    try:
        if len(parts) == 4 and parts[1] == "raw" and parts[3] == "telemetry":
            traiter_mesure(client, parts[2], msg.payload)

        elif len(parts) == 4 and parts[1] == "raw" and parts[3] == "etat_actionneurs":
            id_salle = parts[2]
            client.publish(f"smartenv/edge/{id_salle}/etat_actionneurs", msg.payload, qos=1, retain=True)

        elif msg.topic == "smartenv/raw/simulateur/statut":
            client.publish("smartenv/edge/simulateur/statut", msg.payload, qos=1, retain=True)

        elif len(parts) == 4 and parts[1] == "cloud" and parts[3] == "commande":
            relayer_commande(client, parts[2], msg.payload)

    except Exception as e:
        print(f"[ERREUR] Incident traite sans arret sur {msg.topic} : {e}")


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="passerelle_edge")
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    # Testament MQTT si la passerelle coupe brutalement
    client.will_set("smartenv/edge/passerelle/statut", "offline", qos=1, retain=True)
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

    client.loop_forever()


if __name__ == "__main__":
    main()