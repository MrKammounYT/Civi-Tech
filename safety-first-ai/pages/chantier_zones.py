import os
import streamlit as st
import pandas as pd
from components.style import inject_css
from components.nav import chantier_topbar
from components.cards import risk_badge
from database.db import (get_chantier, get_zones, get_workers,
                          get_camera_alerts, create_camera_alert, create_zone, create_alert)
from core.camera_detection import capture_frame, analyze_frame, get_latest_violations

inject_css()

if not st.session_state.get("user_id"):
    st.switch_page("pages/login.py")
if not st.session_state.get("selected_chantier_id"):
    st.switch_page("pages/dashboard.py")

ch_id = st.session_state.selected_chantier_id
ch    = get_chantier(ch_id)
if not ch:
    st.switch_page("pages/dashboard.py")

VIOLATION_LABELS = {
    "SANS_CASQUE":   "Sans casque",
    "SANS_GILET":    "Sans gilet reflechissant",
    "ZONE_CRANE":    "Zone grue franchie",
    "SURPOPULATION": "Surpopulation zone",
}

chantier_topbar(ch, "pages/chantier_zones.py")

#  Auto-refresh every 2 s for live camera
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=2000, key="zones_cam_refresh")
except ImportError:
    pass

#  Header
st.markdown("<h2 style='margin:0 0 1rem;color:#1A1916'>Zones du chantier</h2>",
            unsafe_allow_html=True)

zones   = get_zones(ch_id)
workers = get_workers(ch_id)

#  Zone summary cards
if not zones:
    st.info("Aucune zone enregistree pour ce chantier.")
else:
    cols = st.columns(min(len(zones), 3))
    for i, z in enumerate(zones):
        zone_workers = [w for w in workers if w.get("zone_id") == z["id"]]
        cam_alerts   = get_camera_alerts(z["id"])
        active_cams  = [a for a in cam_alerts if a.get("statut") == "Actif"]
        with cols[i % 3]:
            st.markdown(f"""
            <div class="chantier-card">
                <div style="display:flex;justify-content:space-between;align-items:center">
                    <div style="font-weight:600;font-size:0.92rem;color:#1A1916">{z['nom']}</div>
                    {risk_badge(z.get('niveau_danger','Faible'))}
                </div>
                <div style="font-size:0.76rem;color:#9B9690;margin-top:0.25rem">
                    Type : {z.get('type','')} &nbsp;&nbsp; Capacite max : {z.get('capacite_max','')}
                </div>
                <div style="font-size:0.78rem;color:#6B6860;margin-top:0.55rem">
                    {len(zone_workers)} travailleur(s) &nbsp;|&nbsp; {len(active_cams)} alerte(s) camera
                </div>
            </div>""", unsafe_allow_html=True)

#  Live camera surveillance
st.markdown('<div class="section-header">Surveillance camera en direct</div>', unsafe_allow_html=True)

if not zones:
    st.markdown("<div style='color:#9B9690;font-size:0.85rem'>Ajoutez des zones pour activer la surveillance.</div>",
                unsafe_allow_html=True)
