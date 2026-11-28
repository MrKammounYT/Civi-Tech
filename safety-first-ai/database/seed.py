"""
Run once to populate demo data for the hackathon presentation.
Usage: python database/seed.py
"""
import sys
import os
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import init_db, get_connection
from core.auth import hash_password

random.seed(42)


def seed():
    conn = get_connection()
    #  Drop existing tables to apply updated schema constraints 
    for tbl in ["predictions", "camera_alerts", "smartwatch_data", "alerts",
                "travaux_workers", "travaux", "workers", "zones", "chantiers", "users"]:
        try:
            conn.execute(f"DROP TABLE IF EXISTS {tbl}")
        except Exception:
            pass
    conn.commit()
    conn.close()

    init_db()
    conn = get_connection()

    #  Users 
    conn.execute(
        "INSERT INTO users (nom, email, mot_de_passe, role) VALUES (?, ?, ?, ?)",
        ("Admin Demo", "admin@safety.tn", hash_password("demo1234"), "Admin"),
    )
    conn.commit()
    user_id = conn.execute(
        "SELECT id FROM users WHERE email='admin@safety.tn'"
    ).fetchone()[0]

    #  Chantiers 
    chantiers_data = [
        (user_id, "Chantier Sfax Nord",  "Sfax, Zone Industrielle", "Grutage",    "2026-01-10", "2027-04-10", "Actif",    "Élevé"),
        (user_id, "Chantier Tunis Est",  "Tunis, Ariana",           "Excavation", "2025-11-01", "2027-01-01", "Actif",    "Critique"),
        (user_id, "Chantier Sousse A",   "Sousse, Centre Ville",    "Coffrage",   "2025-06-15", "2026-08-15", "Suspendu", "Moyen"),
    ]
    conn.executemany(
        """INSERT INTO chantiers
           (user_id, nom, localisation, type_travaux, date_debut, date_fin, statut, score_risque_global)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        chantiers_data,
    )
    conn.commit()
    ch1, ch2, ch3 = [r[0] for r in conn.execute("SELECT id FROM chantiers ORDER BY id")]

    #  Zones 
    zones_data = [
        (ch1, "Zone Grutage",     "Grutage",     "Élevé",    8),
        (ch1, "Zone Excavation",  "Excavation",  "Moyen",   10),
        (ch1, "Zone Sécurité",    "Sécurité",    "Faible",  15),
        (ch2, "Zone A Hauteur",   "Hauteur",     "Critique",  5),
        (ch2, "Zone B Accès",     "Circulation", "Élevé",   12),
        (ch3, "Zone Coffrage",    "Coffrage",    "Moyen",    8),
        (ch3, "Zone Repos",       "Repos",       "Faible",  20),
    ]
    conn.executemany(
        "INSERT INTO zones (chantier_id, nom, type, niveau_danger, capacite_max) VALUES (?, ?, ?, ?, ?)",
        zones_data,
    )
    conn.commit()
    zone_map = {r[1]: r[0] for r in conn.execute("SELECT id, nom FROM zones")}

    #  Workers 
    workers_data = [
        (ch1, zone_map["Zone Grutage"],    "W-001", "Ben Ali",   "Ahmed",   "Grutier",           "Conforme"),
        (ch1, zone_map["Zone Grutage"],    "W-002", "Trabelsi",  "Sami",    "Chef d'équipe",     "Conforme"),
        (ch1, zone_map["Zone Excavation"], "W-003", "Gharbi",    "Youssef", "Excavateur",        "NonConforme"),
        (ch1, zone_map["Zone Excavation"], "W-004", "Bouzid",    "Mehdi",   "Manœuvre",          "Conforme"),
        (ch1, zone_map["Zone Sécurité"],   "W-005", "Jendoubi",  "Karim",   "Agent sécurité",    "Conforme"),
        (ch1, zone_map["Zone Sécurité"],   "W-006", "Hamdi",     "Rami",    "Technicien",        "Conforme"),
        (ch2, zone_map["Zone A Hauteur"],  "W-007", "Saidi",     "Bilel",   "Coffreur",          "Conforme"),
        (ch2, zone_map["Zone A Hauteur"],  "W-008", "Ferchichi", "Nizar",   "Ferrailleur",       "NonConforme"),
        (ch2, zone_map["Zone B Accès"],    "W-009", "Mabrouk",   "Tarek",   "Conducteur engins", "Conforme"),
        (ch2, zone_map["Zone B Accès"],    "W-010", "Chaabane",  "Walid",   "Manœuvre",          "Conforme"),
        (ch2, zone_map["Zone A Hauteur"],  "W-011", "Riahi",     "Slim",    "Chef d'équipe",     "Conforme"),
        (ch3, zone_map["Zone Coffrage"],   "W-012", "Ayari",     "Zied",    "Coffreur",          "Conforme"),
        (ch3, zone_map["Zone Coffrage"],   "W-013", "Guesmi",    "Hassen",  "Manœuvre",          "Conforme"),
        (ch3, zone_map["Zone Repos"],      "W-014", "Nasr",      "Fares",   "Agent sécurité",    "Conforme"),
    ]
    conn.executemany(
        """INSERT INTO workers
           (chantier_id, zone_id, badge, nom, prenom, poste, epi_status)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        workers_data,
    )
    conn.commit()
    worker_map = {r[1]: r[0] for r in conn.execute("SELECT id, badge FROM workers")}

    #  Travaux 
    travaux_data = [
        (ch1, "Levage poutrelles",      "Opération de levage des poutrelles du niveau 3",  "Génie civil", 4, "Élevé"),
        (ch1, "Contrôle EPI",           "Vérification des équipements de protection",      "Sécurité",    2, "Moyen"),
        (ch1, "Excavation fondations",  "Creusement des fondations nord",                  "Génie civil", 3, "Élevé"),
        (ch2, "Coffrage niveau 4",      "Mise en place du coffrage au niveau 4",           "Génie civil", 3, "Critique"),
        (ch2, "Ferraillage",            "Pose des armatures métalliques",                  "Génie civil", 2, "Élevé"),
        (ch2, "Inspection sécurité",    "Contrôle quotidien de sécurité",                  "Sécurité",    1, "Moyen"),
        (ch3, "Décoffrage",             "Opérations de décoffrage niveau 2",               "Génie civil", 4, "Moyen"),
        (ch3, "Nettoyage site",         "Nettoyage et rangement du matériel",              "Sécurité",    2, "Faible"),
    ]
    conn.executemany(
        """INSERT INTO travaux
           (chantier_id, nom, description, categorie, effectif, risk_level)
           VALUES (?, ?, ?, ?, ?, ?)""",
        travaux_data,
    )
    conn.commit()

    #  Alerts 
    alert_templates = [
        (ch1, "Smartwatch", "FC critique : 145 bpm — W-001 Ahmed Ben Ali",         "Critique", "Actif"),
        (ch1, "Caméra",     "Travailleur sans casque — Zone Grutage",              "Critique", "Actif"),
        (ch1, "Modèle IA",  "Vent > 45 km/h — Arrêt grue recommandé",             "Élevé",    "Actif"),
        (ch1, "Smartwatch", "SpO2 bas : 88% — W-003 Youssef Gharbi",               "Critique", "Actif"),
        (ch1, "Modèle IA",  "CO > 800 ppm — Ventilation requise",                  "Élevé",    "Actif"),
        (ch2, "Caméra",     "Zone grue franchie — Zone A Hauteur",                 "Critique", "Actif"),
        (ch2, "Smartwatch", "Chute détectée — W-008 Nizar Ferchichi",              "Critique", "Actif"),
        (ch2, "Modèle IA",  "EPI manquants (3) — Niveau 4",                        "Élevé",    "Actif"),
        (ch2, "Caméra",     "Surpopulation Zone A — 7 personnes (max 5)",          "Élevé",    "Résolu"),
        (ch2, "Smartwatch", "Température corporelle : 39.2°C — W-007",             "Critique", "Résolu"),
        (ch3, "Modèle IA",  "Conditions météo dégradées — Vent 38 km/h",           "Moyen",    "Résolu"),
        (ch3, "Caméra",     "Travailleur sans gilet — Zone Coffrage",              "Élevé",    "Résolu"),
        (ch3, "Smartwatch", "FC élevée : 125 bpm — W-012 Zied Ayari",              "Moyen",    "Résolu"),
    ]
    for i, (cid, src, desc, risk, statut) in enumerate(alert_templates):
        ts = (datetime.now() - timedelta(minutes=i * 12)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """INSERT INTO alerts
               (chantier_id, source, description, risk_level, statut, timestamp)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (cid, src, desc, risk, statut, ts),
        )
    conn.commit()

    #  Smartwatch history (20 readings per worker) 
    for badge, wid in worker_map.items():
        for i in range(20):
            ts = (datetime.now() - timedelta(minutes=i * 3)).strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """INSERT INTO smartwatch_data
                   (worker_id, heart_rate, oxygen_level, body_temperature,
                    breathing_rate, mouvement, fall_detected, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (wid,
                 random.randint(65, 130),
                 random.randint(88, 100),
                 round(random.uniform(36.0, 39.5), 1),
                 random.randint(12, 28),
                 random.choice(["Active", "Slow", "Stopped"]),
                 0,
                 ts),
            )
    conn.commit()

    #  Camera alerts 
    cam_data = [
        (zone_map["Zone Grutage"],   "SANS_CASQUE",   "Critique", None),
        (zone_map["Zone Grutage"],   "ZONE_CRANE",    "Critique", None),
        (zone_map["Zone A Hauteur"], "SURPOPULATION", "Élevé",    None),
        (zone_map["Zone Excavation"],"SANS_GILET",    "Élevé",    None),
        (zone_map["Zone Coffrage"],  "SANS_CASQUE",   "Critique", None),
    ]
    conn.executemany(
        """INSERT INTO camera_alerts
           (zone_id, violation_type, risk_level, screenshot_path)
           VALUES (?, ?, ?, ?)""",
        cam_data,
    )
    conn.commit()

    #  Predictions 
    pred_data = [
        (ch1, "Grutage",    6, 39, 68, 920, 2, "Critique", 0.94),
        (ch1, "Grutage",    4, 35, 42, 700, 1, "Élevé",    0.87),
        (ch1, "Excavation", 3, 28, 25, 500, 0, "Moyen",    0.82),
        (ch2, "Coffrage",   5, 41, 30, 600, 3, "Critique", 0.91),
        (ch2, "Ferraillage",2, 32, 18, 420, 0, "Moyen",    0.79),
        (ch3, "Coffrage",   4, 26, 20, 380, 0, "Faible",   0.93),
    ]
    conn.executemany(
        """INSERT INTO predictions
           (chantier_id, type_travaux, effectif, temperature, vent, co2,
            epi_manquants, score_risque_predicted, confidence)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        pred_data,
    )
    conn.commit()
    conn.close()
    print("Seed completed  login: admin@safety.tn / demo1234")


if __name__ == "__main__":
    seed()
