import streamlit as st
from pathlib import Path
from components.style import inject_css
from components.nav import chantier_topbar
from components.cards import risk_badge
from database.db import (get_chantier, get_travaux, get_workers, get_travail_workers,
                          create_travail, assign_worker_to_travail, remove_worker_from_travail,
                          update_travail)

inject_css()

if not st.session_state.get("user_id"):
    st.switch_page("pages/login.py")
if not st.session_state.get("selected_chantier_id"):
    st.switch_page("pages/dashboard.py")

ch_id = st.session_state.selected_chantier_id
ch    = get_chantier(ch_id)
if not ch:
    st.switch_page("pages/dashboard.py")

RISK_OPTIONS = ["Faible", "Moyen", "Élevé", "Critique"]

chantier_topbar(ch, "pages/chantier_travaux.py")

#  Header 
st.markdown("<h2 style='margin:0 0 1rem;color:#1A1916'>Gestion des travaux</h2>",
            unsafe_allow_html=True)

#  Travaux list 
travaux    = get_travaux(ch_id)
workers    = get_workers(ch_id)
worker_map = {w["id"]: f"{w['prenom']} {w['nom']}" for w in workers}

if not travaux:
    st.info("Aucun travail enregistré pour ce chantier.")
else:
    # Group by category
    categories: dict[str, list] = {}
    for t in travaux:
        cat = t.get("categorie", "Autre")
        categories.setdefault(cat, []).append(t)

    for cat, cat_travaux in categories.items():
        st.markdown(f'<div class="section-header">{cat}</div>', unsafe_allow_html=True)

        for t in cat_travaux:
            t_workers = get_travail_workers(t["id"])
            t_w_names = [f"{w['prenom']} {w['nom']}" for w in t_workers]
            badge_html = risk_badge(t.get("risk_level", "Faible"))

            pills = " ".join([
                f'<span style="background:#F1EFE8;border-radius:12px;padding:1px 8px;'
                f'font-size:0.7rem;margin-right:3px">{n}</span>'
                for n in t_w_names
            ]) or "<span style='font-size:0.72rem;color:#C0BDB8'>Aucun travailleur assigné</span>"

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
                with st.expander(f"Modifier — {t['nom']}", expanded=True):
                    new_eff  = st.number_input("Effectif", min_value=0,
                                               value=int(t.get("effectif", 1)),
                                               key=f"eff_{t['id']}")
                    new_risk = st.selectbox("Niveau de risque", RISK_OPTIONS,
                                            index=RISK_OPTIONS.index(t.get("risk_level", "Faible")),
                                            key=f"risk_{t['id']}")
                    current_ids = [w["id"] for w in t_workers]
                    selected    = st.multiselect(
                        "Travailleurs assignés",
                        options=list(worker_map.keys()),
                        default=current_ids,
                        format_func=lambda x: worker_map.get(x, str(x)),
                        key=f"sel_{t['id']}",
                    )
                    if st.button("Sauvegarder", key=f"save_{t['id']}", type="primary"):
                        update_travail(t["id"], new_eff, new_risk)
                        for wid in set(selected) - set(current_ids):
                            assign_worker_to_travail(t["id"], wid)
                        for wid in set(current_ids) - set(selected):
                            remove_worker_from_travail(t["id"], wid)
                        st.success("Travail mis à jour.")
                        st.rerun()

#  New travail 
st.markdown("<br>", unsafe_allow_html=True)
with st.expander("+ Nouveau travail"):
    with st.form("new_travail"):
        c1, c2 = st.columns(2)
        with c1:
            nom_t = st.text_input("Nom du travail")
            cat   = st.selectbox("Catégorie",
                                  ["Génie civil", "Sécurité", "Logistique", "Électricité", "Autre"])
        with c2:
            desc   = st.text_area("Description", height=80)
            risk_t = st.selectbox("Niveau de risque", RISK_OPTIONS)
        eff_t = st.number_input("Effectif", min_value=1, value=2)
        if st.form_submit_button("Créer le travail", type="primary"):
            if nom_t.strip():
                create_travail(ch_id, nom_t.strip(), desc, cat, int(eff_t), risk_t)
                st.success(f"Travail « {nom_t} » créé.")
                st.rerun()
            else:
                st.warning("Le nom du travail est obligatoire.")

#  Analyse IA 
st.markdown("<br>", unsafe_allow_html=True)
st.markdown('<div class="section-header">Analyse IA des risques</div>', unsafe_allow_html=True)

csv_input_path = Path("data") / f"chantier_{ch_id}_input.csv"

if csv_input_path.exists():
    st.markdown(
        "<div style='font-size:0.82rem;color:#6B6860;margin-bottom:0.75rem'>"
        "Ce chantier dispose deja d'un fichier CSV. "
        "Lancez l'analyse depuis la <b>Vue générale</b>.</div>",
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        "<div style='font-size:0.82rem;color:#9B9690;margin-bottom:0.75rem'>"
        "Aucun fichier CSV importé. Vous pouvez générer un fichier d'analyse "
        "à partir des travaux saisis ci-dessus.</div>",
        unsafe_allow_html=True,
    )

    col_gen, col_ai = st.columns(2)
    with col_gen:
        if st.button("Générer CSV depuis les travaux", use_container_width=True):
            st.info("Fonctionnalité en cours de développement — disponible prochainement.")
    with col_ai:
        if st.button("Lancer l'analyse IA", use_container_width=True,
                     disabled=not travaux,
                     help="Ajoutez des travaux d'abord" if not travaux else ""):
            st.info("Fonctionnalité en cours de développement — disponible prochainement.")