else:
    # Zone selector (persisted in session state across autorefresh reruns)
    zone_names = {z["nom"]: z for z in zones}
    if "cam_zone_name" not in st.session_state or st.session_state.cam_zone_name not in zone_names:
        st.session_state.cam_zone_name = zones[0]["nom"]

    selected_name = st.selectbox(
        "Zone surveillee",
        list(zone_names.keys()),
        index=list(zone_names.keys()).index(st.session_state.cam_zone_name),
        key="cam_zone_select",
    )
    st.session_state.cam_zone_name = selected_name
    selected_zone = zone_names[selected_name]
    zone_id = selected_zone["id"]

    col_feed, col_info = st.columns([3, 2])

    with col_feed:
        frame = capture_frame()
        if frame is not None:
            rgb_frame, violations = analyze_frame(frame, zone_id=zone_id)

            for v in violations:
                create_camera_alert(
                    zone_id,
                    v["violation_type"],
                    v["risk_level"],
                    v.get("screenshot_path"),
                )
                label = VIOLATION_LABELS.get(v["violation_type"], v["violation_type"])
                create_alert(
                    ch_id, "Caméra",
                    f"Violation caméra : {label} — Zone {selected_name}",
                    v["risk_level"],
                )

            st.image(rgb_frame, caption=f"Caméra — {selected_name}", use_container_width=True)
        else:
            # Check if standalone detector is running and saved a latest frame
            live_frame_candidates = [
                Path("data/latest_frame.jpg"),
                Path(__file__).resolve().parent.parent / "data" / "latest_frame.jpg",
                Path(__file__).resolve().parent.parent.parent / "data" / "latest_frame.jpg",
            ]
            live_frame = next((p for p in live_frame_candidates if p.exists()), None)

            if live_frame:
                st.image(str(live_frame), caption=f"Flux caméra direct — {selected_name}", use_container_width=True)
            else:
                # Camera not available: fall back to mock detection
                violations = get_latest_violations(zone_id=zone_id)
                for v in violations:
                    create_camera_alert(
                        zone_id,
                        v["violation_type"],
                        v["risk_level"],
                        v.get("screenshot_path"),
                    )
                    label = VIOLATION_LABELS.get(v["violation_type"], v["violation_type"])
                    create_alert(
                        ch_id, "Caméra",
                        f"Violation caméra : {label} — Zone {selected_name}",
                        v["risk_level"],
                    )
                st.markdown(
                    "<div style='background:#F1EFE8;border-radius:10px;padding:3rem 1rem;"
                    "text-align:center;color:#9B9690;font-size:0.85rem'>"
                    "Caméra physique non connectée &mdash; simulation active</div>",
                    unsafe_allow_html=True,
                )

    with col_info:
        st.markdown(
            f"<div style='font-size:0.7rem;color:#9B9690;font-weight:700;"
            f"text-transform:uppercase;letter-spacing:1px;margin-bottom:0.5rem'>"
            f"Infos zone</div>",
            unsafe_allow_html=True,
        )
        zone_workers_live = [w for w in workers if w.get("zone_id") == zone_id]
        st.markdown(f"""
        <div style='background:#F8F7F4;border-radius:8px;padding:0.75rem 1rem;
                    font-size:0.82rem;margin-bottom:0.6rem'>
            <div style='color:#9B9690;font-size:0.68rem;text-transform:uppercase;
                        font-weight:600;margin-bottom:0.3rem'>Zone</div>
            <div style='font-weight:600'>{selected_zone['nom']}</div>
            <div style='color:#6B6860;margin-top:0.2rem'>
                {selected_zone.get('type','')} &nbsp; | &nbsp;
                Danger : {selected_zone.get('niveau_danger','Faible')}
            </div>
            <div style='color:#6B6860;margin-top:0.2rem'>
                {len(zone_workers_live)} travailleur(s) present(s)
            </div>
        </div>""", unsafe_allow_html=True)

        st.markdown(
            "<div style='font-size:0.7rem;color:#9B9690;font-weight:700;"
            "text-transform:uppercase;letter-spacing:1px;margin:0.75rem 0 0.4rem'>"
            "Detection en cours</div>",
            unsafe_allow_html=True,
        )

        if frame is not None and violations:
            for v in violations:
                label = VIOLATION_LABELS.get(v["violation_type"], v["violation_type"])
                risk  = v["risk_level"]
                bg    = {"Critique": "#FCEBEB", "Élevé": "#FAECE7", "Elev": "#FAECE7", "lev": "#FAECE7",
                         "Moyen": "#FAEEDA", "Faible": "#E1F5EE"}.get(risk, "#F8F7F4")
                tc    = {"Critique": "#A32D2D", "Élevé": "#993C1D", "Elev": "#993C1D", "lev": "#993C1D",
                         "Moyen": "#854F0B", "Faible": "#0F6E56"}.get(risk, "#1A1916")
                st.markdown(f"""
                <div style='background:{bg};border-radius:6px;padding:0.5rem 0.75rem;
                            margin-bottom:0.35rem;font-size:0.8rem;color:{tc};font-weight:600'>
                    {label}
                    <div style='font-size:0.68rem;font-weight:400;margin-top:0.1rem'>
                        Risque : {risk}
                    </div>
                </div>""", unsafe_allow_html=True)
        elif frame is not None:
            st.markdown(
                "<div style='color:#1D9E75;font-size:0.82rem;font-weight:600'>"
                "Aucune violation detectee</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<div style='color:#9B9690;font-size:0.82rem'>Mode simulation</div>",
                unsafe_allow_html=True,
            )

        # Recent alerts for this zone
        recent = get_camera_alerts(zone_id)[:5]
        if recent:
            st.markdown(
                "<div style='font-size:0.7rem;color:#9B9690;font-weight:700;"
                "text-transform:uppercase;letter-spacing:1px;margin:0.75rem 0 0.4rem'>"
                "Dernières alertes</div>",
                unsafe_allow_html=True,
            )
            for ca in recent:
                label = VIOLATION_LABELS.get(ca.get("violation_type", ""), ca.get("violation_type", ""))
                ts    = str(ca.get("timestamp", ""))[:16]
                st.markdown(f"""
                <div style='font-size:0.74rem;color:#6B6860;padding:0.25rem 0;
                            border-bottom:1px solid #F0EEE8'>
                    <b>{label}</b> &mdash; {ts}
                </div>""", unsafe_allow_html=True)

#  Camera alerts log
st.markdown('<div class="section-header">Journal des alertes camera</div>', unsafe_allow_html=True)
all_cam = []
for z in zones:
    for ca in get_camera_alerts(z["id"]):
        ca["zone_nom"] = z["nom"]
        all_cam.append(ca)

if all_cam:
    df = pd.DataFrame(all_cam)[["zone_nom", "violation_type", "risk_level", "statut", "timestamp"]]
    df.columns = ["Zone", "Violation", "Risque", "Statut", "Horodatage"]
    df["Violation"] = df["Violation"].map(VIOLATION_LABELS).fillna(df["Violation"])
    df["Horodatage"] = df["Horodatage"].astype(str).str[:16]
    st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.markdown("<div style='color:#9B9690;font-size:0.85rem'>Aucune alerte camera enregistree.</div>",
                unsafe_allow_html=True)

#  Add zone
st.markdown("<br>", unsafe_allow_html=True)
with st.expander("+ Ajouter une zone"):
    with st.form("add_zone"):
        c1, c2 = st.columns(2)
        with c1:
            nom_z     = st.text_input("Nom de la zone")
            type_zone = st.selectbox("Type", ["Grutage", "Excavation", "Hauteur",
                                               "Coffrage", "Circulation", "Repos", "Securite"])
        with c2:
            niveau   = st.selectbox("Niveau de danger", ["Faible", "Moyen", "Élevé", "Critique"])
            capacite = st.number_input("Capacite max", min_value=1, value=10)
        if st.form_submit_button("Ajouter la zone", type="primary"):
            if nom_z.strip():
                create_zone(ch_id, nom_z.strip(), type_zone, niveau, int(capacite))
                st.success(f"Zone {nom_z} creee.")
                st.rerun()
            else:
                st.warning("Le nom de la zone est obligatoire.")
