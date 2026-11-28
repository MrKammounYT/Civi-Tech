# 🏗️ Civi-Tech — Safety-First AI

> **Plateforme Intelligente de Gestion et de Prévention des Risques sur Chantiers de Construction**  
> *Conçu pour le Hackathon ISET Sfax 2026*

---

## 📋 Présentation du Projet

**Civi-Tech (Safety-First AI)** est une solution intégrée combinant **Intelligence Artificielle**, **Vision par Ordinateur**, et **IoT/Biométrie** pour surveiller, prédire et prévenir les accidents sur les chantiers de construction en temps réel.

### Modules Principaux :
1. **📊 Tableau de Bord Streamlit (`safety-first-ai/`)** :
   - Interface intuitive pour la gestion multi-chantiers, le suivi des ouvriers, le contrôle des zones et la planification des travaux.
   - Intégration de métriques de sécurité dynamiques, de jauges de risque global et de visualisations interactives (Plotly).
2. **🧠 Prédiction des Risques IA (`models/`, `safety-first-ai/core/ai_predictor.py`)** :
   - Modèle **XGBoost** entraîné sur les données d'inspection (`competition_safety.csv`) catégorisant le risque en 4 niveaux : `Faible`, `Moyen`, `Élevé`, `Critique`.
   - Explicabilité des décisions via **SHAP (SHapley Additive exPlanations)**.
3. **👁️ Surveillance Caméra & Vision par Ordinateur (`camera_detection.py`)** :
   - Détection en temps réel des EPI (casque, gilet) et détection des chutes via **YOLOv8 & YOLOv8-Pose**.
   - Définition interactive de polygones de zones de danger (ex: périmètre grue) avec alertes visuelles et captures instantanées.
4. **⌚ Simulateur Biométrique de Smartwatches (`smartwatch_simulator.py`)** :
   - Simulation en temps réel des constantes vitales des ouvriers (fréquence cardiaque, SpO₂, température, respiration, chutes).
   - Export continu vers `data/live_data.json` ou diffusion WebSocket / stdout.

---

## 📁 Structure du Projet

```text
Civi-Tech/
├── data/                                 # Données brutes et flux temps réel
│   ├── competition_safety.csv            # Jeu de données d'inspection pour entraînement ML
│   ├── live_data.json                    # Données biométriques en direct (smartwatches)
│   ├── camera_alerts.json                # Alertes caméra en direct
│   ├── latest_frame.jpg                  # Dernière image annotée du flux vidéo
│   └── screenshots/                      # Captures d'écran des violations critiques
│
├── docs/                                 # Spécifications et documentation
│   ├── Platform_WorkFlow.txt             # Spécification détaillée des flux utilisateurs
│   ├── prompt.md                         # Cahier des charges et règles de conception
│   ├── pm.png                            # Schéma d'architecture & workflow
│   └── diagrams/                         # Diagrammes UML PlantUML
│       └── class_diagram.puml
│
├── models/                               # Poids et modèles pré-entraînés
│   ├── xgboost_model.pkl                 # Modèle XGBoost entraîné (classification des risques)
│   ├── yolov8n.pt                        # Modèle YOLOv8 Nano (détection personnes & EPI)
│   └── yolov8n-pose.pt                   # Modèle YOLOv8 Pose (détection de chutes)
│
├── notebooks/                            # Carnets de recherche et analyse exploratoire
│   └── safety_first_ai.ipynb             # Entraînement ML, évaluation, matrices de confusion & SHAP
│
├── outputs/                              # Sorties et graphiques générés
│   ├── predictions.csv                   # Prédictions sur le jeu de données d'inspection
│   ├── alert_distribution.png            # Distribution des alertes
│   ├── class_distribution.png            # Distribution des classes cibles
│   ├── confusion_matrices.png            # Matrices de confusion (RF vs XGBoost)
│   ├── correlation_heatmap.png           # Carte de corrélation des caractéristiques
│   ├── engineered_features_correlation.png
│   ├── feature_distributions.png         # Distribution des variables
│   └── shap_summary.png                  # Résumé d'importance des variables SHAP
│
├── safety-first-ai/                      # Application Web Streamlit
│   ├── app.py                            # Point d'entrée de navigation multi-pages
│   ├── .streamlit/config.toml            # Configuration du thème Streamlit
│   ├── assets/                           # Ressources statiques (images SHAP, screenshots)
│   ├── components/                       # Composants UI modulaires
│   │   ├── cards.py                      # Cartes HTML (chantiers, métriques, smartwatches)
│   │   ├── charts.py                     # Graphiques Plotly (jauges, distribution, heatmaps)
│   │   ├── nav.py                        # Barre de navigation supérieure
│   │   └── style.py                      # Injection CSS & charte graphique
│   ├── core/                             # Logique métier & moteurs d'analyse
│   │   ├── ai_predictor.py               # Inférence XGBoost + explications SHAP
│   │   ├── auth.py                       # Hachage et vérification des mots de passe
│   │   ├── camera_detection.py           # Module de détection vidéo intégré
│   │   ├── run_analysis.py               # Traitement par lot des fichiers CSV
│   │   └── smartwatch_simulator.py       # Générateur biométrique interne
│   ├── data/                             # Base de données locale & CSV chantiers
│   │   ├── safety_first.db               # Base SQLite locale
│   │   └── chantier_*_input.csv          # Données spécifiques aux chantiers
│   ├── database/                         # Gestion de la persistance
│   │   ├── db.py                         # Requêtes SQLite & gestion des connexions
│   │   ├── schema.sql                    # Schéma relationnel SQLite
│   │   └── seed.py                       # Script de peuplement des données démo
│   ├── models/                           # Modèles synchronisés pour l'application
│   └── pages/                            # Vues de l'application
│       ├── login.py                      # Écran d'authentification
│       ├── dashboard.py                  # Vue d'ensemble globale & cartes chantiers
│       ├── chantier_overview.py          # Tableau de bord dédié d'un chantier
│       ├── chantier_workers.py           # Suivi des ouvriers & smartwatches en direct
│       ├── chantier_zones.py             # Surveillance vidéo & gestion des zones
│       └── chantier_travaux.py           # Planification & suivi des travaux
│
├── camera_detection.py                   # Script autonome de détection vidéo (YOLOv8)
├── smartwatch_simulator.py               # Script autonome de simulation biométrique IoT
├── requirements.txt                      # Dépendances Python du projet
├── run.bat                               # Lanceur automatisé Windows (tout-en-un)
└── .gitignore                            # Fichiers et dossiers exclus du suivi Git
```

