# Prompt — Build Safety-First AI Streamlit App

## Context

You are building a **Safety-First AI** web dashboard for a construction site risk monitoring system, built for the ISET Sfax Hackathon 2026. The app is written entirely in **Python + Streamlit**. It predicts construction site risk scores using a trained XGBoost model, displays live smartwatch biometric data, YOLOv8 camera violation alerts, and lets users manage chantiers (construction sites), workers, zones, and tasks.

The app must feel like a **real professional dashboard** — not a default Streamlit prototype. Use custom CSS injection, Plotly charts, and HTML cards throughout.

---

## Absolute rules

- `random_state = 42` everywhere a random state is needed
- Every page must import from `database/db.py` — never query SQLite directly in a page file
- Never put business logic inside a page file — pages only call functions from `core/` and `components/`
- All risk levels use exactly these four values: `Faible`, `Moyen`, `Élevé`, `Critique`
- Risk color mapping is always: `Critique → #E24B4A`, `Élevé → #D85A30`, `Moyen → #EF9F27`, `Faible → #1D9E75`
- Use `st.session_state` to pass the selected chantier between pages
- Every `st.plotly_chart()` call must include `use_container_width=True`
- Every Plotly figure must have `plot_bgcolor="rgba(0,0,0,0)"` and `paper_bgcolor="rgba(0,0,0,0)"`
- `check_same_thread=False` on every SQLite connection
- No `st.write()` for UI elements — use `st.markdown()` with HTML instead

---

## Project file structure

Build exactly this structure — do not add or remove files:

```
safety-first-ai/
│
├── app.py                          # Entry point only — navigation wiring
│
├── pages/
│   ├── login.py                    # Login screen
│   ├── dashboard.py                # Global alerts + chantier cards grid
│   ├── chantier_overview.py        # Chantier detail — stats + risk charts
│   ├── chantier_workers.py         # /Workers sub-page
│   ├── chantier_zones.py           # /Zones sub-page
│   └── chantier_tasks.py           # /Tasks sub-page
│
├── components/
│   ├── style.py                    # Global CSS injection function
│   ├── cards.py                    # Reusable HTML card components
│   └── charts.py                   # All Plotly figure builder functions
│
├── core/
│   ├── auth.py                     # Login / session logic
│   ├── smartwatch_simulator.py     # Live biometric data generator
│   ├── camera_detection.py         # YOLOv8 violation detection
│   └── ai_predictor.py             # Load model, run prediction, return SHAP
│
├── database/
│   ├── db.py                       # All SQLite connection + query functions
│   ├── schema.sql                  # CREATE TABLE statements
│   └── seed.py                     # Insert demo data for hackathon demo
│
├── models/
│   └── xgboost_model.pkl           # Saved trained XGBoost model
│
├── data/
│   ├── dataset.csv                 # Raw input dataset
│   └── predictions.csv             # AI output predictions
│
├── assets/
│   ├── screenshots/                # YOLOv8 violation screenshots folder
│   ├── shap_summary.png
│   ├── confusion_matrices.png
│   ├── distributions.png
│   └── correlation_heatmap.png
│
├── .env                            # Environment variables
├── requirements.txt                # All pinned dependencies
└── README.md
```

---

## Database — `database/schema.sql`

Create the following tables. Build all CREATE TABLE statements here:

