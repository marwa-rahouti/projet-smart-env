# Projet IoT : Smart Environment (Sujet 1)

J'ai réalisé ce projet pour le module Cloud Computing et Internet des Objets (S5, Informatique Appliquée).
Il surveille la température, l'humidité et le CO2 de 3 salles (`salle_a1`, `labo_b2`, `bureau_c3`) avec des capteurs simulés. Chaque salle a une ventilation et une climatisation, pilotées par la plateforme. Tout tourne sur un seul ordinateur avec Docker Compose.

## Contenu du dossier

- `objets/` : le simulateur Python des salles, capteurs et actionneurs.
- `passerelle/` : la passerelle Edge en Python, qui écarte les mesures invalides, fait la moyenne de 3 mesures et relaie les commandes.
- `mosquitto/` : la configuration du broker MQTT, sans accès anonyme.
- `mysql/` : le script `init.sql`, qui crée la base `smart_env` et les tables `etat_salle`, `mesures`, `alertes` et `commandes`.
- `node-red/` : le Dockerfile, `settings.js` et `flows.json` (flux et Dashboard 2.0).
- `.env` et `.env.example` : les mots de passe et les variables, gardés hors du code.
- `docker-compose.yml` : la définition des 6 services.
- `Architecture.png` : le schéma d'architecture.
- `Rapport_IoT_RAHOUTI_Marwa.pdf` : rapport technique du projet.

## 1. Prérequis

- Docker et Docker Compose (sous Windows, lancez Docker Desktop).
- Les ports `1880` (Node-RED et Dashboard), `1883` (MQTT) et `8081` (phpMyAdmin) doivent être libres.

## 2. Installation

Ouvrez PowerShell et allez dans le dossier du projet :

```powershell
cd projet-smart-env
```

Le fichier `.env` doit se trouver à la racine. S'il manque, copiez le modèle puis remplissez les identifiants :

```powershell
Copy-Item .env.example .env
```

## 3. Lancement

Une seule commande construit et démarre les 6 services :

```powershell
docker compose up -d --build
```

Vérifiez que tous les conteneurs affichent `Up` :

```powershell
docker ps
```

Les interfaces sont ensuite accessibles ici, avec les identifiants du `.env` :

- Dashboard : http://localhost:1880/dashboard
- Éditeur Node-RED : http://localhost:1880
- phpMyAdmin : http://localhost:8081

Pour arrêter le projet sans perdre les données :

```powershell
docker compose down
```

## 4. Tests

Les commandes sont écrites pour Windows PowerShell 5.1. Remplacez `<MQTT_PASSWORD>` par le mot de passe du fichier `.env`.

### Test 1 : Sécurité MQTT

On publie un message sans mot de passe, puis avec les identifiants.

```powershell
docker exec iot_broker mosquitto_pub -t "test/salle" -m "test"
docker exec iot_broker mosquitto_pub -u mqtt_app -P <MQTT_PASSWORD> -t "test/salle" -m "Bonjour"
```

La première commande doit afficher `Connection Refused: not authorised`. La seconde passe sans erreur.

### Test 2 : Messages invalides

On envoie un texte qui n'est pas du JSON, puis une température de 999 °C.

```powershell
docker exec iot_broker mosquitto_pub -u mqtt_app -P <MQTT_PASSWORD> -t "smartenv/raw/salle_a1/telemetry" -m "message_corrompu"
docker exec iot_broker mosquitto_pub -u mqtt_app -P <MQTT_PASSWORD> -t "smartenv/raw/salle_a1/telemetry" -m '{\"id_objet\":\"capteur_salle_a1\",\"valeurs\":{\"temperature\":999,\"humidite\":50,\"co2\":500}}'
docker logs --tail 15 iot_passerelle
docker ps
```

La passerelle doit les rejeter (`[FILTRE] Message non-JSON ignore`, puis `[FILTRE] Valeur aberrante rejetee`) et les 6 conteneurs doivent continuer à tourner.

### Test 3 : Conservation des données

Notez le dernier `id` de la table `alertes` dans phpMyAdmin, puis arrêtez et relancez le projet :

```powershell
docker compose down
docker compose up -d
```

L'alerte notée doit toujours être là. N'ajoutez pas `-v` à `docker compose down`, car cela supprime les données.

### Test 4 : Démonstration

Ouvrez le Dashboard, connectez-vous et vérifiez que le mode automatique est activé. Cliquez sur **Simuler degradation (Salle A1)**.

La température dépasse 30 °C et le CO2 1200 ppm. Une alerte apparaît dans **Dernieres alertes**, la ventilation et la climatisation s'allument, puis s'éteignent quand la salle revient à la normale.