import streamlit as st
from components.style import inject_css
from components.nav import chantier_topbar
from components.cards import worker_row, smartwatch_card
from database.db import (get_chantier, get_workers, get_zones,
                          get_latest_vitals, create_worker, insert_vitals, create_alert)
from core.smartwatch_simulator import generate_vitals, get_worker_status

inject_css()

if not st.session_state.get("user_id"):
    st.switch_page("pages/login.py")
if not st.session_state.get("selected_chantier_id"):
    st.switch_page("pages/dashboard.py")

ch_id = st.session_state.selected_chantier_id
ch    = get_chantier(ch_id)
if not ch:
    st.switch_page("pages/dashboard.py")

chantier_topbar(ch, "pages/chantier_workers.py")

#  Auto-refresh every 5 s 
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=5000, key="workers_refresh")
except ImportError:
    pass

#  Header
workers = get_workers(ch_id)
n = len(workers)
st.markdown(
    f"<h2 style='margin:0 0 0.25rem;color:#1A1916'>Smartwatches actives</h2>"
    f"<div style='font-size:0.82rem;color:#9B9690;margin-bottom:1.25rem'>"
    f"{n} simulateur{'s' if n != 1 else ''} en cours pour ce chantier</div>",
    unsafe_allow_html=True,
)

# Track previous worker statuses to fire alerts only on state change
_prev_key = f"sw_prev_status_{ch_id}"
if _prev_key not in st.session_state:
    st.session_state[_prev_key] = {}
prev_statuses = st.session_state[_prev_key]

ALERT_LEVELS = {"Critique", "Élevé", "Elev", "lev"}

#  Smartwatch simulator grid
if not workers:
    st.info("Aucun travailleur enregistré pour ce chantier.")
else:
    cards_html = ""
    for w in workers:
        new_vitals = generate_vitals(w["id"])
        insert_vitals(w["id"], **new_vitals)
        status = get_worker_status(new_vitals)

        # Fire alert only when status enters a bad level (state change)
        wid = w["id"]
        if status in ALERT_LEVELS and prev_statuses.get(wid) not in ALERT_LEVELS:
            hr   = new_vitals.get("heart_rate", "?")
            o2   = new_vitals.get("oxygen_level", "?")
            temp = new_vitals.get("body_temperature", "?")
            fall = new_vitals.get("fall_detected", 0)
            name = f"{w.get('prenom','')} {w.get('nom','')} ({w.get('badge','')})"
            if fall:
                desc = f"Chute détectée — {name}"
            elif isinstance(hr, (int, float)) and hr > 130:
                desc = f"FC critique : {hr} bpm — {name}"
            elif isinstance(o2, (int, float)) and o2 < 91:
                desc = f"SpO2 bas : {o2}% — {name}"
            elif isinstance(temp, (int, float)) and temp > 38.5:
                desc = f"Température corporelle : {temp}°C — {name}"
            else:
                desc = f"Santé critique — {name}"
            create_alert(ch_id, "Smartwatch", desc, status)
        prev_statuses[wid] = status

        cards_html += smartwatch_card(w, new_vitals, status).strip()

    st.markdown(
        f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin-bottom:1rem">'
        f'{cards_html}</div>',
        unsafe_allow_html=True,
    )

#  Add worker form 
st.markdown("<br>", unsafe_allow_html=True)
with st.expander("+ Ajouter un travailleur"):
    zones = get_zones(ch_id)
    zone_opts = {z["nom"]: z["id"] for z in zones}
    with st.form("add_worker"):
        c1, c2 = st.columns(2)
        with c1:
            nom    = st.text_input("Nom")
            badge  = st.text_input("Badge (ex: W-015)")
        with c2:
            prenom = st.text_input("Prénom")
            poste  = st.text_input("Poste")
        zone_nom = st.selectbox("Zone", list(zone_opts.keys())) if zone_opts else None
        if st.form_submit_button("Ajouter", type="primary"):
            if nom and prenom and badge:
                zone_id = zone_opts.get(zone_nom) if zone_nom else None
                create_worker(ch_id, zone_id, badge, nom, prenom, poste)
                st.success(f"Travailleur {prenom} {nom} ajouté.")
                st.rerun()
            else:
                st.warning("Nom, prénom et badge sont obligatoires.")