```sql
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
    statut TEXT CHECK(statut IN ('Actif','Suspendu','Terminé')) DEFAULT 'Actif',
    score_risque_global TEXT CHECK(score_risque_global IN ('Faible','Moyen','Élevé','Critique')) DEFAULT 'Faible'
);

CREATE TABLE IF NOT EXISTS zones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    nom TEXT NOT NULL,
    type TEXT,
    niveau_danger TEXT CHECK(niveau_danger IN ('Faible','Moyen','Élevé','Critique')) DEFAULT 'Faible',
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

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    nom TEXT NOT NULL,
    description TEXT,
    categorie TEXT,
    effectif INTEGER DEFAULT 1,
    statut TEXT CHECK(statut IN ('EnCours','Terminée','Suspendue')) DEFAULT 'EnCours',
    risk_level TEXT CHECK(risk_level IN ('Faible','Moyen','Élevé','Critique')) DEFAULT 'Faible'
);

CREATE TABLE IF NOT EXISTS task_workers (
    task_id INTEGER REFERENCES tasks(id),
    worker_id INTEGER REFERENCES workers(id),
    PRIMARY KEY (task_id, worker_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chantier_id INTEGER REFERENCES chantiers(id),
    source TEXT CHECK(source IN ('Smartwatch','Caméra','ModèleIA')),
    description TEXT,
    risk_level TEXT CHECK(risk_level IN ('Faible','Moyen','Élevé','Critique')),
    statut TEXT CHECK(statut IN ('Actif','Résolu')) DEFAULT 'Actif',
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
    risk_level TEXT CHECK(risk_level IN ('Moyen','Élevé','Critique')),
    screenshot_path TEXT,
    statut TEXT CHECK(statut IN ('Actif','Résolu')) DEFAULT 'Actif',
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
    score_risque_predicted TEXT,
    confidence REAL,
    shap_explanation TEXT,
    validation_terrain TEXT CHECK(validation_terrain IN ('Conforme','NonConforme','EnAttente')) DEFAULT 'EnAttente',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## `database/db.py` — complete function list to implement

Implement every function below. Each function opens its own connection, executes the query, closes the connection, and returns the result as a list of dicts (use `conn.row_factory = sqlite3.Row` and convert with `dict(row)`).

```python
DB_PATH = "data/safety_first.db"

def init_db()                          # Run schema.sql, create all tables
def get_connection()                   # Return sqlite3 connection with row_factory

# Users
def get_user_by_email(email)           # Returns user dict or None
def create_user(nom, email, password_hash, role)

# Chantiers
def get_chantiers(user_id)             # All chantiers for a user
def get_chantier(chantier_id)          # Single chantier
def create_chantier(user_id, nom, localisation, type_travaux, date_debut, date_fin)
def update_chantier_risk(chantier_id, score)

# Zones
def get_zones(chantier_id)
def create_zone(chantier_id, nom, type, niveau_danger, capacite_max)

# Workers
def get_workers(chantier_id)
def get_worker(worker_id)
def create_worker(chantier_id, zone_id, badge, nom, prenom, poste)
def update_worker_epi(worker_id, status)
def get_latest_vitals(worker_id)       # Most recent smartwatch_data row

# Tasks
def get_tasks(chantier_id)
def create_task(chantier_id, nom, description, categorie, effectif, risk_level)
def assign_worker_to_task(task_id, worker_id)
def remove_worker_from_task(task_id, worker_id)
def get_task_workers(task_id)
def update_task_effectif(task_id, effectif)

# Alerts
def get_alerts(chantier_id, statut=None)   # statut filter optional
def get_all_alerts(user_id)                # Across all chantiers — for dashboard
def create_alert(chantier_id, source, description, risk_level)
def resolve_alert(alert_id)

# Smartwatch
def insert_vitals(worker_id, heart_rate, oxygen_level, body_temperature, breathing_rate, mouvement, fall_detected)
def get_vitals_history(worker_id, limit=50)

# Camera alerts
def get_camera_alerts(zone_id)
def create_camera_alert(zone_id, violation_type, risk_level, screenshot_path)

# Predictions
def get_predictions(chantier_id)
def insert_prediction(chantier_id, type_travaux, effectif, temperature, vent, co2, epi_manquants, score_predicted, confidence, shap_explanation)
def update_validation_terrain(prediction_id, validation)
```

---

## `components/style.py`

Build a single function `inject_css()` that calls `st.markdown()` with a CSS block. It must:

- Hide Streamlit's default hamburger menu: `#MainMenu {visibility: hidden}`
- Hide the default footer: `footer {visibility: hidden}`
- Remove top padding on the main block: `.block-container { padding-top: 1rem }`
- Set sidebar background to `#F1EFE8`
- Style the sidebar nav links: remove underlines, set font-size 14px
- Define four CSS classes for risk badges:
  - `.badge-critique` → background `#FCEBEB`, color `#A32D2D`, border-radius 20px, padding 2px 10px, font-size 12px
  - `.badge-eleve` → background `#FAECE7`, color `#993C1D`
  - `.badge-moyen` → background `#FAEEDA`, color `#854F0B`
  - `.badge-faible` → background `#E1F5EE`, color `#0F6E56`
