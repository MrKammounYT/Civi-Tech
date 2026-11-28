import streamlit as st
from database.db import init_db
from components.style import inject_css

st.set_page_config(
    page_title="A7Mini TN",
    page_icon=":material/construction:",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()
inject_css()

chantier_selected = bool(st.session_state.get("selected_chantier_id"))

pages = {
    "": [
        st.Page("pages/login.py", title="Login", icon=":material/lock:"),
    ],
    "Global": [
        st.Page("pages/dashboard.py", title="Dashboard", icon=":material/dashboard:"),
    ],
    "Chantier": [
        st.Page("pages/chantier_overview.py", title="Vue générale", icon=":material/apartment:"),
        st.Page("pages/chantier_workers.py",  title="Workers",      icon=":material/people:"),
        st.Page("pages/chantier_zones.py",    title="Zones",        icon=":material/map:"),
        st.Page("pages/chantier_travaux.py",  title="Travaux",      icon=":material/task:"),
    ],
}

pg = st.navigation(pages, expanded=chantier_selected)
pg.run()
