import os
import streamlit as st
import pandas as pd
from pathlib import Path
from components.style import inject_css
from components.nav import chantier_topbar
from components.cards import metric_card, alert_row, risk_badge
from components.charts import (risk_distribution_chart, chantier_risk_gauge,
                                risk_heatmap)
from database.db import (get_chantier, get_workers, get_zones, get_alerts,
                          get_predictions, resolve_alert, update_validation_terrain,
                          insert_prediction)

inject_css()

if not st.session_state.get("user_id"):
    st.switch_page("pages/login.py")
if not st.session_state.get("selected_chantier_id"):
    st.switch_page("pages/dashboard.py")

ch_id = st.session_state.selected_chantier_id
ch    = get_chantier(ch_id)
if not ch:
    st.switch_page("pages/dashboard.py")

chantier_topbar(ch, "pages/chantier_overview.py")

#  Header info 
st.markdown(
    f"<div style='font-size:0.82rem;color:#9B9690;margin-bottom:1rem'>"
    f"{ch.get('localisation','-')} &nbsp;&nbsp; {ch.get('type_travaux','-')}"
    f"&nbsp;&nbsp; {str(ch.get('date_debut',''))[:10]} - {str(ch.get('date_fin',''))[:10]}"
    f"</div>",
    unsafe_allow_html=True,
)

st.markdown("<br>", unsafe_allow_html=True)

#  Metrics 
workers = get_workers(ch_id)
zones   = get_zones(ch_id)
alerts  = get_alerts(ch_id)
active  = [a for a in alerts if a.get("statut") == "Actif"]
risk_g  = ch.get("score_risque_global", "Faible")

c1, c2, c3, c4 = st.columns(4)
with c1: st.markdown(metric_card("Travailleurs", len(workers)), unsafe_allow_html=True)
with c2: st.markdown(metric_card("Zones", len(zones)), unsafe_allow_html=True)
with c3: st.markdown(metric_card("Alertes actives", len(active),
                                  risk_level="Élevé" if active else "Faible"), unsafe_allow_html=True)