- Define `.metric-card` class: background `#F1EFE8`, border-radius 8px, padding 1rem, no border
- Define `.chantier-card` class: background white, border `0.5px solid #D3D1C7`, border-radius 12px, padding 1rem 1.25rem, cursor pointer

Call `inject_css()` at the top of every page file, before any other `st.*` call.

---

## `components/cards.py`

Build these Python functions. Each returns an HTML string to be passed to `st.markdown(..., unsafe_allow_html=True)`:

```python
def metric_card(label, value, sublabel=None, risk_level=None)
# Renders a metric card with colored top border if risk_level is provided

def chantier_card(chantier)
# Renders a clickable chantier card showing: name, location, type_travaux,
# score_risque_global badge, active alert count, worker count

def worker_row(worker, vitals)
# Renders one row of the worker health table:
# avatar (initials), name, HR, O2, temp, movement status badge

def alert_row(alert)
# One alert row: colored left border by risk_level, source badge,
# description, timestamp, Résoudre button

def risk_badge(level)
# Returns a <span> with the correct badge class for the level
```

---

## `components/charts.py`

Build these Plotly figure builder functions. Every figure must have transparent background:

```python
def risk_distribution_chart(alerts)
# Horizontal bar chart: count of alerts per risk level
# Colors: use the 4 risk colors defined above
# Returns: go.Figure

def worker_vitals_chart(vitals_history, metric)
# Line chart of one metric (HR, O2, temp) over time for one worker
# Returns: go.Figure

def risk_heatmap(predictions)
# Heatmap of predicted risk level by Type_Travaux
# x-axis: Type_Travaux categories, y-axis: risk levels, color: count
# Returns: go.Figure

def shap_bar_chart(shap_values, feature_names)
# Horizontal bar chart of SHAP feature importances
# Positive = increases risk (red), negative = decreases risk (green)
# Returns: go.Figure

def chantier_risk_gauge(score_global)
# Plotly indicator gauge showing overall risk score 0–100
# Color zones: green 0-33, orange 33-66, red 66-100
# Returns: go.Figure
```

---

## `app.py` — entry point

This file does exactly three things and nothing else:

```python
import streamlit as st
from database.db import init_db
from components.style import inject_css

st.set_page_config(
    page_title="Safety-First AI",
    page_icon="assets/logo.png",   # use a placeholder if no logo
    layout="wide",
    initial_sidebar_state="expanded"
)

init_db()
inject_css()

# Navigation
pages = {
    "": [st.Page("pages/login.py", title="Login", icon=":material/lock:")],
    "Global": [
        st.Page("pages/dashboard.py", title="Dashboard", icon=":material/dashboard:"),
    ],
    "Chantier": [
        st.Page("pages/chantier_overview.py", title="Vue générale", icon=":material/apartment:"),
        st.Page("pages/chantier_workers.py", title="Workers", icon=":material/people:"),
        st.Page("pages/chantier_zones.py", title="Zones", icon=":material/map:"),
        st.Page("pages/chantier_tasks.py", title="Tâches", icon=":material/task:"),
    ],
}

pg = st.navigation(pages)
pg.run()
```

Hide the Chantier pages from the sidebar when no chantier is selected (use `st.session_state.get("selected_chantier_id")` to check).

---

## `pages/login.py`

- Centered layout using `st.columns([1,2,1])` — form in the middle column
- Fields: email input, password input (`type="password"`), Login button
- On submit: call `get_user_by_email(email)`, verify password hash with `bcrypt`
- On success: set `st.session_state.user_id`, `st.session_state.user_nom`, `st.session_state.role`, then `st.switch_page("pages/dashboard.py")`
- On failure: `st.error("Email ou mot de passe incorrect")`
- Show a "Demo" button that logs in with preset demo credentials without typing

---

