"""
Standalone analysis script  mirrors the notebook logic.
Usage: python core/run_analysis.py <input_csv> <output_csv>
"""
import sys
import os
import pickle
import warnings
import pandas as pd
import numpy as np

warnings.filterwarnings("ignore")

RANDOM_STATE = 42
np.random.seed(RANDOM_STATE)

def _find_model():
    candidates = [
        os.path.join(os.path.dirname(__file__), "..", "models", "xgboost_model.pkl"),
        os.path.join("models", "xgboost_model.pkl"),
        os.path.join("..", "models", "xgboost_model.pkl"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]

MODEL_PATH = _find_model()

RISK_LABELS = {0: "Faible", 1: "Moyen", 2: "Élevé", 3: "Critique"}

RECOMMENDATIONS = {
    "Critique": "Arrêt immédiat recommandé. Corriger tous les EPI manquants, vérifier les conditions météo et réduire l'effectif.",
    "Élevé":    "Intervention corrective urgente. Renforcer les EPI, surveiller la météo et limiter l'exposition.",
    "Elev":     "Intervention corrective urgente. Renforcer les EPI, surveiller la météo et limiter l'exposition.",
    "lev":      "Intervention corrective urgente. Renforcer les EPI, surveiller la météo et limiter l'exposition.",
    "Moyen":    "Mesures préventives requises. Vérifier les EPI et adapter les horaires selon la météo.",
    "Faible":   "Conditions acceptables. Maintenir la vigilance et les contrôles périodiques.",
}


def bin_score(score):
    """Bin numeric Score_Risque (0-100) into 4 labels — same logic as notebook."""
    if pd.isna(score):
        return None
    if score >= 90:
        return "Critique"
    if score >= 70:
        return "Élevé"
    if score >= 50:
        return "Moyen"
    return "Faible"


def infer_label_from_text(text):
    """Infer risk label from Rapport_inspection text — same as notebook."""
    if not isinstance(text, str):
        return None
    t = text.lower()
    if "critique" in t or "arrêt immédiat" in t or "arrt immdiat" in t:
        return "Critique"
    if "élevé" in t or "eleve" in t or "lev" in t or "urgente" in t:
        return "Élevé"
    if "modéré" in t or "modr" in t or "moyen" in t or "préventives" in t or "prventives" in t:
        return "Moyen"
    if "faible" in t or "satisfaisant" in t or "acceptable" in t:
        return "Faible"
    return None


def preprocess(df):
    """Replicate notebook preprocessing: binning, NaN fill, outlier clip."""
    df = df.copy()

    # 2.1  Build label column
    df["Score_Risque_Label"] = df["Score_Risque"].apply(bin_score)
    mask_nan = df["Score_Risque_Label"].isna()
    df.loc[mask_nan, "Score_Risque_Label"] = df.loc[mask_nan, "Rapport_inspection"].apply(infer_label_from_text)
    # Any remaining NaN  most common class
    if df["Score_Risque_Label"].isna().any():
        mode = df["Score_Risque_Label"].mode()[0]
        df["Score_Risque_Label"].fillna(mode, inplace=True)

    # 2.2  Fill numeric NaNs with median
    num_cols = ["Effectif", "Temperature", "Vent_kmh", "EPI_Manquants"]
    for col in num_cols:
        if col in df.columns:
            df[col].fillna(df[col].median(), inplace=True)

    # 2.3  Outlier clipping (IQR)
    all_num = num_cols + ["Risque_Historique"]
    for col in all_num:
        if col not in df.columns:
            continue
        q1, q3 = df[col].quantile(0.25), df[col].quantile(0.75)
        iqr = q3 - q1
        df[col] = df[col].clip(lower=q1 - 1.5 * iqr, upper=q3 + 1.5 * iqr)

    return df


def encode_features(df):
    """One-hot encode Type_Travaux and return feature matrix."""
    feature_cols = ["Effectif", "Temperature", "Vent_kmh", "EPI_Manquants", "Risque_Historique"]
    X = df[feature_cols].copy()

    if "Type_Travaux" in df.columns:
        dummies = pd.get_dummies(df["Type_Travaux"], prefix="Type_Travaux", dummy_na=False)
        X = pd.concat([X, dummies], axis=1)

    return X


def rule_based_predict(row):
    """Fallback rule-based predictor (same thresholds as ai_predictor.py)."""
    vent = row.get("Vent_kmh", 0) or 0
    temp = row.get("Temperature", 25) or 25
    epi  = row.get("EPI_Manquants", 0) or 0
    hist = row.get("Risque_Historique", 0.5) or 0.5
    eff  = row.get("Effectif", 10) or 10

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

    if score >= 6:   return "Critique", round(0.75 + min(score, 10) * 0.02, 2)
    if score >= 4:   return "Élevé",    round(0.70 + score * 0.02, 2)
    if score >= 2:   return "Moyen",    round(0.65 + score * 0.02, 2)
    return "Faible", round(0.80 + (2 - score) * 0.05, 2)


def run(input_csv, output_csv):
    #  Load 
    df = pd.read_csv(input_csv)
    df_proc = preprocess(df)

    #  Try trained model 
    model = None
    model_path = os.path.abspath(MODEL_PATH)
    if os.path.exists(model_path):
        try:
            with open(model_path, "rb") as f:
                model = pickle.load(f)
        except Exception:
            model = None

    predictions = []
    confidences = []

    if model is not None:
        try:
            X = encode_features(df_proc)
            # Align columns to what the model expects
            model_cols = model.get_booster().feature_names
            for c in model_cols:
                if c not in X.columns:
                    X[c] = 0
            X = X[model_cols]

            probas = model.predict_proba(X)
            classes = model.classes_
            for p in probas:
                idx = p.argmax()
                predictions.append(classes[idx])
                confidences.append(round(float(p[idx]), 2))
        except Exception:
            model = None  # fall through to rule-based

    if model is None:
        for _, row in df_proc.iterrows():
            label, conf = rule_based_predict(row)
            predictions.append(label)
            confidences.append(conf)

    #  Build output 
    df_out = df.copy()
    df_out["Score_Risque_Predit"] = predictions
    df_out["Confiance"]           = confidences
    df_out["Recommandation"]      = [RECOMMENDATIONS[p] for p in predictions]

    os.makedirs(os.path.dirname(output_csv), exist_ok=True)
    df_out.to_csv(output_csv, index=False, encoding="utf-8-sig")
    print(f"Analysis complete - {len(df_out)} rows written to {output_csv}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python run_analysis.py <input_csv> <output_csv>")
        sys.exit(1)
    run(sys.argv[1], sys.argv[2])
