import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

def _get_db_path():
    env_path = os.getenv("DB_PATH")
    if env_path:
        return env_path
    target = BASE_DIR / "data" / "safety_first.db"
    return str(target)

DB_PATH = _get_db_path()


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _rows(cursor):
    return [dict(row) for row in cursor.fetchall()]


def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    schema = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.executescript(schema)


#  Users 

def get_user_by_email(email):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None


def create_user(nom, email, password_hash, role="Chef"):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (nom, email, mot_de_passe, role) VALUES (?, ?, ?, ?)",
            (nom, email, password_hash, role),
        )


#  Chantiers 

def get_chantiers(user_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            "SELECT * FROM chantiers WHERE user_id = ? ORDER BY id", (user_id,)
        ))


def get_chantier(chantier_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM chantiers WHERE id = ?", (chantier_id,)
        ).fetchone()
        return dict(row) if row else None


def create_chantier(user_id, nom, localisation, type_travaux, date_debut, date_fin):
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO chantiers
               (user_id, nom, localisation, type_travaux, date_debut, date_fin)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, nom, localisation, type_travaux, date_debut, date_fin),
        )
        return cursor.lastrowid


def update_chantier_risk(chantier_id, score):
    with get_connection() as conn:
        conn.execute(
            "UPDATE chantiers SET score_risque_global = ? WHERE id = ?",
            (score, chantier_id),
        )


#  Zones 

def get_zones(chantier_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            "SELECT * FROM zones WHERE chantier_id = ? ORDER BY id", (chantier_id,)
        ))


def create_zone(chantier_id, nom, type, niveau_danger, capacite_max):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO zones (chantier_id, nom, type, niveau_danger, capacite_max)
               VALUES (?, ?, ?, ?, ?)""",
            (chantier_id, nom, type, niveau_danger, capacite_max),
        )


#  Workers 

def get_workers(chantier_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            "SELECT * FROM workers WHERE chantier_id = ? ORDER BY id", (chantier_id,)
        ))


def get_worker(worker_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM workers WHERE id = ?", (worker_id,)
        ).fetchone()
        return dict(row) if row else None


def create_worker(chantier_id, zone_id, badge, nom, prenom, poste):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO workers (chantier_id, zone_id, badge, nom, prenom, poste)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (chantier_id, zone_id, badge, nom, prenom, poste),
        )


def update_worker_epi(worker_id, status):
    with get_connection() as conn:
        conn.execute(
            "UPDATE workers SET epi_status = ? WHERE id = ?", (status, worker_id)
        )


def get_latest_vitals(worker_id):
    with get_connection() as conn:
        row = conn.execute(
            """SELECT * FROM smartwatch_data
               WHERE worker_id = ? ORDER BY timestamp DESC LIMIT 1""",
            (worker_id,),
        ).fetchone()
        return dict(row) if row else None


#  Travaux 

def get_travaux(chantier_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            "SELECT * FROM travaux WHERE chantier_id = ? ORDER BY categorie, id",
            (chantier_id,),
        ))


def create_travail(chantier_id, nom, description, categorie, effectif, risk_level):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO travaux
               (chantier_id, nom, description, categorie, effectif, risk_level)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (chantier_id, nom, description, categorie, effectif, risk_level),
        )


def assign_worker_to_travail(travail_id, worker_id):
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO travaux_workers (travail_id, worker_id) VALUES (?, ?)",
            (travail_id, worker_id),
        )


def remove_worker_from_travail(travail_id, worker_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM travaux_workers WHERE travail_id = ? AND worker_id = ?",
            (travail_id, worker_id),
        )


def get_travail_workers(travail_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            """SELECT w.* FROM workers w
               JOIN travaux_workers tw ON tw.worker_id = w.id
               WHERE tw.travail_id = ?""",
            (travail_id,),
        ))


def update_travail(travail_id, effectif, risk_level):
    with get_connection() as conn:
        conn.execute(
            "UPDATE travaux SET effectif = ?, risk_level = ? WHERE id = ?",
            (effectif, risk_level, travail_id),
        )


#  Alerts 

def get_alerts(chantier_id, statut=None):
    with get_connection() as conn:
        if statut:
            return _rows(conn.execute(
                "SELECT * FROM alerts WHERE chantier_id = ? AND statut = ? ORDER BY timestamp DESC",
                (chantier_id, statut),
            ))
        return _rows(conn.execute(
            "SELECT * FROM alerts WHERE chantier_id = ? ORDER BY timestamp DESC",
            (chantier_id,),
        ))


def get_all_alerts(user_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            """SELECT a.* FROM alerts a
               JOIN chantiers c ON c.id = a.chantier_id
               WHERE c.user_id = ?
               ORDER BY
                 CASE a.risk_level
                   WHEN 'Critique' THEN 1
                   WHEN 'Élevé'  THEN 2
                   WHEN 'Moyen'    THEN 3
                   ELSE 4
                 END,
                 a.timestamp DESC""",
            (user_id,),
        ))


def create_alert(chantier_id, source, description, risk_level):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO alerts (chantier_id, source, description, risk_level)
               VALUES (?, ?, ?, ?)""",
            (chantier_id, source, description, risk_level),
        )


def resolve_alert(alert_id):
    with get_connection() as conn:
        conn.execute(
            "UPDATE alerts SET statut = 'Résolu' WHERE id = ?", (alert_id,)
        )


#  Smartwatch 

def insert_vitals(worker_id, heart_rate, oxygen_level, body_temperature,
                  breathing_rate, mouvement, fall_detected):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO smartwatch_data
               (worker_id, heart_rate, oxygen_level, body_temperature,
                breathing_rate, mouvement, fall_detected)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (worker_id, heart_rate, oxygen_level, body_temperature,
             breathing_rate, mouvement, fall_detected),
        )


def get_vitals_history(worker_id, limit=50):
    with get_connection() as conn:
        return _rows(conn.execute(
            """SELECT * FROM smartwatch_data
               WHERE worker_id = ? ORDER BY timestamp DESC LIMIT ?""",
            (worker_id, limit),
        ))


#  Camera alerts 

def get_camera_alerts(zone_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            "SELECT * FROM camera_alerts WHERE zone_id = ? ORDER BY timestamp DESC",
            (zone_id,),
        ))


def create_camera_alert(zone_id, violation_type, risk_level, screenshot_path):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO camera_alerts
               (zone_id, violation_type, risk_level, screenshot_path)
               VALUES (?, ?, ?, ?)""",
            (zone_id, violation_type, risk_level, screenshot_path),
        )


#  Predictions 

def get_predictions(chantier_id):
    with get_connection() as conn:
        return _rows(conn.execute(
            "SELECT * FROM predictions WHERE chantier_id = ? ORDER BY timestamp DESC",
            (chantier_id,),
        ))


def insert_prediction(chantier_id, type_travaux, effectif, temperature, vent,
                      co2, epi_manquants, score_predicted, confidence, shap_explanation):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO predictions
               (chantier_id, type_travaux, effectif, temperature, vent, co2,
                epi_manquants, score_risque_predicted, confidence, shap_explanation)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (chantier_id, type_travaux, effectif, temperature, vent, co2,
             epi_manquants, score_predicted, confidence, shap_explanation),
        )


def update_validation_terrain(prediction_id, validation):
    with get_connection() as conn:
        conn.execute(
            "UPDATE predictions SET validation_terrain = ? WHERE id = ?",
            (validation, prediction_id),
        )