## `pages/dashboard.py`

Structure (top to bottom):

1. **Header row**: "Bonjour, {user_nom}" on the left, current date/time on the right
2. **Global metric row** — 4 metric cards side by side using `st.columns(4)`:
   - Total chantiers
   - Total active alerts
   - Total workers across all chantiers
   - Count of Critique alerts today
3. **Active alerts panel** — call `get_all_alerts(user_id)`, show as a scrollable list of `alert_row()` cards, sorted by risk level descending. Show only `statut='Actif'` alerts. Include a "Résoudre" button per alert that calls `resolve_alert(alert_id)` and reruns.
4. **Chantier cards grid** — call `get_chantiers(user_id)`, render as a 3-column grid of `chantier_card()`. Clicking a card sets `st.session_state.selected_chantier_id = chantier['id']` and switches to `pages/chantier_overview.py`.
5. **"+ Nouveau chantier" button** — opens a `st.form()` modal (use `st.expander` or `st.dialog` if available) to create a new chantier.

---

## `pages/chantier_overview.py`

Guard at top: if `st.session_state.get("selected_chantier_id")` is None, redirect to dashboard.

Structure:

1. **Breadcrumb**: `Dashboard → {chantier_nom}` rendered as markdown
2. **Chantier header**: name, location, type_travaux, statut badge, date range
3. **4 metric cards**: total workers, total zones, active alerts, global risk score (with colored background matching risk level)
4. **Two-column layout** (`st.columns([3,2])`):
   - Left: `risk_distribution_chart()` from recent alerts
   - Right: `chantier_risk_gauge()` with the global score
5. **Recent alerts** — last 10 alerts for this chantier as `alert_row()` cards
6. **AI Predictions section**:
   - Load `get_predictions(chantier_id)`, show in `st.data_editor()` so GC can fill `Validation_Terrain` column inline
   - Show `shap_summary.png` from assets
   - Show `shap_bar_chart()` if SHAP values are available

---

## `pages/chantier_workers.py`

Guard: redirect if no selected chantier.

Structure:

1. **Breadcrumb**: `Dashboard → {chantier_nom} → Workers`
2. **Worker health table header row** using `st.columns([3,1,1,1,1,1,1])`:
   - Columns: Worker, Rythme cardiaque, O2, Température, Mouvement, EPI, Statut
3. **Worker rows**: for each worker from `get_workers(chantier_id)`:
   - Get latest vitals from `get_latest_vitals(worker_id)`
   - Render `worker_row(worker, vitals)` via `st.markdown()`
   - Color the row red if HR > 140 or O2 < 90 or fall_detected = 1
4. **Auto-refresh**: use `st_autorefresh(interval=5000)` to refresh vitals every 5 seconds
5. **"+ Ajouter un travailleur" form**: fields for badge, nom, prenom, poste, zone assignment

---

## `pages/chantier_zones.py`

Guard: redirect if no selected chantier.

Structure:

1. **Breadcrumb**: `Dashboard → {chantier_nom} → Zones`
2. **Zone cards grid** — `st.columns(3)` — for each zone:
   - Zone name, type, danger level badge
   - Worker count in this zone
   - Recent camera alerts for this zone as thumbnail cards
   - If a screenshot exists, show it with `st.image()`
3. **Camera alerts log** — table of all camera alerts for this chantier's zones:
   - Violation type, zone, risk level, timestamp, screenshot link, statut
4. **"+ Ajouter une zone" form**

---

## `pages/chantier_tasks.py`

Guard: redirect if no selected chantier.

Structure:

1. **Breadcrumb**: `Dashboard → {chantier_nom} → Tâches`
2. **Effectif bar**: total worker count on this chantier — editable number input that updates the chantier record
3. **Task table** grouped by `categorie`:
   - For each category group, render a section header
   - For each task in the group: name, description, assigned workers as pills, effectif count badge, risk badge, Edit button
   - Assigned workers come from `get_task_workers(task_id)`
