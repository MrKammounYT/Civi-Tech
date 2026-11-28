# 🏗️ Civi-Tech — Safety-First AI

**AI-powered risk prevention platform for construction sites** — combining machine learning, computer vision and IoT biometrics to predict, detect and prevent accidents in real time.

Built for the **ISET Sfax Hackathon 2026**.

![Python](https://img.shields.io/badge/Python-3.10–3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-model-EB5E28)
![YOLOv8](https://img.shields.io/badge/YOLOv8-vision-00FFFF)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

> 🇫🇷 The application UI and domain vocabulary are in French (*chantier* = construction site, *ouvrier* = worker, *EPI* = personal protective equipment).

---

## ✨ Features

| Module | What it does |
| :--- | :--- |
| **📊 Multi-site dashboard** (Streamlit) | Global alert panel sorted by severity, per-site cards with risk score, workers, zones and task planning. |
| **🧠 Risk prediction** (XGBoost + SHAP) | Classifies inspection reports into 4 risk levels (`Faible`, `Moyen`, `Élevé`, `Critique`) from numeric and NLP features, with per-prediction SHAP explanations. |
| **👁️ Camera monitoring** (YOLOv8 / YOLOv8-Pose) | Detects people, missing PPE and falls; user-drawn danger-zone polygons (e.g. crane perimeter) trigger alerts and snapshots. |
| **⌚ Smartwatch simulator** (IoT) | Streams simulated worker vitals (heart rate, SpO₂, temperature, breathing, falls) to file, stdout or WebSocket. |

## 🧭 Architecture

```text
 Smartwatch simulator ──► live_data.json ──┐
 YOLOv8 camera ─────────► camera_alerts.json├──► Streamlit dashboard ◄──► SQLite
 Inspection CSVs ──► XGBoost + SHAP ───────┘
```

<details>
<summary>Domain class diagram</summary>

![Class diagram](docs/pm.png)

</details>

## 📈 Machine learning

The full pipeline lives in [`notebooks/safety_first_ai.ipynb`](notebooks/safety_first_ai.ipynb):

1. Numeric and text preprocessing (keyword extraction from inspection reports)
2. Feature engineering (alert keywords, wind/temperature interactions)
3. Random Forest vs. XGBoost, stratified 5-fold cross-validation
4. Evaluation: macro F1, multiclass AUC-ROC, confusion matrices
5. Global and local explainability with SHAP

| SHAP feature importance | Confusion matrices |
| :---: | :---: |
| ![SHAP summary](outputs/shap_summary.png) | ![Confusion matrices](outputs/confusion_matrices.png) |

## 🚀 Getting started

**Requirements:** Python 3.10–3.12, a webcam (optional, only for camera detection).

```bash
git clone https://github.com/MrKammounYT/Civi-Tech.git
cd Civi-Tech
python -m venv venv
# Windows: venv\Scripts\activate    macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

### One-click launch (Windows)

```cmd
run.bat
```

This starts the smartwatch simulator, seeds the demo database and opens the dashboard at **http://localhost:8501**.

### Manual launch (any OS)

```bash
# 1. Seed the demo database
python safety-first-ai/database/seed.py

# 2. Start the smartwatch simulator (modes: file | stdout | websocket)
python smartwatch_simulator.py --mode file

# 3. (Optional) Start camera detection
python camera_detection.py

# 4. Start the dashboard
cd safety-first-ai
streamlit run app.py
```

Camera window shortcuts: `q` quit · `c` toggle zone overlay · `z` redraw danger zone (click points) · `r` reset zone.

### 🔑 Demo account

| Email | Password |
| :--- | :--- |
| `admin@safety.tn` | `demo1234` |

*Demo credentials only; they are created locally by `seed.py`.*

## 📁 Project structure

```text
Civi-Tech/
├── camera_detection.py        # Standalone YOLOv8 PPE / fall / danger-zone detection
├── smartwatch_simulator.py    # Standalone IoT biometrics simulator
├── data/                      # Training dataset (competition_safety.csv) + runtime feeds
├── models/                    # XGBoost model and YOLOv8 weights
├── notebooks/                 # Training, evaluation and SHAP analysis
├── outputs/                   # Generated plots and predictions
├── docs/                      # Workflow spec, design brief and UML diagram
└── safety-first-ai/           # Streamlit application
    ├── app.py                 # Multi-page navigation entry point
    ├── components/            # Cards, Plotly charts, nav bar, CSS theme
    ├── core/                  # AI predictor, auth, batch analysis, detectors
    ├── database/              # SQLite schema, queries and demo seed
    ├── data/                  # Per-site input CSVs
    └── pages/                 # Login, dashboard and site pages (overview, workers, zones, tasks)
```

## 👥 Team

Developed by the Civi-Tech team for the ISET Sfax Hackathon 2026.

## 📄 License

[MIT](LICENSE)
