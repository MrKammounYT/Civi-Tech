import streamlit as st
from components.style import inject_css
from components.cards import risk_badge
from database.db import (get_chantier, get_tasks, get_workers, get_task_workers,
                          create_task, assign_worker_to_task, remove_worker_from_task,
                          update_task_effectif)

inject_css()

if not st.session_state.get("user_id"):
    st.switch_page("pages/login.py")
if not st.session_state.get("selected_chantier_id"):
    st.switch_page("pages/dashboard.py")

ch_id = st.session_state.selected_chantier_id
ch    = get_chantier(ch_id)
if not ch:
    st.switch_page("pages/dashboard.py")

RISK_OPTIONS = ["Faible", "Moyen", "lev", "Critique"]

#  Sidebar 
with st.sidebar:
    st.markdown(f"<div style='font-size:1.05rem;font-weight:700;padding:0.5rem 0'>A7Mini TN</div>",
                unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:0.75rem;color:#9B9690;margin-bottom:0.75rem'>"
                f"{st.session_state.get('user_nom','')}</div>", unsafe_allow_html=True)
    st.markdown("---")
    st.markdown(f"**{ch['nom']}**")
    st.page_link("pages/chantier_overview.py", label="Vue gnrale",  icon=":material/apartment:")
    st.page_link("pages/chantier_workers.py",  label="Workers",       icon=":material/people:")
    st.page_link("pages/chantier_zones.py",    label="Zones",         icon=":material/map:")
    st.page_link("pages/chantier_tasks.py",    label="Tches",        icon=":material/task:")
    st.markdown("---")
    if st.button(" Dashboard", use_container_width=True):
        st.session_state.pop("selected_chantier_id", None)
        st.switch_page("pages/dashboard.py")
    if st.button("Deconnexion", use_container_width=True):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.switch_page("pages/login.py")

#  Header 
st.markdown(f"<div style='font-size:0.78rem;color:#9B9690;margin-bottom:0.4rem'>"
            f"Dashboard  {ch['nom']}  <b>Tches</b></div>", unsafe_allow_html=True)
st.markdown("<h2 style='margin:0 0 1rem;color:#1A1916'>Gestion des tches</h2>",
            unsafe_allow_html=True)

#  Task list 
tasks      = get_tasks(ch_id)
workers    = get_workers(ch_id)
worker_map = {w["id"]: f"{w['prenom']} {w['nom']}" for w in workers}

if not tasks:
    st.info("Aucune tche enregistre pour ce chantier.")
else:
    # Group by category
    categories: dict[str, list] = {}
    for t in tasks:
        cat = t.get("categorie", "Autre")
        categories.setdefault(cat, []).append(t)

    for cat, cat_tasks in categories.items():
        st.markdown(f'<div class="section-header">{cat}</div>', unsafe_allow_html=True)

        for t in cat_tasks:
            t_workers = get_task_workers(t["id"])
            t_w_names = [f"{w['prenom']} {w['nom']}" for w in t_workers]
            badge_html = risk_badge(t.get("risk_level", "Faible"))

            pills = " ".join([
                f'<span style="background:#F1EFE8;border-radius:12px;padding:1px 8px;'
                f'font-size:0.7rem;margin-right:3px">{n}</span>'
                for n in t_w_names
            ]) or "<span style='font-size:0.72rem;color:#C0BDB8'>Aucun travailleur assign</span>"

            col_info, col_eff, col_risk, col_btn = st.columns([4, 1, 1, 1])
            with col_info:
                st.markdown(f"""
                <div style="padding:0.35rem 0">
                    <div style="font-weight:600;font-size:0.88rem;color:#1A1916">{t['nom']}</div>
                    <div style="font-size:0.76rem;color:#9B9690;margin:0.15rem 0">
                        {t.get('description','')}
                    </div>
                    <div style="margin-top:0.2rem">{pills}</div>
                </div>""", unsafe_allow_html=True)
            with col_eff:
                st.markdown(
                    f"<div style='text-align:center;padding-top:0.55rem'>"
                    f"<span style='background:#F1EFE8;border-radius:12px;padding:2px 10px;"
                    f"font-size:0.78rem'>{t.get('effectif',0)} pers.</span></div>",
                    unsafe_allow_html=True)
            with col_risk:
                st.markdown(f"<div style='text-align:center;padding-top:0.75rem'>{badge_html}</div>",
                            unsafe_allow_html=True)
            with col_btn:
                edit_key = f"edit_{t['id']}"
                if st.button("Modifier", key=f"btn_{t['id']}", help="Modifier"):
                    st.session_state[edit_key] = not st.session_state.get(edit_key, False)

            if st.session_state.get(f"edit_{t['id']}", False):
                with st.expander(f"Modifier  {t['nom']}", expanded=True):
                    new_eff  = st.number_input("Effectif", min_value=0,
                                               value=int(t.get("effectif", 1)),
                                               key=f"eff_{t['id']}")
                    new_risk = st.selectbox("Niveau de risque", RISK_OPTIONS,
                                            index=RISK_OPTIONS.index(t.get("risk_level", "Faible")),
                                            key=f"risk_{t['id']}")
                    current_ids = [w["id"] for w in t_workers]
                    selected    = st.multiselect(
                        "Travailleurs assigns",
                        options=list(worker_map.keys()),
                        default=current_ids,
                        format_func=lambda x: worker_map.get(x, str(x)),
                        key=f"sel_{t['id']}",
                    )
                    if st.button("Sauvegarder", key=f"save_{t['id']}", type="primary"):
                        update_task_effectif(t["id"], new_eff)
                        for wid in set(selected) - set(current_ids):
                            assign_worker_to_task(t["id"], wid)
                        for wid in set(current_ids) - set(selected):
                            remove_worker_from_task(t["id"], wid)
                        st.success("Tche mise  jour.")
                        st.rerun()

#  New task 
st.markdown("<br>", unsafe_allow_html=True)
with st.expander("Nouvelle tche"):
    with st.form("new_task"):
        c1, c2 = st.columns(2)
        with c1:
            nom_t = st.text_input("Nom de la tche")
            cat   = st.selectbox("Catgorie",
                                  ["Gnie civil", "Scurit", "Logistique", "lectricit", "Autre"])
        with c2:
            desc   = st.text_area("Description", height=80)
            risk_t = st.selectbox("Niveau de risque", RISK_OPTIONS)
        eff_t = st.number_input("Effectif", min_value=1, value=2)
        if st.form_submit_button("Crer la tche", type="primary"):
            if nom_t.strip():
                create_task(ch_id, nom_t.strip(), desc, cat, int(eff_t), risk_t)
                st.success(f"Tche  {nom_t}  cre.")
                st.rerun()
            else:
                st.warning("Le nom de la tche est obligatoire.")