---

## 🚀 Démarrage Rapide

### 1. Prérequis
- **Python 3.10 à 3.12** recommandé (ou 3.13+)
- Webcam (optionnelle, mode simulation disponible automatiquement)

### 2. Installation des dépendances
Il est recommandé d'utiliser un environnement virtuel :

```powershell
# Création de l'environnement virtuel (à la racine)
python -m venv venv

# Activation sous Windows PowerShell
.\venv\Scripts\Activate.ps1
# ou sous Command Prompt :
# venv\Scripts\activate.bat

# Installation des dépendances
pip install -r requirements.txt
```

### 3. Lancement en un clic (Windows)
Double-cliquez simplement sur **`run.bat`** à la racine, ou exécutez dans le terminal :

```cmd
run.bat
```

Ce script effectue automatiquement les actions suivantes :
1. Détection et activation du `venv` (ou utilisation du Python système).
2. Vérification et synchronisation des dossiers requis et modèles.
3. Démarrage du simulateur biométrique en tâche de fond.
4. Initialisation de la base SQLite avec les données de démonstration (`seed.py`).
5. Lancement du tableau de bord Streamlit à l'adresse **http://localhost:8501**.

---

## 🔑 Identifiants de Démonstration

| Rôle | Email | Mot de passe |
| :--- | :--- | :--- |
| **Administrateur** | `admin@safety.tn` | `demo1234` |

---

## 🛠️ Exécution Manuelle des Composants

Si vous préférez exécuter les composants séparément dans différents terminaux :

### 1. Initialiser la Base de Données
```bash
python safety-first-ai/database/seed.py
```

### 2. Lancer le Simulateur Smartwatch
```bash
# Mode fichier (écrit dans data/live_data.json chaque seconde)
python smartwatch_simulator.py --mode file

# Mode console (affiche le flux JSON)
python smartwatch_simulator.py --mode stdout

# Mode WebSocket (serveur sur ws://localhost:8765)
python smartwatch_simulator.py --mode websocket
```

### 3. Lancer la Détection Caméra YOLOv8
```bash
python camera_detection.py
```
*Raccourcis clavier dans la fenêtre caméra :*
- `q` : Quitter
- `c` : Basculer l'affichage du polygone de zone
- `z` : Redéfinir la zone de danger (clics souris pour tracer les points)
- `r` : Réinitialiser la zone par défaut

### 4. Lancer le Tableau de Bord Streamlit
```bash
cd safety-first-ai
streamlit run app.py
```

---

## 📈 Modèle de Machine Learning & Explicabilité

Le carnet Jupyter **`notebooks/safety_first_ai.ipynb`** détaille l'ensemble du cycle de vie du modèle :
1. Prétraitement numérique et textuel (NLP sur les rapports d'inspection).
2. Ingénierie des caractéristiques (détection de mots-clés d'alerte, combinaisons vent/température).
3. Entraînement et comparaison entre **Random Forest** et **XGBoost** avec validation croisée stratifiée à 5 plis.
4. Évaluation complète : F1-Score, AUC-ROC multiclasse, matrices de confusion.
5. Analyse d'explicabilité globale et locale via **SHAP**.
6. Export automatique des prédictions formatées dans `outputs/predictions.csv`.

---

## 👥 Équipe de Développement

Projet développé dans le cadre du **Hackathon ISET Sfax 2026**.  
*Pour toute assistance ou contribution, veuillez consulter la documentation dans le dossier `docs/`.*
