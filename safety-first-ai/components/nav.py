import streamlit as st

_TABS = [
    ("Vue générale", "pages/chantier_overview.py"),
    ("Workers",      "pages/chantier_workers.py"),
    ("Zones",        "pages/chantier_zones.py"),
    ("Travaux",      "pages/chantier_travaux.py"),
]

_BADGE_CLS = {
    "Critique": "badge-critique",
    "Élevé":    "badge-eleve",
    "Elev":     "badge-eleve",
    "lev":      "badge-eleve",
    "Moyen":    "badge-moyen",
    "Faible":   "badge-faible",
}


def chantier_topbar(ch, current):
    """Renders the chantier top navigation bar and hides the sidebar."""

    # Hide sidebar entirely on chantier pages
    st.markdown("""
    <style>
    [data-testid="stSidebar"]        { display: none !important; }
    [data-testid="collapsedControl"] { display: none !important; }
    .block-container { padding-left: 2.5rem !important; padding-right: 2.5rem !important; }
    </style>
    """, unsafe_allow_html=True)

    # Top row: back | chantier name + badge | logout
    col_back, col_title, col_out = st.columns([1.5, 6, 1.5])

    with col_back:
        if st.button("← Tableau de bord", use_container_width=True):
            st.session_state.pop("selected_chantier_id", None)
            st.switch_page("pages/dashboard.py")

    with col_title:
        risk      = ch.get("score_risque_global", "Faible")
        badge_cls = _BADGE_CLS.get(risk, "badge-faible")
        st.markdown(
            f"<div style='padding:0.35rem 0.5rem;display:flex;align-items:center;gap:0.6rem'>"
            f"<span style='font-size:1rem;font-weight:700;color:#1A1916'>{ch['nom']}</span>"
            f"<span class='{badge_cls}'>{risk}</span>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with col_out:
        if st.button("Déconnexion", use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.switch_page("pages/login.py")

    # Tab bar
    tab_cols = st.columns(len(_TABS))
    for i, (label, path) in enumerate(_TABS):
        with tab_cols[i]:
            if path == current:
                st.markdown(
                    f"<div style='text-align:center;padding:0.5rem 0;"
                    f"border-bottom:2px solid #1A1916;font-weight:600;"
                    f"font-size:0.85rem;color:#1A1916'>{label}</div>",
                    unsafe_allow_html=True,
                )
            else:
                if st.button(label, key=f"nav_{path}", use_container_width=True):
                    st.switch_page(path)

    st.markdown(
        "<div style='height:1px;background:#ECEAE4;margin:0.25rem 0 1.5rem'></div>",
        unsafe_allow_html=True,
    )
