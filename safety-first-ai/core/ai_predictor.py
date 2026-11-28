"""
AI predictor  loads the saved XGBoost model and returns prediction + SHAP values.
Falls back to rule-based logic when the model file is not found.
"""
import os
import pickle
from pathlib import Path
import pandas as pd

def _find_model():
    candidates = [
        Path(__file__).resolve().parent.parent / "models" / "xgboost_model.pkl",
        Path("models/xgboost_model.pkl"),
        Path("../models/xgboost_model.pkl"),
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return "models/xgboost_model.pkl"

MODEL_PATH = _find_model()
_model = None


def load_model():
    global _model
    if _model is None and os.path.exists(MODEL_PATH):
        with open(MODEL_PATH, "rb") as f:
            _model = pickle.load(f)
    return _model


def predict(features_dict: dict):
    """
    Args:
        features_dict: keys matching model feature columns
                       (Type_Travaux, Effectif, Temperature, Vent, CO2,
                        EPI_Manquants, + any engineered features)
    Returns:
        (label: str, confidence: float, shap_dict: dict)
    """
    model = load_model()
    if model is not None:
        try:
            import shap
            df = pd.DataFrame([features_dict])
            proba = model.predict_proba(df)[0]
            label = model.classes_[proba.argmax()]
            confidence = round(float(proba.max()), 4)
            explainer  = shap.TreeExplainer(model)
            shap_vals  = explainer.shap_values(df)
            vals = shap_vals[0] if hasattr(shap_vals[0], "__len__") else shap_vals
            shap_dict = dict(zip(df.columns.tolist(), [float(v) for v in vals[0]]))
            return label, confidence, shap_dict
        except Exception:
            pass

    return _rule_based(features_dict)


def _rule_based(f: dict):
    vent = f.get("Vent", 0)
    temp = f.get("Temperature", 25)
    epi  = f.get("EPI_Manquants", 0)
    hist = f.get("Risque_Historique", 0.5)
    eff  = f.get("Effectif", 10)

    score = 0
    if vent > 60:          score += 3
    elif vent > 45:        score += 2
    elif vent > 30:        score += 1
    if temp > 40 or temp < -3: score += 2
    elif temp > 35 or temp < 0: score += 1
    if epi >= 5:           score += 3
    elif epi >= 3:         score += 2
    elif epi >= 1:         score += 1
    if hist > 0.8:         score += 2
    elif hist > 0.6:       score += 1
    if eff > 35:           score += 1

    if score >= 6:   return "Critique", round(0.75 + min(score, 10) * 0.02, 2), {}
    if score >= 4:   return "Élevé",    round(0.70 + score * 0.02, 2), {}
    if score >= 2:   return "Moyen",    round(0.65 + score * 0.02, 2), {}
    return "Faible", round(0.80 + (2 - score) * 0.05, 2), {}


RECOMMENDATIONS = {
    "Critique": "Arrêt immédiat recommandé. Corriger tous les EPI manquants, vérifier les conditions météo et réduire l'effectif.",
    "Élevé":    "Intervention corrective urgente. Renforcer les EPI, surveiller la météo et limiter l'exposition.",
    "Elev":     "Intervention corrective urgente. Renforcer les EPI, surveiller la météo et limiter l'exposition.",
    "lev":      "Intervention corrective urgente. Renforcer les EPI, surveiller la météo et limiter l'exposition.",
    "Moyen":    "Mesures préventives requises. Vérifier les EPI et adapter les horaires selon la météo.",
    "Faible":   "Conditions acceptables. Maintenir la vigilance et les contrôles périodiques.",
}


def predict_csv(df_input: pd.DataFrame) -> pd.DataFrame:
    """
    Run predictions on every row of the input CSV dataframe.
    Returns the original dataframe enriched with prediction columns.
    """
    col_map = {
        "Vent_kmh":          "Vent",
        "Temperature":       "Temperature",
        "Effectif":          "Effectif",
        "EPI_Manquants":     "EPI_Manquants",
        "Risque_Historique": "Risque_Historique",
        "Type_Travaux":      "Type_Travaux",
    }

    results = []
    for _, row in df_input.iterrows():
        f = {}
        for csv_col, feat_key in col_map.items():
            val = row.get(csv_col, None)
            try:
                f[feat_key] = float(val) if feat_key != "Type_Travaux" else str(val)
            except (TypeError, ValueError):
                f[feat_key] = 0 if feat_key != "Type_Travaux" else "Inconnu"

        label, confidence, _ = predict(f)
        results.append({
            "Score_Risque_Predit": label,
            "Confiance":          round(confidence, 2),
            "Recommandation":     RECOMMENDATIONS.get(label, "Mesures de sécurité requises."),
        })

    df_out = df_input.copy()
    df_results = pd.DataFrame(results, index=df_input.index)
    return pd.concat([df_out, df_results], axis=1)
