import streamlit as st
from components.style import inject_css
from database.db import get_user_by_email
from core.auth import verify_password

inject_css()

_, col, _ = st.columns([1, 2, 1])
with col:
    st.markdown("""
    <div style='text-align:center; padding:2.5rem 0 2rem'>
        <div style='font-size:2.2rem; font-weight:800; color:#1A1916; letter-spacing:-1px'>
            A7Mini TN
        </div>
        <div style='font-size:0.88rem; color:#9B9690; margin-top:0.4rem'>
            Plateforme de sécurité chantier — ISET Sfax 2026
        </div>
    </div>
    """, unsafe_allow_html=True)

    with st.form("login_form"):
        email    = st.text_input("Email", placeholder="admin@safety.tn")
        password = st.text_input("Mot de passe", type="password", placeholder="")
        submit   = st.form_submit_button("Se connecter", use_container_width=True, type="primary")

    if submit:
        user = get_user_by_email(email)
        if user and verify_password(password, user["mot_de_passe"]):
            st.session_state.user_id  = user["id"]
            st.session_state.user_nom = user["nom"]
            st.session_state.role     = user["role"]
            st.switch_page("pages/dashboard.py")
        else:
            st.error("Email ou mot de passe incorrect")

