import streamlit as st
from datetime import datetime
from pathlib import Path
from components.style import inject_css
from components.cards import metric_card, chantier_card, alert_row
from components.charts import risk_distribution_chart
from database.db import (get_chantiers, get_all_alerts, get_workers,
                          create_chantier, resolve_alert)

Path("data").mkdir(exist_ok=True)
Path("outputs").mkdir(exist_ok=True)

inject_css()

if not st.session_state.get("user_id"):
    st.switch_page("pages/login.py")

#  Sidebar 
with st.sidebar:
    st.markdown(f"""
    <div style='padding:0.5rem 0 1rem'>
        <div style='font-size:1.05rem;font-weight:700;color:#1A1916'>A7Mini TN</div>
        <div style='font-size:0.75rem;color:#9B9690;margin-top:0.2rem'>
            {st.session_state.get('user_nom','')} — {st.session_state.get('role','')}
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("---")
    if st.button("Déconnexion", use_container_width=True):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.switch_page("pages/login.py")

#  Data 
user_id    = st.session_state.user_id
chantiers  = get_chantiers(user_id)
all_alerts = get_all_alerts(user_id)
active     = [a for a in all_alerts if a.get("statut") == "Actif"]
critiques  = [a for a in active if a.get("risk_level") == "Critique"]
total_w    = sum(len(get_workers(c["id"])) for c in chantiers)

#  Header 
col_h, col_d = st.columns([3, 1])
with col_h:
    st.markdown(f"<h2 style='margin:0;color:#1A1916'>Bonjour, {st.session_state.get('user_nom','')}</h2>",
                unsafe_allow_html=True)
with col_d:
    st.markdown(f"<div style='text-align:right;color:#9B9690;font-size:0.82rem;padding-top:0.6rem'>"
                f"{datetime.now().strftime('%d/%m/%Y %H:%M')}</div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

#  Global metrics 
c1, c2, c3, c4 = st.columns(4)
with c1: st.markdown(metric_card("Chantiers", len(chantiers), "en gestion"), unsafe_allow_html=True)
with c2: st.markdown(metric_card("Alertes actives", len(active), "non résolues",
                                  "Élevé" if active else "Faible"), unsafe_allow_html=True)
with c3: st.markdown(metric_card("Travailleurs", total_w, "sur tous les chantiers"), unsafe_allow_html=True)
with c4: st.markdown(metric_card("Critique aujourd'hui", len(critiques), "alertes critiques",
                                  "Critique" if critiques else "Faible"), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

#  Chantier grid
st.markdown('<div class="section-header">Mes chantiers</div>', unsafe_allow_html=True)

if not chantiers:
    st.info("Aucun chantier. Créez-en un ci-dessous.")

cols = st.columns(3)
for i, ch in enumerate(chantiers):
    ch_active  = [a for a in all_alerts if a.get("chantier_id") == ch["id"] and a.get("statut") == "Actif"]
    ch_workers = get_workers(ch["id"])
    with cols[i % 3]:
        st.markdown(chantier_card(ch, len(ch_active), len(ch_workers)), unsafe_allow_html=True)
        if st.button("Ouvrir", key=f"open_{ch['id']}", use_container_width=True):
            st.session_state.selected_chantier_id = ch["id"]
            st.switch_page("pages/chantier_overview.py")

#  New chantier
st.markdown("<br>", unsafe_allow_html=True)
with st.expander("+ Nouveau chantier"):
    with st.form("new_chantier"):
        c1f, c2f = st.columns(2)
        with c1f:
            nom          = st.text_input("Nom du chantier")
            localisation = st.text_input("Localisation")
        with c2f:
            type_travaux = st.selectbox("Type de travaux",
                ["Grutage", "Excavation", "Coffrage", "Démolition", "Soudure", "Travail en Hauteur"])
            date_debut   = st.date_input("Date de début")
        date_fin    = st.date_input("Date de fin")
        uploaded_csv = st.file_uploader(
            "Données d'inspection CSV (optionnel)",
            type="csv",
            help="Format attendu : ID_Inspection, Type_Travaux, Effectif, Temperature, Vent_kmh, EPI_Manquants, Risque_Historique, Score_Risque, Rapport_inspection",
        )
        if st.form_submit_button("Créer le chantier", type="primary"):
            if nom.strip():
                ch_id = create_chantier(user_id, nom.strip(), localisation, type_travaux,
                                        str(date_debut), str(date_fin))
                if uploaded_csv is not None:
                    csv_path = Path("data") / f"chantier_{ch_id}_input.csv"
                    csv_path.write_bytes(uploaded_csv.read())
                    st.success(f"Chantier {nom} créé avec données CSV.")
                else:
                    st.success(f"Chantier {nom} créé.")
                st.rerun()
            else:
                st.warning("Le nom du chantier est obligatoire.")

st.markdown("<br>", unsafe_allow_html=True)

#  Active alerts + chart
col_al, col_ch = st.columns([2, 1])

with col_al:
    st.markdown('<div class="section-header">Alertes actives</div>', unsafe_allow_html=True)
    if not active:
        st.markdown("<div style='color:#9B9690;font-size:0.85rem;padding:0.5rem 0'>Aucune alerte active</div>",
                    unsafe_allow_html=True)
    for a in active[:12]:
        col_a, col_b = st.columns([11, 1])
        with col_a:
            st.markdown(alert_row(a), unsafe_allow_html=True)
        with col_b:
            if st.button("✓", key=f"res_{a['id']}", help="Résoudre"):
                resolve_alert(a["id"])
                st.rerun()

with col_ch:
    st.markdown('<div class="section-header">Distribution</div>', unsafe_allow_html=True)
    st.plotly_chart(risk_distribution_chart(active), use_container_width=True)