4. **Edit task expander**: clicking Edit opens an `st.expander()` inline with fields to update effectif, risk level, and worker assignments
5. **Worker assignment**: multiselect from `get_workers(chantier_id)` — calls `assign_worker_to_task()` or `remove_worker_from_task()` on change
6. **"+ Nouvelle tâche" form**: nom, description, categorie (selectbox), effectif, risk_level

---

## `core/auth.py`

```python
import bcrypt

def hash_password(plain):
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

def verify_password(plain, hashed):
    return bcrypt.checkpw(plain.encode(), hashed.encode())
```

---

## `core/smartwatch_simulator.py`

Generate realistic biometric data for a list of workers. Run as a background function called by the Workers page on each refresh:

```python
import random
random.seed(42)

WORKERS = []  # populated from database at runtime

def generate_vitals(worker_id):
    # Returns dict with: heart_rate, oxygen_level, body_temperature,
    # breathing_rate, mouvement, fall_detected
    # Normal ranges:
    #   HR: 60–100, Warning: 101–120, Critical: >120
    #   O2: 95–100, Warning: 91–94, Critical: <91
    #   Temp: 36–37.5, Warning: 37.6–38.5, Critical: >38.5
    #   BR: 12–20, Warning: 21–25, Critical: >25
    # Randomly spike into warning/critical zones (5% chance per metric)
    # fall_detected: True if mouvement=Stopped AND previous was Active
    pass

def get_worker_status(vitals):
    # Returns: 'Faible', 'Moyen', 'Élevé', or 'Critique'
    # Based on which thresholds are exceeded
    pass
```

---

## `core/ai_predictor.py`

```python
import pickle
import shap
import pandas as pd

MODEL_PATH = "models/xgboost_model.pkl"

def load_model():
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)

def predict(features_dict):
    # features_dict: {Type_Travaux, Effectif, Temperature, Vent, CO2,
    #                 EPI_Manquants, + engineered features}
    # Returns: (predicted_label, confidence, shap_values_dict)
    model = load_model()
    df = pd.DataFrame([features_dict])
    proba = model.predict_proba(df)[0]
    label = model.classes_[proba.argmax()]
    confidence = round(float(proba.max()), 4)
    explainer = shap.TreeExplainer(model)
    shap_vals = explainer.shap_values(df)
    return label, confidence, shap_vals
```

---

## `database/seed.py`

Insert demo data for the hackathon presentation:

- 1 user: `admin@safety.tn` / `demo1234`, role Admin
- 3 chantiers: "Chantier Sfax Nord" (Actif, Élevé), "Chantier Tunis Est" (Actif, Critique), "Chantier Sousse A" (Suspendu, Moyen)
- 2–3 zones per chantier
- 5–8 workers per chantier with realistic Tunisian names
- 3–5 tasks per chantier across categories Génie civil and Sécurité
- 10 alerts per chantier with mixed risk levels and sources
- 20 smartwatch readings per worker (last hour)
- 5 camera alerts per chantier

Run with: `python database/seed.py`

---

## `requirements.txt`

Pin these exact packages:

```
streamlit==1.36.0
streamlit-autorefresh==1.0.1
plotly==5.22.0
pandas==2.2.2
numpy==1.26.4
scikit-learn==1.5.0
xgboost==2.0.3
shap==0.45.1
bcrypt==4.1.3
python-dotenv==1.0.1
opencv-python==4.9.0.80
ultralytics==8.2.18
transformers==4.41.2
torch==2.3.0
spacy==3.7.4
```

---

## Style conventions to follow throughout

- Every page calls `inject_css()` as its first line
- Risk level colors are always applied from this dict — define it once in `components/style.py` and import it everywhere:
  ```python
  RISK_COLORS = {
      "Critique": "#E24B4A",
      "Élevé":    "#D85A30",
      "Moyen":    "#EF9F27",
      "Faible":   "#1D9E75",
  }
  ```
- Sidebar shows: app logo, logged-in user name + role, selected chantier name (if any), and logout button
- Logout: clears `st.session_state` and switches to login page
- All French text — the app UI is entirely in French
- Dates formatted as `DD/MM/YYYY` using `strftime`
- All numbers displayed with `f"{value:,}"` for thousands separator where relevant
EOF
echo "done"
