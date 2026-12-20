CREATE TABLE IF NOT EXISTS etat_salle (
    id_salle VARCHAR(50) PRIMARY KEY,
    nom_salle VARCHAR(100) NOT NULL,
    caracteristiques VARCHAR(255),
    temperature FLOAT DEFAULT 22.0,
    humidite FLOAT DEFAULT 45.0,
    co2 FLOAT DEFAULT 450.0,
    statut VARCHAR(20) DEFAULT 'normal',
    etat_ventilation VARCHAR(10) DEFAULT 'OFF',
    etat_clim VARCHAR(10) DEFAULT 'OFF',
    date_maj TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mesures (
    id INT AUTO_INCREMENT PRIMARY KEY,
    id_salle VARCHAR(50) NOT NULL,
    temperature FLOAT NOT NULL,
    humidite FLOAT NOT NULL,
    co2 FLOAT NOT NULL,
    date_mesure TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alertes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    id_salle VARCHAR(50) NOT NULL,
    niveau VARCHAR(20) NOT NULL,
    indicateur VARCHAR(30) NOT NULL,
    valeur FLOAT NOT NULL,
    message VARCHAR(255) NOT NULL,
    date_alerte TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS commandes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    id_salle VARCHAR(50) NOT NULL,
    id_equipement VARCHAR(50) NOT NULL,
    commande VARCHAR(20) NOT NULL,
    source VARCHAR(20) DEFAULT 'auto',
    raison VARCHAR(255),
    date_commande TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT IGNORE INTO etat_salle (id_salle, nom_salle, caracteristiques) VALUES
('salle_a1', 'Salle de cours A1', 'Forte occupation (40 etudiants), exposition Sud'),
('labo_b2', 'Laboratoire B2', 'Equipements informatiques, degagement de chaleur'),
('bureau_c3', 'Bureau C3', 'Faible occupation (3 personnes), exposition Nord');