CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    mot_de_passe TEXT NOT NULL,
    role TEXT CHECK(role IN ('Admin','Chef','Inspecteur')) DEFAULT 'Chef',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chantiers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    nom TEXT NOT NULL,
    localisation TEXT,
    type_travaux TEXT,
    date_debut DATE,
    date_fin DATE,
    statut TEXT CHECK(statut IN ('Actif','Suspendu','Termine','Terminé')) DEFAULT 'Actif',
    score_risque_global TEXT CHECK(score_risque_global IN ('Faible','Moyen','Élevé','Elev','lev','Critique')) DEFAULT 'Faible'
);

CREATE TABLE IF NOT EXISTS zones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    nom TEXT NOT NULL,
    type TEXT,
    niveau_danger TEXT CHECK(niveau_danger IN ('Faible','Moyen','Élevé','Elev','lev','Critique')) DEFAULT 'Faible',
    capacite_max INTEGER DEFAULT 10
);

CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    zone_id INTEGER REFERENCES zones(id),
    badge TEXT UNIQUE NOT NULL,
    nom TEXT NOT NULL,
    prenom TEXT NOT NULL,
    poste TEXT,
    epi_status TEXT CHECK(epi_status IN ('Conforme','NonConforme')) DEFAULT 'Conforme'
);

CREATE TABLE IF NOT EXISTS travaux (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    nom TEXT NOT NULL,
    description TEXT,
    categorie TEXT,
    effectif INTEGER DEFAULT 1,
    statut TEXT CHECK(statut IN ('EnCours','Terminee','Terminée','Suspendue')) DEFAULT 'EnCours',
    risk_level TEXT CHECK(risk_level IN ('Faible','Moyen','Élevé','Elev','lev','Critique')) DEFAULT 'Faible'
);

CREATE TABLE IF NOT EXISTS travaux_workers (
    travail_id INTEGER REFERENCES travaux(id),
    worker_id INTEGER REFERENCES workers(id),
    PRIMARY KEY (travail_id, worker_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    source TEXT CHECK(source IN ('Smartwatch','Caméra','Camra','Modèle IA','ModleIA')),
    description TEXT,
    risk_level TEXT CHECK(risk_level IN ('Faible','Moyen','Élevé','Elev','lev','Critique')),
    statut TEXT CHECK(statut IN ('Actif','Résolu','Rsolu')) DEFAULT 'Actif',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS smartwatch_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER REFERENCES workers(id),
    heart_rate INTEGER,
    oxygen_level INTEGER,
    body_temperature REAL,
    breathing_rate INTEGER,
    mouvement TEXT CHECK(mouvement IN ('Active','Slow','Stopped')),
    fall_detected INTEGER DEFAULT 0,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS camera_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER REFERENCES zones(id),
    violation_type TEXT CHECK(violation_type IN ('SANS_CASQUE','SANS_GILET','ZONE_CRANE','SURPOPULATION')),
    risk_level TEXT CHECK(risk_level IN ('Faible','Moyen','Élevé','Elev','lev','Critique')),
    screenshot_path TEXT,
    statut TEXT CHECK(statut IN ('Actif','Résolu','Rsolu')) DEFAULT 'Actif',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    type_travaux TEXT,
    effectif INTEGER,
    temperature REAL,
    vent REAL,
    co2 REAL,
    epi_manquants INTEGER,
    score_risque_predicted TEXT CHECK(score_risque_predicted IN ('Faible','Moyen','Élevé','Elev','lev','Critique')),
    confidence REAL,
    shap_explanation TEXT,
    validation_terrain TEXT CHECK(validation_terrain IN ('Conforme','NonConforme','EnAttente')) DEFAULT 'EnAttente',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