with c4: st.markdown(metric_card("Risque global", risk_g, risk_level=risk_g), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

#  Charts 
col_dist, col_gauge = st.columns([3, 2])
with col_dist:
    st.plotly_chart(risk_distribution_chart(active), use_container_width=True)
with col_gauge:
    st.plotly_chart(chantier_risk_gauge(risk_g), use_container_width=True)

#  Recent alerts 
st.markdown('<div class="section-header">Alertes récentes</div>', unsafe_allow_html=True)
if not active:
    st.markdown("<div style='color:#9B9690;font-size:0.85rem'>Aucune alerte active</div>",
                unsafe_allow_html=True)
for a in active[:10]:
    col_a, col_b = st.columns([11, 1])
    with col_a:
        st.markdown(alert_row(a), unsafe_allow_html=True)
    with col_b:
        if st.button("✓", key=f"ov_res_{a['id']}", help="Résoudre"):
            resolve_alert(a["id"])
            st.rerun()

#  AI Predictions 
st.markdown('<div class="section-header">Prédictions IA</div>', unsafe_allow_html=True)
preds = get_predictions(ch_id)
if preds:
    df = pd.DataFrame(preds)
    show_cols = ["id", "type_travaux", "effectif", "temperature", "vent", "co2",
                 "epi_manquants", "score_risque_predicted", "confidence", "validation_terrain"]
    df = df[[c for c in show_cols if c in df.columns]]

    edited = st.data_editor(
        df, use_container_width=True, key="pred_editor", hide_index=True,
        column_config={
            "validation_terrain": st.column_config.SelectboxColumn(
                "Validation terrain",
                options=["EnAttente", "Conforme", "NonConforme"],
            )
        },
    )
    if st.button("Sauvegarder validation", type="primary"):
        for _, row in edited.iterrows():
            update_validation_terrain(int(row["id"]), row.get("validation_terrain", "EnAttente"))
        st.success("Validation sauvegardée.")

    st.markdown('<div class="section-header">Heatmap risques</div>', unsafe_allow_html=True)
    st.plotly_chart(risk_heatmap(preds), use_container_width=True)
else:
    st.markdown("<div style='color:#9B9690;font-size:0.85rem'>Aucune prédiction disponible.</div>",
                unsafe_allow_html=True)

#  SHAP image 
shap_candidates = [
    Path("assets/shap_summary.png"),
    Path(__file__).resolve().parent.parent / "assets" / "shap_summary.png",
    Path("outputs/shap_summary.png"),
    Path("../outputs/shap_summary.png"),
]
shap_path = next((str(p) for p in shap_candidates if p.exists()), None)
if shap_path:
    st.markdown('<div class="section-header">Explicabilité SHAP</div>', unsafe_allow_html=True)
    st.image(shap_path, use_container_width=True)

#  AI Analysis
st.markdown('<div class="section-header">Analyse IA des risques</div>', unsafe_allow_html=True)

csv_input_path  = Path("data")    / f"chantier_{ch_id}_input.csv"
csv_output_path = Path("outputs") / f"chantier_{ch_id}_predictions.csv"

RISK_BG = {"Critique": "#FCEBEB", "Élevé": "#FAECE7", "Elev": "#FAECE7", "lev": "#FAECE7", "Moyen": "#FAEEDA", "Faible": "#E1F5EE"}
RISK_TC = {"Critique": "#A32D2D", "Élevé": "#993C1D", "Elev": "#993C1D", "lev": "#993C1D", "Moyen": "#854F0B", "Faible": "#0F6E56"}

# --- Upload ---
uploaded = st.file_uploader(
    "Importer un fichier CSV d'inspections",
    type=["csv"],
    key=f"csv_upload_{ch_id}",
    help="Colonnes attendues : Type_Travaux, Effectif, Temperature, Vent_kmh, EPI_Manquants, Risque_Historique",
)
if uploaded is not None:
    csv_input_path.parent.mkdir(parents=True, exist_ok=True)
    csv_input_path.write_bytes(uploaded.read())
    st.success(f"Fichier importé : {uploaded.name} ({uploaded.size // 1024 + 1} Ko)")

# --- Preview ---
if csv_input_path.exists():
    try:
        df_input = pd.read_csv(csv_input_path)
    except Exception as e:
        st.error(f"Impossible de lire le CSV : {e}")
        df_input = None

    if df_input is not None:
        with st.expander(f"Aperçu du fichier ({len(df_input)} lignes)", expanded=uploaded is not None):
            st.dataframe(df_input.head(20), use_container_width=True, hide_index=True)

        # --- Run ---
        col_run, col_dl = st.columns([2, 1])
        with col_run:
            if st.button("Lancer l'analyse IA", type="primary", use_container_width=True):
                with st.spinner("Analyse en cours..."):
                    try:
                        import sys
                        sys.path.insert(0, str(Path(__file__).parent.parent))
                        from core.run_analysis import run as run_analysis
                        csv_output_path.parent.mkdir(parents=True, exist_ok=True)
                        run_analysis(str(csv_input_path), str(csv_output_path))

                        # Save results to predictions DB table
                        df_res = pd.read_csv(csv_output_path)
                        for _, row in df_res.iterrows():
                            def _int(v):
                                try: return int(float(v))
                                except: return 0
                            def _float(v):
                                try: return float(v)
                                except: return 0.0
                            insert_prediction(
                                chantier_id     = ch_id,
                                type_travaux    = str(row.get("Type_Travaux", "") or ""),
                                effectif        = _int(row.get("Effectif", 0)),
                                temperature     = _float(row.get("Temperature", 0)),
                                vent            = _float(row.get("Vent_kmh", 0)),
                                co2             = 0,
                                epi_manquants   = _int(row.get("EPI_Manquants", 0)),
                                score_predicted = str(row.get("Score_Risque_Predit", "Faible")),
                                confidence      = _float(row.get("Confiance", 0)),
                                shap_explanation= str(row.get("Recommandation", "") or ""),
                            )
                        st.session_state[f"analysis_done_{ch_id}"] = True
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erreur lors de l'analyse : {e}")

        with col_dl:
            if csv_output_path.exists():
                st.download_button(
                    "Télécharger predictions.csv",
                    data=csv_output_path.read_bytes(),
                    file_name=f"predictions_chantier_{ch_id}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

        # --- Results display ---
        if csv_output_path.exists():
            st.markdown('<div class="section-header">Résultats de l\'analyse</div>',
                        unsafe_allow_html=True)
            try:
                df_res = pd.read_csv(csv_output_path)

                # Summary metric cards
                counts = df_res["Score_Risque_Predit"].value_counts()
                r_cols = st.columns(4)
                for col, label in zip(r_cols, ["Critique", "Élevé", "Moyen", "Faible"]):
                    n = int(counts.get(label, 0))
                    with col:
                        st.markdown(metric_card(label, n, risk_level=label),
                                    unsafe_allow_html=True)

                st.markdown("<br>", unsafe_allow_html=True)

                # Color-coded results table
                display_cols = [c for c in [
                    "ID_Inspection", "Type_Travaux", "Effectif",
                    "Temperature", "Vent_kmh", "EPI_Manquants",
                    "Score_Risque_Predit", "Confiance", "Recommandation",
                ] if c in df_res.columns]

                rows_html = ""
                for _, row in df_res[display_cols].iterrows():
                    risk  = str(row.get("Score_Risque_Predit", "Faible"))
                    bg    = RISK_BG.get(risk, "#F8F7F4")
                    tc    = RISK_TC.get(risk, "#1A1916")
                    cells = ""
                    for col in display_cols:
                        val = row[col]
                        if col == "Score_Risque_Predit":
                            cells += (f'<td style="font-weight:700;color:{tc}">{val}</td>')
                        elif col == "Confiance":
                            pct = f"{float(val)*100:.0f}%" if val == val else "-"
                            cells += f"<td>{pct}</td>"
                        elif col == "Recommandation":
                            cells += f'<td style="font-size:0.72rem;color:#6B6860">{str(val)[:120]}...</td>'
                        else:
                            cells += f"<td>{val if val == val else '-'}</td>"
                    rows_html += f'<tr style="background:{bg}">{cells}</tr>'

                headers = "".join(
                    f'<th style="text-align:left;padding:0.4rem 0.6rem;font-size:0.68rem;'
                    f'color:#9B9690;font-weight:700;text-transform:uppercase;'
                    f'letter-spacing:0.5px;border-bottom:2px solid #E8E6DF">{c}</th>'
                    for c in display_cols
                )
                st.markdown(f"""
                <div style="overflow-x:auto;border-radius:10px;border:1px solid #E0DDD6">
                <table style="width:100%;border-collapse:collapse;font-size:0.82rem">
                  <thead><tr>{headers}</tr></thead>
                  <tbody>
                    {rows_html}
                  </tbody>
                </table>
                </div>""", unsafe_allow_html=True)

            except Exception as e:
                st.error(f"Erreur lors de l'affichage des resultats : {e}")
else:
    st.markdown(
        "<div style='color:#9B9690;font-size:0.85rem'>"
        "Importez un fichier CSV d'inspections ci-dessus pour lancer l'analyse IA."
        "</div>",
        unsafe_allow_html=True,
    )
